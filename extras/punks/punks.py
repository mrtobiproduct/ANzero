#!/usr/bin/env python3
"""Read or mint ANzero Punks on a local regtest chain."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

IMAGE_HEADER = b"AN0I" + bytes((1, 16, 16, 16))
IMAGE_TAG = bytes.fromhex("02b801")
OWNER_HEADER = b"AN0O" + bytes((1,))
OWNER_TAG = bytes.fromhex("02e601")
TXID = re.compile(r"[0-9a-f]{64}")
ADDRESS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{97}")
ONE_AN0 = 100_000_000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class Lab:
    def __init__(self, node_port, wallet_port, login_file):
        self.node_port = node_port
        self.wallet_port = wallet_port
        self.login_file = login_file

    def post(self, path, data, wallet=False):
        port = self.wallet_port if wallet else self.node_port
        command = ["curl", "--disable", "--noproxy", "*", "--silent", "--show-error",
                   "--fail-with-body", "--max-time", "120",
                   "--header", "Content-Type: application/json",
                   "--data-binary", canonical(data), f"http://127.0.0.1:{port}/{path}"]
        config = None
        if wallet:
            command.extend(("--config", "-", "--digest"))
            config = "user = " + json.dumps(self.login_file.read_text().strip()) + "\n"
        response = subprocess.run(command, input=config, text=True, capture_output=True)
        if response.returncode:
            raise RuntimeError(f"Local RPC {port} failed: {response.stderr.strip()[:300]}")
        return json.loads(response.stdout)

    def call(self, method, wallet=False, **params):
        response = self.post("json_rpc", dict(jsonrpc="2.0", id=1, method=method, params=params),
                             wallet=wallet)
        if "result" not in response:
            raise RuntimeError(f"{method}: {response.get('error', 'missing RPC result')}")
        return response["result"]

    def regtest_only(self):
        if self.call("get_info").get("nettype") != "fakechain":
            raise RuntimeError("The daemon must report fakechain (start it with --regtest).")

    def header_hash(self, height):
        return self.call("get_block_header_by_height", height=height)["block_header"]["hash"]

    def transactions(self, ids):
        result = self.post("get_transactions", dict(txs_hashes=ids, decode_as_json=True))
        if result.get("status") != "OK":
            raise RuntimeError(f"get_transactions: {result.get('status')}")
        return {tx["tx_hash"]: tx for tx in result.get("txs", [])}

    def verify(self, message, address, signature):
        proof = self.call("verify", wallet=True, data=canonical(message), address=address,
                          signature=signature)
        return proof.get("good") and proof.get("signature_type") == "spend"


def ownership_message(punk, **fields):
    return dict(protocol="ANZERO-PUNKS-v1", network="lab-v1", punk=punk, **fields)


def scan(lab):
    tip = lab.call("get_block_count")["count"] - 1
    tip_hash = lab.header_hash(tip)
    images, entries, history = set(), {}, []
    for height in range(1, tip + 1):
        ids = lab.call("get_block", height=height).get("tx_hashes", [])
        if not ids:
            continue
        txs = lab.transactions(ids)
        for txid in ids:
            tx = txs.get(txid)
            if tx is None or tx["in_pool"] or tx["block_height"] != height:
                raise RuntimeError("The chain changed during the scan. Retry.")
            extra = bytes(json.loads(tx["as_json"])["extra"])
            if extra[:1] != b"\x01":
                continue
            if len(extra) >= 220 and extra[33:44] == IMAGE_TAG + IMAGE_HEADER:
                images.add(txid)
            if len(extra) < 266 or extra[33:36] != OWNER_TAG:
                continue
            payload = extra[36:266]
            if not payload.startswith(OWNER_HEADER) or payload[5] not in (1, 2):
                continue
            punk = int.from_bytes(payload[6:8], "big")
            if not 1 <= punk <= 128:
                continue
            try:
                address = payload[40:137].decode("ascii")
                signature = payload[137:].decode("ascii")
            except UnicodeDecodeError:
                continue
            if not ADDRESS.fullmatch(address) or not signature.startswith("SigV2"):
                continue
            ref = payload[8:40].hex()
            if payload[5] == 1:
                if punk in entries or ref not in images:
                    continue
                signer, image = address, ref
                message = ownership_message(punk, operation="claim", inscription_tx=image,
                                            owner=address)
            else:
                if punk not in entries:
                    continue
                signer, image, previous = entries[punk]
                if ref != previous:
                    continue
                message = ownership_message(punk, operation="transfer", inscription_tx=image,
                                            sender=signer, recipient=address, previous=ref)
            if not lab.verify(message, signer, signature):
                continue
            event = dict(message=canonical(message), signature=signature)
            entries[punk] = (address, image, hashlib.sha256(canonical(event).encode()).hexdigest())
            history.append(dict(block=height, txid=txid, punk=punk, owner=address,
                                operation=message["operation"]))
    if lab.header_hash(tip) != tip_hash:
        raise RuntimeError("The chain changed during the scan. Retry.")
    return dict(punks={str(k): dict(owner=v[0], image_tx=v[1]) for k, v in entries.items()},
                history=history)


def save_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(value, handle)
            handle.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def publish(lab, owner, payload, journal):
    tag = IMAGE_TAG if len(payload) == 184 else OWNER_TAG
    if journal.exists():
        draft = json.loads(journal.read_text())
    else:
        lab.call("refresh", wallet=True)
        result = lab.call("transfer", wallet=True, account_index=0,
                          destinations=[dict(address=owner, amount=ONE_AN0)],
                          do_not_relay=True, get_tx_hex=True, an0_inscription_hex=payload.hex())
        draft = dict(tx_hash=result["tx_hash"], tx_blob=result["tx_blob"])
        if not TXID.fullmatch(draft["tx_hash"]) or tag + payload not in bytes.fromhex(draft["tx_blob"]):
            raise RuntimeError("The wallet RPC did not prepare the inscription. Apply the lab patch.")
        save_json(journal, draft)
    txid = draft["tx_hash"]
    if not TXID.fullmatch(txid) or tag + payload not in bytes.fromhex(draft["tx_blob"]):
        raise RuntimeError("The saved transaction does not match this inscription.")
    current = lab.transactions([txid]).get(txid)
    if current is None:
        lab.regtest_only()
        result = lab.post("send_raw_transaction",
                          dict(tx_as_hex=draft["tx_blob"], do_not_relay=False))
        if result.get("status") != "OK":
            raise RuntimeError(f"Transaction {txid}: {result.get('reason') or result.get('status')}")
        current = lab.transactions([txid]).get(txid)
    if current is not None and current["in_pool"]:
        generated = lab.call("generateblocks", amount_of_blocks=1, wallet_address=owner)
        if generated.get("status") != "OK":
            raise RuntimeError(f"Could not mine the regtest confirmation for {txid}.")
        current = lab.transactions([txid]).get(txid)
    if current is None or current["in_pool"]:
        raise RuntimeError(f"Transaction {txid} is not confirmed. Retry with the same state directory.")
    extra = bytes(json.loads(current["as_json"])["extra"])
    if extra[33:36 + len(payload)] != tag + payload:
        raise RuntimeError(f"Confirmed inscription {txid} has an unexpected extra field.")
    return txid


def mint(lab, punk, payload, state_dir):
    if len(payload) != 184 or not payload.startswith(IMAGE_HEADER):
        raise RuntimeError("Expected an AN0I v1 16×16 image payload (.an0i, 184 bytes).")
    owner = lab.call("get_address", wallet=True, account_index=0)["address"]
    if not ADDRESS.fullmatch(owner):
        raise RuntimeError("Expected a standard 97-character ANzero wallet address.")
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    job = hashlib.sha256(canonical([lab.header_hash(0), owner, punk, payload.hex()]).encode()).hexdigest()
    with (state_dir / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        image_file = state_dir / f"{job}-image.json"
        claim_file = state_dir / f"{job}-claim.json"
        registered = scan(lab)["punks"].get(str(punk))
        if registered is not None:
            if claim_file.exists() and image_file.exists():
                image = json.loads(image_file.read_text())["tx_hash"]
                if registered == dict(owner=owner, image_tx=image):
                    return registered
            raise RuntimeError(f"Punk #{punk:04d} is already registered.")
        image = publish(lab, owner, payload, image_file)
        message = ownership_message(punk, operation="claim", inscription_tx=image, owner=owner)
        signature_file = state_dir / f"{job}-signature.json"
        if signature_file.exists():
            signature = json.loads(signature_file.read_text())
        else:
            signature = lab.call("sign", wallet=True, data=canonical(message), account_index=0,
                                 address_index=0, signature_type="spend")["signature"]
        if not lab.verify(message, owner, signature):
            raise RuntimeError("The ownership signature is invalid.")
        claim = OWNER_HEADER + b"\x01" + punk.to_bytes(2, "big") + bytes.fromhex(image)
        claim += owner.encode("ascii") + signature.encode("ascii")
        if len(claim) != 230 or not signature.startswith("SigV2"):
            raise RuntimeError("Expected a 230-byte AN0O ownership payload.")
        if not signature_file.exists():
            save_json(signature_file, signature)
        publish(lab, owner, claim, claim_file)
        registered = scan(lab)["punks"].get(str(punk))
        if registered != dict(owner=owner, image_tx=image):
            raise RuntimeError(f"The chain did not register the claim for Punk #{punk:04d}.")
        return registered


def show(lab, punk, output):
    entry = scan(lab)["punks"].get(str(punk))
    if entry is None:
        raise RuntimeError(f"Punk #{punk:04d} is not registered.")
    tx = lab.transactions([entry["image_tx"]]).get(entry["image_tx"])
    if tx is None or tx["in_pool"]:
        raise RuntimeError("The image transaction is not confirmed. Refresh the registry and retry.")
    extra = bytes(json.loads(tx["as_json"])["extra"])
    payload = extra[36:220]
    if (extra[:1] != b"\x01" or extra[33:36] != IMAGE_TAG
            or len(payload) != 184 or not payload.startswith(IMAGE_HEADER)):
        raise RuntimeError("The confirmed transaction has an invalid image payload.")
    try:
        from PIL import Image
        from generate import decode
    except ImportError as error:
        raise RuntimeError("Install Pillow from extras/punks/requirements.txt to export a PNG.") from error
    image = decode(payload).resize((512, 512), Image.Resampling.NEAREST)
    with output.open("xb") as file:
        image.save(file, format="PNG")
    return dict(punk=punk, **entry, png=str(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node-port", type=int, default=19281)
    parser.add_argument("--wallet-port", type=int, default=19283)
    parser.add_argument("--wallet-login-file", type=Path)
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("list", help="read the confirmed inscription registry")
    mint_parser = subcommands.add_parser("mint", help="broadcast two regtest transactions")
    mint_parser.add_argument("punk", type=int, metavar="ID")
    mint_parser.add_argument("image", type=Path, metavar="IMAGE.an0i")
    mint_parser.add_argument("--state-dir", type=Path, required=True)
    mint_parser.add_argument("--broadcast", action="store_true", required=True)
    show_parser = subcommands.add_parser("show", help="export a confirmed inscription as a PNG")
    show_parser.add_argument("punk", type=int, metavar="ID")
    show_parser.add_argument("--output", type=Path, required=True, metavar="FILE.png")
    args = parser.parse_args()
    if any(not 1 <= p <= 65535 for p in (args.node_port, args.wallet_port)):
        parser.error("Ports must be between 1 and 65535.")
    if args.node_port == args.wallet_port:
        parser.error("The node and wallet ports must differ.")
    if args.command in ("mint", "show") and not 1 <= args.punk <= 128:
        parser.error("Punk IDs must be between 1 and 128.")
    login = args.wallet_login_file or Path(f"monero-wallet-rpc.{args.wallet_port}.login")
    lab = Lab(args.node_port, args.wallet_port, login)
    try:
        lab.regtest_only()
        if args.command == "list":
            result = scan(lab)
        elif args.command == "show":
            result = show(lab, args.punk, args.output)
        else:
            result = mint(lab, args.punk, args.image.read_bytes(), args.state_dir)
        print(json.dumps(result, indent=2))
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
