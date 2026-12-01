"""Tests for the bundled collection and mainnet inscription registry."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import mainnet
from punks import IMAGE_TAG, OWNER_HEADER, OWNER_TAG


class MainnetTests(unittest.TestCase):
    def test_all_128_visuals_are_available_and_distinct(self):
        catalog = mainnet.load_catalog()
        self.assertEqual(list(catalog), list(range(1, 129)))
        self.assertEqual(len(set(catalog.values())), 128)

    def test_png_is_hidden_until_ownership_is_confirmed(self):
        owner = "X8" + "A" * 95
        image, claim, genesis = "1" * 64, "2" * 64, "3" * 64
        payload = mainnet.load_catalog()[1]
        lab = Mock()
        lab.call.return_value = {"signature": "SigV2" + "A" * 88}
        lab.verify.return_value = True
        with TemporaryDirectory() as directory:
            state = Path(directory)
            png = state / "punk.png"
            args = (lab, genesis, 1, payload, owner, state, png, 10000000, None)
            with patch("builtins.print"), patch.object(mainnet, "stage", side_effect=[image, None]):
                mainnet.run_mint(*args)
            self.assertFalse(png.exists())
            confirmed = {1: dict(txid=claim, image=image, owner=owner, height=2)}
            with (patch("builtins.print"),
                  patch.object(mainnet, "stage", side_effect=[image, claim]),
                  patch.object(mainnet, "is_bound"),
                  patch.object(mainnet, "scan_claims", return_value=confirmed)):
                mainnet.run_mint(*args)
            self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_registry_checks_payload_signature_and_first_valid_claim(self):
        catalog = mainnet.load_catalog()
        genesis, tip = "1" * 64, "2" * 64
        owner, other = "X8" + "A" * 95, "X8" + "B" * 95
        sig, bad_sig = "SigV2" + "A" * 88, "SigV2" + "B" * 88
        image1, image128 = "3" * 64, "4" * 64
        superseded, wrong_image, wrong_signature, first, last = map(lambda n: str(n) * 64, range(5, 10))
        prefix = b"\x01" + bytes(32)

        def tx(height, extra):
            return dict(in_pool=False, block_height=height, as_json=json.dumps({"extra": list(extra)}))

        def proof(punk, image, address, signature):
            return (prefix + OWNER_TAG + OWNER_HEADER + b"\x01" + punk.to_bytes(2, "big")
                    + bytes.fromhex(image) + address.encode() + signature.encode())

        records = {
            image1: tx(1, prefix + IMAGE_TAG + catalog[1]),
            image128: tx(1, prefix + IMAGE_TAG + catalog[128]),
            wrong_image: tx(2, proof(128, image1, owner, sig)),
            wrong_signature: tx(2, proof(1, image1, other, bad_sig)),
            first: tx(2, proof(1, image1, owner, sig)),
            superseded: tx(2, proof(1, image1, other, sig)),
            last: tx(2, proof(128, image128, other, sig)),
        }
        blocks = {genesis: [], "0" * 64: [image1, image128],
                  tip: [wrong_image, wrong_signature, first, superseded, last]}
        node = Mock()

        def call(method, **params):
            if method == "get_block_headers_range":
                return {"headers": [dict(height=i, hash=h, num_txes=len(ids))
                                    for i, (h, ids) in enumerate(blocks.items())]}
            if method == "get_block":
                h = params["hash"]
                return dict(block_header={"hash": h}, tx_hashes=blocks[h])
            if method == "validate_address":
                return {"valid": params["address"] in {owner, other}}
            if method == "get_block_header_by_height":
                return {"block_header": {"hash": tip}}
            self.fail(f"Unexpected RPC method {method}")

        node.call.side_effect = call
        node.post.side_effect = lambda _, params: {
            "status": "OK", "txs": [dict(tx_hash=k, **records[k]) for k in params["txs_hashes"]],
        }
        node.transactions.side_effect = lambda ids: {k: records[k] for k in ids}
        node.verify.side_effect = lambda message, _, signature: (
            message["network"] == "mainnet:" + genesis and signature == sig
        )
        with patch("sys.stderr"):
            claimed = mainnet.scan_claims(node, {"height": 3, "top_block_hash": tip}, genesis, catalog)
        self.assertEqual(set(claimed), {1, 128})
        self.assertEqual(claimed[1]["txid"], first)
        self.assertEqual(claimed[1]["owner"], owner)
        self.assertEqual(claimed[128]["txid"], last)


if __name__ == "__main__":
    unittest.main()
