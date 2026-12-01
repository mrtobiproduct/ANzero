#!/usr/bin/env python3
"""Inscrire un Punk scellé et révéler son image après confirmation sur ANzero."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
from random import Random, SystemRandom
import secrets
import sys

from mainnet import is_bound, load_catalog, scan_claims, stage, write_png
from punks import ADDRESS, IMAGE_HEADER, IMAGE_TAG, Lab, OWNER_HEADER, OWNER_TAG, TXID
from punks import canonical, save_json

PROTOCOL = "ANZERO-PUNKS-SEALED-v2"
ACTIVE_MANIFEST = Path(__file__).with_name("active-sealed.json")
ACTIVE_SHA256 = "a2573a36fa276ef78e6aeef1ceb974c7566552cbfd16251fd773538e6be4e219"


def commitment(genesis, punk, salt, payload):
    return hashlib.sha256(PROTOCOL.encode() + b"\x00" + bytes.fromhex(genesis)
                          + punk.to_bytes(2, "big") + salt + payload).hexdigest()


def manifest_hash(manifest):
    return hashlib.sha256(canonical(manifest).encode()).hexdigest()


def carrier(digest, punk, committed):
    raw = IMAGE_HEADER + PROTOCOL.encode() + b"\x00" + bytes.fromhex(digest)
    raw += punk.to_bytes(2, "big") + bytes.fromhex(committed)
    return raw.ljust(184, b"\x00")


def claim_message(genesis, digest, punk, txid, owner):
    return dict(protocol=PROTOCOL, network=f"mainnet:{genesis}", manifest=digest,
                punk=punk, operation="claim", commitment_tx=txid, owner=owner)


def split_ids(manifest):
    old = {int(key): value for key, value in manifest["legacy"].items()}
    sealed = {int(key): value for key, value in manifest["sealed"].items()}
    if (set(old) & set(sealed) or set(old) | set(sealed) != set(range(1, 129))
            or not all(TXID.fullmatch(value) for value in [*old.values(), *sealed.values()])):
        raise RuntimeError("Les 128 numéros du manifeste ne sont pas répartis correctement.")
    return old, sealed


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def seal(lab, genesis, catalog, private_dir, output):
    from generate import QUOTAS, VERSION, decode, encode, portrait

    if any((path / ".git").exists() for path in (private_dir.resolve(), *private_dir.resolve().parents)):
        raise RuntimeError("Choisis un dossier privé hors d'un dépôt Git.")
    if output.exists():
        raise FileExistsError(output)
    status = is_bound(lab, genesis)
    existing = scan_claims(lab, status, genesis, catalog)
    legacy = {str(punk): claim["txid"] for punk, claim in existing.items()}
    snapshot = dict(height=status["height"] - 1, hash=status["top_block_hash"])
    manifest = dict(protocol=PROTOCOL, genesis=genesis, snapshot=snapshot, legacy=legacy, sealed={})
    private_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    seen = {decode(payload).convert("RGB").tobytes() for payload in catalog.values()}
    rng = SystemRandom()
    original_types = ["Humain"] * (128 - sum(QUOTAS.values()))
    original_types += [kind for kind, count in QUOTAS.items() for _ in range(count)]
    old_seed = hashlib.sha256(f"{VERSION}:ANzero-Punks-Genesis-002".encode()).digest()
    Random(int.from_bytes(old_seed, "big")).shuffle(original_types)
    free = sorted(catalog.keys() - existing.keys())
    remaining_types = [original_types[punk - 1] for punk in free]
    rng.shuffle(remaining_types)
    for punk, kind in zip(free, remaining_types):
        for _ in range(10_000):
            image, palette, _traits = portrait(rng, kind)
            pixels = image.convert("RGB").tobytes()
            if pixels not in seen:
                break
        else:
            raise RuntimeError(f"Impossible de créer un nouveau visuel pour #{punk:04d}.")
        seen.add(pixels)
        payload = encode(image, palette)
        salt = secrets.token_bytes(32)
        manifest["sealed"][str(punk)] = commitment(genesis, punk, salt, payload)
        write_new(private_dir / f"{punk:04d}.json", dict(punk=punk, salt=salt.hex(), payload=payload.hex()))
    split_ids(manifest)
    write_new(output, manifest)
    print(f"Bloc de référence : {snapshot['height']} · Punks conservés : {len(legacy)} · Visuels scellés : {len(manifest['sealed'])}")
    print(f"SHA-256 du manifeste : {manifest_hash(manifest)}")


class Drop:
    def __init__(self, lab, genesis, catalog, manifest, digest):
        if (manifest["protocol"] != PROTOCOL or manifest["genesis"] != genesis
                or manifest_hash(manifest) != digest):
            raise RuntimeError("Le manifeste ne correspond pas au hash publié ou au réseau attendu.")
        self.lab = lab
        self.genesis = genesis
        self.catalog = catalog
        self.digest = digest
        self.legacy, self.sealed = split_ids(manifest)
        self.snapshot = manifest["snapshot"]
        status = is_bound(lab, genesis)
        h = self.snapshot["height"]
        if type(h) is not int or not 0 <= h < status["height"]:
            raise RuntimeError("Le bloc de référence du manifeste est introuvable.")
        if lab.header_hash(h) != self.snapshot["hash"]:
            raise RuntimeError("Le bloc de référence ne correspond pas au manifeste.")
        snapshot_status = dict(height=h + 1, top_block_hash=self.snapshot["hash"])
        known = scan_claims(lab, snapshot_status, genesis, catalog)
        if {punk: claim["txid"] for punk, claim in known.items()} != self.legacy:
            raise RuntimeError("Le manifeste ne conserve pas toutes les inscriptions du bloc de référence.")

    def message(self, genesis, punk, txid, owner):
        return claim_message(genesis, self.digest, punk, txid, owner)

    def committed_payload(self, punk):
        if punk not in self.sealed:
            raise RuntimeError(f"Le Punk #{punk:04d} conserve son visuel d'origine.")
        return carrier(self.digest, punk, self.sealed[punk])

    def confirmed(self, punk, payload, status):
        sealed = scan_claims(self.lab, status, self.genesis, {punk: payload}, message=self.message).get(punk)
        if sealed is not None and sealed["height"] <= self.snapshot["height"]:
            sealed = None
        original = scan_claims(self.lab, status, self.genesis, {punk: self.catalog[punk]}).get(punk)
        if original is not None and (sealed is None or original["height"] <= sealed["height"]):
            raise RuntimeError(f"Le Punk #{punk:04d} avait déjà une inscription d'origine.")
        return sealed

    def inventory(self):
        status = is_bound(self.lab, self.genesis)
        payloads = {punk: self.committed_payload(punk) for punk in self.sealed}
        claims = scan_claims(self.lab, status, self.genesis, payloads, message=self.message)
        claims = {punk: claim for punk, claim in claims.items() if claim["height"] > self.snapshot["height"]}
        old = scan_claims(self.lab, status, self.genesis, self.catalog)
        for punk, original in old.items():
            if punk in claims and original["height"] <= claims[punk]["height"]:
                del claims[punk]
        legacy = {punk: claim for punk, claim in old.items() if punk not in claims}
        return dict(height=status["height"] - 1, legacy=legacy, claimed=claims,
                    available=sorted(self.sealed.keys() - legacy.keys() - claims.keys()))

    def mint(self, punk, owner, state, max_fee):
        payload = self.committed_payload(punk)
        if self.lab.call("get_address", wallet=True, account_index=0)["address"] != owner:
            raise RuntimeError("Le wallet ouvert ne correspond pas à l'adresse choisie.")
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (state.parent / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.mint_locked(punk, owner, state, max_fee, payload)

    def mint_locked(self, punk, owner, state, max_fee, payload):
        def guard(status):
            return self.confirmed(punk, payload, status)

        confirmed = guard(is_bound(self.lab, self.genesis))
        if confirmed is not None:
            if confirmed["owner"] != owner:
                raise RuntimeError("Ce Punk est déjà attribué à une autre adresse.")
            print(f"Punk #{punk:04d} confirmé. TXID de propriété : {confirmed['txid']}")
            return

        seal_txid = stage(self.lab, self.genesis, punk, payload, owner, "empreinte", IMAGE_TAG,
                         payload, state / "commitment.json", max_fee, guard=guard)
        if seal_txid is None:
            return
        message = self.message(self.genesis, punk, seal_txid, owner)
        sig_path = state / "signature.json"
        if sig_path.exists():
            signature = json.loads(sig_path.read_text())
        else:
            signature = self.lab.call("sign", wallet=True, data=canonical(message), account_index=0,
                                      address_index=0, signature_type="spend")["signature"]
        proof = (OWNER_HEADER + b"\x01" + punk.to_bytes(2, "big") + bytes.fromhex(seal_txid)
                 + owner.encode("ascii") + signature.encode("ascii"))
        if len(proof) != 230 or not signature.startswith("SigV2") or not self.lab.verify(message, owner, signature):
            raise RuntimeError("La signature de propriété n'est pas valide.")
        if not sig_path.exists():
            save_json(sig_path, signature)
        txid = stage(self.lab, self.genesis, punk, payload, owner, "propriété", OWNER_TAG,
                     proof, state / "claim.json", max_fee, guard=guard)
        if txid is not None:
            confirmed = guard(is_bound(self.lab, self.genesis))
            if confirmed is None or confirmed["txid"] != txid:
                raise RuntimeError("Le registre ne reconnaît pas cette inscription comme première revendication.")
            print(f"Punk #{punk:04d} confirmé. TXID de propriété : {txid}")

    def verify_opening(self, punk, opening):
        payload, salt = bytes.fromhex(opening["payload"]), bytes.fromhex(opening["salt"])
        if (opening["punk"] != punk or len(payload) != 184 or not payload.startswith(IMAGE_HEADER)
                or len(salt) != 32 or commitment(self.genesis, punk, salt, payload) != self.sealed[punk]):
            raise RuntimeError("La révélation ne correspond pas à l'empreinte publiée.")
        return payload

    def reveal(self, punk, source, output, *, export_png=False):
        carrier_payload = self.committed_payload(punk)
        claim = self.confirmed(punk, carrier_payload, is_bound(self.lab, self.genesis))
        if claim is None:
            raise RuntimeError("Visuel scellé : aucune attribution confirmée.")
        opening = json.loads(source.read_text())
        payload = self.verify_opening(punk, opening)
        if export_png:
            if opening.get("manifest") != self.digest or opening.get("claim") != claim["txid"]:
                raise RuntimeError("La révélation ne référence pas l'attribution confirmée.")
            write_png(output, payload)
        else:
            write_new(output, dict(manifest=self.digest, claim=claim["txid"], punk=punk,
                                   salt=opening["salt"], payload=opening["payload"]))
        print(f"Punk #{punk:04d} · bloc {claim['height']} · {claim['owner']} · {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node-port", type=int, default=19081)
    parser.add_argument("--wallet-port", type=int, required=True)
    parser.add_argument("--wallet-login-file", type=Path, required=True)
    parser.add_argument("--genesis", help="hash genesis attendu, déduit du manifeste officiel par défaut")
    commands = parser.add_subparsers(dest="action", required=True)

    prepare = commands.add_parser("seal", help="préparer le catalogue depuis les attributions confirmées")
    prepare.add_argument("--private-dir", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    for action in ("list", "mint", "reveal", "show"):
        command = commands.add_parser(action)
        if action != "list":
            command.add_argument("punk", type=int, choices=range(1, 129), metavar="NUMERO")
        command.add_argument("--manifest", type=Path)
        command.add_argument("--manifest-sha256")
        if action == "mint":
            command.add_argument("--address", required=True)
            command.add_argument("--max-fee-atomic", type=int, required=True)
        elif action in ("reveal", "show"):
            command.add_argument("--opening", type=Path, required=True)
            command.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    if (args.node_port == args.wallet_port
            or not all(1 <= port <= 65535 for port in (args.node_port, args.wallet_port))):
        parser.error("Ports invalides.")
    if args.genesis is not None and not TXID.fullmatch(args.genesis):
        parser.error("Hash genesis invalide.")
    if args.action == "seal" and args.genesis is None:
        parser.error("La préparation d'un catalogue exige --genesis.")
    if args.action != "seal" and bool(args.manifest) != bool(args.manifest_sha256):
        parser.error("Indique --manifest et --manifest-sha256 ensemble.")
    if args.action == "mint" and (not ADDRESS.fullmatch(args.address) or args.max_fee_atomic < 0):
        parser.error("Adresse principale ou plafond de frais invalide.")
    os.umask(0o077)
    lab = Lab(args.node_port, args.wallet_port, args.wallet_login_file)
    try:
        catalog = load_catalog()
        if args.action == "seal":
            seal(lab, args.genesis, catalog, args.private_dir, args.output)
        else:
            manifest = json.loads((args.manifest or ACTIVE_MANIFEST).read_text())
            genesis = args.genesis or manifest["genesis"]
            drop = Drop(lab, genesis, catalog, manifest, args.manifest_sha256 or ACTIVE_SHA256)
            if args.action == "list":
                print(json.dumps(drop.inventory(), indent=2))
            elif args.action == "mint":
                state = (Path.home() / ".local/state/anzero-punks-sealed" / genesis
                         / drop.digest / args.address / f"{args.punk:04d}")
                drop.mint(args.punk, args.address, state, args.max_fee_atomic)
            else:
                drop.reveal(args.punk, args.opening, args.output, export_png=args.action == "show")
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, EOFError, ImportError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
