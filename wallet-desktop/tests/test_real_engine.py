"""Optional real ANzero RPC test. No real funds, daemon or network required."""
from pathlib import Path
import os
import secrets
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Engine
from core import WalletError


@unittest.skipUnless(os.environ.get('ANZERO_RPC_BINARY'), 'ANZERO_RPC_BINARY not supplied')
class RealEngineTests(unittest.TestCase):
    def test_offline_create_restore_reopen(self):
        engine = Engine()
        with tempfile.TemporaryDirectory(prefix='anzero-test-wallets-') as directory:
            rpc = engine.start(os.environ['ANZERO_RPC_BINARY'], directory, '127.0.0.1:1')
            try:
                password = secrets.token_hex(24)
                rpc.call('create_wallet', {'filename': 'original', 'password': password, 'language': 'English'})
                original = rpc.call('get_address', {'account_index': 0})['address']
                self.assertTrue(original.startswith('X8'))
                seed = rpc.call('query_key', {'key_type': 'mnemonic'})['key']
                self.assertEqual(len(seed.split()), 25)
                rpc.call('store')
                rpc.call('close_wallet')
                with self.assertRaises(WalletError):
                    rpc.call('open_wallet', {'filename': 'original', 'password': 'wrong'})
                rpc.call('restore_deterministic_wallet', {'filename': 'restored', 'password': password,
                    'seed': seed, 'restore_height': 0, 'seed_offset': '', 'language': 'English'})
                self.assertEqual(rpc.call('get_address', {'account_index': 0})['address'], original)
                rpc.call('store')
                rpc.call('close_wallet')
                rpc.call('open_wallet', {'filename': 'restored', 'password': password})
                self.assertEqual(rpc.call('get_address', {'account_index': 0})['address'], original)
                self.assertEqual(rpc.call('get_balance', {'account_index': 0})['balance'], 0)
                rpc.call('close_wallet')
                self.assertTrue((Path(directory) / 'original.keys').exists())
                self.assertTrue((Path(directory) / 'restored.keys').exists())
                seed = ''
            finally:
                try:
                    rpc.call('close_wallet')
                except WalletError:
                    pass
                engine.stop(has_wallet=False)


if __name__ == '__main__':
    unittest.main()
