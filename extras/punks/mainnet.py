#!/usr/bin/env python3
"""Inscription mainnet ANzero Punks en ligne de commande."""

import re
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import zlib

from punks import ADDRESS, IMAGE_HEADER, IMAGE_TAG, Lab, ONE_AN0, OWNER_HEADER, OWNER_TAG
from punks import TXID, canonical, save_json

CATALOG = Path(__file__).with_name("catalog-sha256.json")


def ownership_message(genesis, punk, image, owner):
    return dict(protocol="ANZERO-PUNKS-v1", network=f"mainnet:{genesis}", punk=punk,
                operation="claim", inscription_tx=image, owner=owner)


def amount(value):
    return f"{value // ONE_AN0}.{value % ONE_AN0:08d}"


def mainnet(node):
    status = node.call("get_info")
    if status.get("nettype") != "mainnet" or not status.get("synchronized"):
        raise RuntimeError("Le nœud ANzero doit être en mainnet et synchronisé.")
    return status


def confirmed_payload(lab, txid, tag, payload, *, strict=True):
    tx = lab.transactions([txid]).get(txid)
    if tx is None:
        return None
    extra = bytes(json.loads(tx["as_json"])["extra"])
    if extra[:1] != b"\x01" or extra[33:36 + len(payload)] != tag + payload:
        if not strict:
            return None
        raise RuntimeError(f"L'inscription de {txid} ne correspond pas au brouillon.")
    return tx


def existing_claims(node, status, genesis, punk, payload):
    tip = status["height"] - 1
    print(f"Recherche des inscriptions du Punk #{punk:04d} jusqu'au bloc {tip}…", flush=True)
    marker = OWNER_TAG + OWNER_HEADER + b"\x01" + punk.to_bytes(2, "big")
    found = []
    for start in range(0, tip + 1, 256):
        end = min(start + 255, tip)
        headers = node.call("get_block_headers_range", start_height=start, end_height=end,
                           fill_pow_hash=False)["headers"]
        if [item["height"] for item in headers] != list(range(start, end + 1)):
            raise RuntimeError("Le nœud a renvoyé un relevé de blocs incomplet.")
        wanted = {}
        for header in headers:
            if not header["num_txes"]:
                continue
            block = node.call("get_block", hash=header["hash"], fill_pow_hash=False)
            ids = block.get("tx_hashes", [])
            if len(ids) != header["num_txes"] or block["block_header"]["hash"] != header["hash"]:
                raise RuntimeError("Le nœud a renvoyé un bloc incohérent.")
            wanted.update((txid, header["height"]) for txid in ids)
        ids = list(wanted)
        for offset in range(0, len(ids), 100):
            batch = ids[offset:offset + 100]
            data = node.post("get_transactions", dict(txs_hashes=batch, decode_as_json=True))
            txs = {tx["tx_hash"]: tx for tx in data.get("txs", [])}
            if data.get("status") != "OK" or set(txs) != set(batch):
                raise RuntimeError("Le nœud a renvoyé un relevé de transactions incomplet.")
            for txid in batch:
                tx = txs[txid]
                if tx["in_pool"] or tx["block_height"] != wanted[txid]:
                    raise RuntimeError("La chaîne a changé pendant le relevé.")
                extra = bytes(json.loads(tx["as_json"])["extra"])
                if extra[:1] != b"\x01" or extra[33:33 + len(marker)] != marker:
                    continue
                proof = extra[36:266]
                if len(proof) != 230 or proof[137:142] != b"SigV2":
                    continue
                try:
                    owner = proof[40:137].decode("ascii")
                    signature = proof[137:].decode("ascii")
                except UnicodeDecodeError:
                    continue
                if not ADDRESS.fullmatch(owner) or not re.fullmatch(r"SigV2[1-9A-HJ-NP-Za-km-z]{88}", signature):
                    continue
                if not node.call("validate_address", wallet=True, address=owner).get("valid"):
                    continue
                image = proof[8:40].hex()
                image_tx = confirmed_payload(node, image, IMAGE_TAG, payload, strict=False)
                if image_tx is None or image_tx["in_pool"] or image_tx["block_height"] >= wanted[txid]:
                    continue
                if node.verify(ownership_message(genesis, punk, image, owner), owner, signature):
                    found.append(dict(txid=txid, image=image, owner=owner, height=wanted[txid]))
        if (end + 1) % 4096 == 0:
            print(f"Blocs vérifiés : {end + 1}/{tip + 1}", flush=True)
    anchor = node.call("get_block_header_by_height", height=tip)["block_header"]["hash"]
    if anchor != status["top_block_hash"]:
        raise RuntimeError("La chaîne a changé pendant le relevé. Relance la commande.")
    return found


def is_bound(node, genesis):
    info = mainnet(node)
    if node.call("get_block_header_by_height", height=0)["block_header"]["hash"] != genesis:
        raise RuntimeError("Le bloc genesis du nœud a changé.")
    return info


def stage(lab, genesis, punk, image_payload, owner, label, tag, payload, journal, max_fee):
    if journal.exists():
        draft = json.loads(journal.read_text())
    else:
        lab.call("refresh", wallet=True)
        result = lab.call(
            "transfer", wallet=True, account_index=0,
            destinations=[dict(address=owner, amount=ONE_AN0)], do_not_relay=True,
            get_tx_hex=True, an0_inscription_hex=payload.hex(),
        )
        draft = {key: result[key] for key in ("tx_hash", "tx_blob", "fee", "amount")}
    txid = draft["tx_hash"]
    if (not TXID.fullmatch(txid) or tag + payload not in bytes.fromhex(draft["tx_blob"])
            or draft["amount"] != ONE_AN0 or type(draft["fee"]) is not int or draft["fee"] < 0):
        raise RuntimeError("Le wallet RPC n'a pas produit le brouillon attendu. Utilise le binaire Punks.")
    current = confirmed_payload(lab, txid, tag, payload)
    if current is None:
        if draft["fee"] > max_fee:
            raise RuntimeError(f"Les frais de {amount(draft['fee'])} AN0 dépassent le plafond choisi.")
        print(f"Étape {label} · retour à ton wallet : 1 AN0 · frais : {amount(draft['fee'])} AN0")
        print(f"Adresse : {owner}\nTXID : {txid}")
        if input("Écris MINT pour envoyer cette transaction sur le mainnet : ").strip() != "MINT":
            print("Envoi annulé.")
            return None
        status = is_bound(lab, genesis)
        if existing_claims(lab, status, genesis, punk, image_payload):
            raise RuntimeError("Une revendication est maintenant visible. Envoi interrompu.")
        latest = mainnet(lab)
        if latest["top_block_hash"] != status["top_block_hash"]:
            raise RuntimeError("Un bloc est arrivé depuis le relevé. Relance pour vérifier le dernier bloc.")
        if not journal.exists():
            save_json(journal, draft)
        result = lab.post("send_raw_transaction",
                          dict(tx_as_hex=draft["tx_blob"], do_not_relay=False))
        if result.get("status") != "OK" or result.get("not_relayed"):
            raise RuntimeError(f"Soumission à vérifier pour {txid} : {result.get('reason') or result.get('status')}")
        print(f"Transaction {label} soumise : {txid}", flush=True)
        current = confirmed_payload(lab, txid, tag, payload)
    if current is None or current["in_pool"]:
        print(f"Attends que ton minage confirme {txid}, puis relance la même commande.")
        return None
    return txid


def write_png(path, payload):
    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
    scale = 32
    palette = [payload[i:i + 3] for i in range(8, 56, 3)]
    indexes = [index for value in payload[56:] for index in (value >> 4, value & 15)]
    rows = []
    for y in range(16):
        row = b"".join(palette[i] * scale for i in indexes[y * 16:(y + 1) * 16])
        rows.append((b"\x00" + row) * scale)
    size = scale * 16
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))
    with path.open("xb") as file:
        file.write(png)


def export_claim(claim, punk, payload, output):
    if output.exists():
        print(f"Le fichier {output} existe déjà. Choisis un nouveau chemin avec --output.")
    else:
        write_png(output, payload)
        print(f"Visuel : {output}")
    print(f"Punk #{punk:04d} · attribution initiale au bloc {claim['height']}")
    print(f"Adresse : {claim['owner']}\nTXID image : {claim['image']}\nTXID propriété : {claim['txid']}")


def run_mint(lab, genesis, punk, payload, owner, state, output, max_fee, known):
    if known:
        if known[0]["owner"] != owner:
            raise RuntimeError(f"Le Punk #{punk:04d} a déjà été inscrit par une autre adresse.")
        export_claim(known[0], punk, payload, output)
        return
    image_file, claim_file = state / "image.json", state / "claim.json"
    image = stage(lab, genesis, punk, payload, owner, "image", IMAGE_TAG, payload, image_file, max_fee)
    if image is None:
        return
    message = ownership_message(genesis, punk, image, owner)
    signature_file = state / "signature.json"
    if signature_file.exists():
        signature = json.loads(signature_file.read_text())
    else:
        signature = lab.call("sign", wallet=True, data=canonical(message), account_index=0,
                             address_index=0, signature_type="spend")["signature"]
    claim = (OWNER_HEADER + b"\x01" + punk.to_bytes(2, "big")
             + bytes.fromhex(image) + owner.encode("ascii") + signature.encode("ascii"))
    if (len(claim) != 230 or not signature.startswith("SigV2")
            or not lab.verify(message, owner, signature)):
        raise RuntimeError("La preuve de possession de l'adresse n'a pas été vérifiée.")
    if not signature_file.exists():
        save_json(signature_file, signature)
    txid = stage(lab, genesis, punk, payload, owner, "propriété", OWNER_TAG, claim, claim_file, max_fee)
    if txid is None:
        return
    confirmed = existing_claims(lab, is_bound(lab, genesis), genesis, punk, payload)
    if not confirmed or confirmed[0]["txid"] != txid:
        raise RuntimeError("Le registre ne reconnaît pas cette transaction comme premier claim valide.")
    export_claim(confirmed[0], punk, payload, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node-port", type=int, default=19081)
    parser.add_argument("--wallet-port", type=int, required=True)
    parser.add_argument("--wallet-login-file", type=Path, required=True)
    parser.add_argument("--genesis", required=True, help="hash mainnet attendu au bloc 0")
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in ("mint", "show"):
        command = subcommands.add_parser(name)
        command.add_argument("punk", type=int)
        command.add_argument("image", type=Path)
        command.add_argument("--output", type=Path, required=True)
        if name == "mint":
            command.add_argument("--address", required=True, help="adresse publique principale du wallet")
            command.add_argument("--max-fee-atomic", type=int, required=True,
                                 help="plafond par transaction, en unités de 0,00000001 AN0")
    args = parser.parse_args()
    if any(not 1 <= port <= 65535 for port in (args.node_port, args.wallet_port)):
        parser.error("Ports invalides.")
    if args.node_port == args.wallet_port or not TXID.fullmatch(args.genesis):
        parser.error("Les ports doivent différer et le hash genesis doit avoir 64 caractères hexadécimaux.")
    if not 1 <= args.punk <= 128:
        parser.error("Le numéro du Punk doit être compris entre 1 et 128.")
    if args.command == "mint" and (not ADDRESS.fullmatch(args.address) or args.max_fee_atomic < 0):
        parser.error("Adresse principale ou plafond de frais invalide.")
    if not args.output.parent.is_dir():
        parser.error("Le dossier de sortie du PNG n'existe pas.")

    os.umask(0o077)
    lab = Lab(args.node_port, args.wallet_port, args.wallet_login_file)
    try:
        payload = args.image.read_bytes()
        expected = json.loads(CATALOG.read_text())[str(args.punk)]
        if len(payload) != 184 or not payload.startswith(IMAGE_HEADER) or hashlib.sha256(payload).hexdigest() != expected:
            raise RuntimeError("Le visuel ne correspond pas au numéro de la collection ANzero Punks.")
        if args.command == "show":
            known = existing_claims(lab, is_bound(lab, args.genesis), args.genesis, args.punk, payload)
            if not known:
                raise RuntimeError("Aucune revendication valide confirmée pour ce Punk.")
            export_claim(known[0], args.punk, payload, args.output)
            return 0
        owner = lab.call("get_address", wallet=True, account_index=0)["address"]
        if owner != args.address:
            raise RuntimeError("Le wallet ouvert ne correspond pas à l'adresse choisie.")
        state = Path.home() / ".local/state/anzero-punks-mainnet" / args.genesis / owner / f"punk-{args.punk:04d}"
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (state / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            known = existing_claims(lab, is_bound(lab, args.genesis), args.genesis, args.punk, payload)
            run_mint(lab, args.genesis, args.punk, payload, owner, state, args.output,
                     args.max_fee_atomic, known)
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, EOFError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
