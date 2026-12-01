"""Checks for anchored AN0 Punk ownership and delayed image release."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import mainnet
import sealed


class SealedTests(unittest.TestCase):
    def setUp(self):
        self.catalog = mainnet.load_catalog()
        self.genesis = "0" * 64
        self.block_hash = "1" * 64
        self.txid = "3" * 64
        self.owner = "X8" + "A" * 95
        self.punk = 5
        self.image = self.catalog[self.punk]
        self.salt = bytes(range(32))
        self.legacy = {2: {"txid": "2" * 64, "height": 12}}
        self.lab = Mock()
        self.lab.header_hash.return_value = self.block_hash
        self.manifest = dict(protocol=sealed.PROTOCOL, genesis=self.genesis,
                             snapshot=dict(height=20, hash=self.block_hash),
                             legacy={"2": self.legacy[2]["txid"]},
                             sealed={str(punk): hashlib.sha256(str(punk).encode()).hexdigest()
                                     for punk in self.catalog if punk != 2})
        self.manifest["sealed"][str(self.punk)] = sealed.commitment(
            self.genesis, self.punk, self.salt, self.image
        )
        self.digest = sealed.manifest_hash(self.manifest)

    def drop(self):
        with patch.object(sealed, "is_bound", return_value={"height": 21}), patch.object(
            sealed, "scan_claims", return_value=self.legacy
        ):
            return sealed.Drop(self.lab, self.genesis, self.catalog, self.manifest, self.digest)

    def test_official_manifest_is_pinned_and_preserves_known_punks(self):
        manifest = json.loads(sealed.ACTIVE_MANIFEST.read_text())
        legacy, available = sealed.split_ids(manifest)
        self.assertEqual(sealed.manifest_hash(manifest), sealed.ACTIVE_SHA256)
        self.assertEqual(set(legacy), {2, 3, 4})
        self.assertEqual(len(available), 125)

    def test_inventory_preserves_earlier_claim_and_skips_late_legacy_claim(self):
        drop = self.drop()
        with patch.object(sealed, "is_bound", return_value={"height": 30}), patch.object(
            sealed, "scan_claims", side_effect=[
                {5: {"height": 23}, 6: {"height": 23}},
                {2: {"height": 14}, 5: {"height": 24}, 6: {"height": 23}},
            ]
        ):
            inventory = drop.inventory()
        self.assertEqual(set(inventory["claimed"]), {5})
        self.assertEqual(set(inventory["legacy"]), {2, 6})
        self.assertEqual(len(inventory["available"]), 125)
        self.assertNotIn(5, inventory["available"])
        self.assertNotIn(6, inventory["available"])

    def test_manifest_cannot_replace_existing_punk(self):
        self.manifest["sealed"]["2"] = self.manifest["legacy"].pop("2")
        self.digest = sealed.manifest_hash(self.manifest)
        with self.assertRaisesRegex(RuntimeError, "conserve pas"):
            self.drop()

    def test_legacy_claim_before_new_claim_has_priority(self):
        drop = self.drop()
        with patch.object(sealed, "scan_claims", side_effect=[
            {self.punk: dict(height=24)}, {self.punk: dict(height=23)},
        ]):
            with self.assertRaisesRegex(RuntimeError, "inscription d'origine"):
                drop.confirmed(self.punk, drop.committed_payload(self.punk), {})

    def test_carrier_is_184_bytes_and_does_not_contain_the_opening(self):
        raw = self.drop().committed_payload(self.punk)
        self.assertEqual(len(raw), 184)
        self.assertTrue(raw.startswith(sealed.IMAGE_HEADER))
        self.assertNotIn(self.image[8:56], raw)
        self.assertNotIn(self.salt, raw)

    def test_mint_builds_commitment_and_ownership_without_revealing_the_image(self):
        drop = self.drop()
        carrier = drop.committed_payload(self.punk)
        self.lab.call.return_value = {"signature": "SigV2" + "A" * 88}
        self.lab.verify.return_value = True
        commitment_tx, claim_tx = "6" * 64, "7" * 64
        with TemporaryDirectory() as directory:
            with (patch.object(sealed, "is_bound"),
                  patch.object(drop, "confirmed", side_effect=[None, {"txid": claim_tx}]),
                  patch.object(sealed, "stage", side_effect=[commitment_tx, claim_tx]) as stage,
                  patch("builtins.print")):
                drop.mint_locked(self.punk, self.owner, Path(directory), 1000, carrier)
            self.assertEqual(stage.call_count, 2)
            self.assertEqual(stage.call_args_list[0].args[7], carrier)
            proof = stage.call_args_list[1].args[7]
            self.assertIn(bytes.fromhex(commitment_tx), proof)
            self.assertNotIn(self.salt, proof)
            self.assertNotIn(self.image[8:56], proof)
            self.assertIn(self.digest, self.lab.call.call_args.kwargs["data"])

    def test_reveal_waits_and_verifies_opening(self):
        drop = self.drop()
        claim = dict(txid=self.txid, owner=self.owner, height=25)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            opening, published, png = root / "private.json", root / "reveal.json", root / "punk.png"
            real = dict(punk=self.punk, salt=self.salt.hex(), payload=self.image.hex())
            opening.write_text(json.dumps(real))
            with patch.object(sealed, "is_bound"), patch.object(drop, "confirmed", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "aucune attribution"):
                    drop.reveal(self.punk, opening, published)
                self.assertFalse(published.exists())
            with (patch.object(sealed, "is_bound"),
                  patch.object(drop, "confirmed", return_value=claim), patch("builtins.print")):
                opening.write_text(json.dumps(dict(real, salt=(bytes(32)).hex())))
                with self.assertRaisesRegex(RuntimeError, "empreinte"):
                    drop.reveal(self.punk, opening, published)
                opening.write_text(json.dumps(real))
                drop.reveal(self.punk, opening, published)
                drop.reveal(self.punk, published, png, export_png=True)
                self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_private_catalog_leaves_minted_punk_and_publishes_only_hashes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            private, public = root / "private", root / "catalog.json"
            status = dict(height=21, top_block_hash=self.block_hash)
            with (patch.object(sealed, "is_bound", return_value=status),
                  patch.object(sealed, "scan_claims", return_value=self.legacy), patch("builtins.print")):
                sealed.seal(self.lab, self.genesis, self.catalog, private, public)
            manifest = json.loads(public.read_text())
            self.assertEqual(manifest["legacy"], {"2": self.legacy[2]["txid"]})
            self.assertEqual(len(manifest["sealed"]), 127)
            self.assertFalse((private / "0002.json").exists())
            public_bytes = public.read_text()
            generated = []
            for item in private.iterdir():
                opening = json.loads(item.read_text())
                payload = bytes.fromhex(opening["payload"])
                salt = bytes.fromhex(opening["salt"])
                generated.append(payload)
                self.assertNotIn(opening["salt"], public_bytes)
                self.assertNotIn(opening["payload"], public_bytes)
                self.assertEqual(manifest["sealed"][str(opening["punk"])],
                                 sealed.commitment(self.genesis, opening["punk"], salt, payload))
            self.assertEqual(len(set(generated)), 127)
            self.assertTrue(set(generated).isdisjoint(self.catalog.values()))


if __name__ == "__main__":
    unittest.main()
