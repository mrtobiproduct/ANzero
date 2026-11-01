from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import WalletError
from engine import Engine


class EngineTests(unittest.TestCase):
    def test_managed_process_uses_authenticated_loopback(self):
        engine = Engine()
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / 'rpc'
            binary.touch()
            process = MagicMock()
            process.poll.return_value = None
            process.returncode = 0
            captured = {}
            def spawn(args, **kwargs):
                captured['args'] = args
                captured['kwargs'] = kwargs
                config = Path(args[args.index('--config-file') + 1])
                captured['config'] = config.read_text()
                if os.name != 'nt':
                    self.assertEqual(config.stat().st_mode & 0o777, 0o600)
                return process
            rpc = MagicMock()
            with patch('engine.subprocess.Popen', side_effect=spawn), patch('engine.Rpc', return_value=rpc):
                engine.start(binary, Path(folder) / 'wallets', '127.0.0.1:19090')
                self.assertIn('rpc-login=anzero:', captured['config'])
                args = captured['args']
                self.assertEqual(args[args.index('--rpc-bind-ip') + 1], '127.0.0.1')
                self.assertIn('--untrusted-daemon', args)
                self.assertNotIn('--disable-rpc-login', args)
                self.assertNotIn('--rpc-login', args)
                self.assertNotIn(captured['config'].split(':')[1].strip(), ' '.join(args))
                self.assertIs(captured['kwargs']['stdin'], subprocess.DEVNULL)
                engine.stop()
                self.assertIsNone(engine.temp)
                rpc.call.assert_any_call('stop_wallet')

    def test_empty_engine_can_stop_without_stop_wallet(self):
        engine = Engine()
        engine.process = MagicMock()
        engine.process.poll.return_value = None
        engine.rpc = MagicMock()
        engine.stop(has_wallet=False)
        engine.process.terminate.assert_called_once()
        engine.rpc.call.assert_not_called()

    def test_failed_start_cleans_credential(self):
        engine = Engine()
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / 'rpc'
            binary.touch()
            with patch('engine.subprocess.Popen', side_effect=OSError('not executable')):
                with self.assertRaises(OSError):
                    engine.start(binary, Path(folder) / 'wallets', '127.0.0.1:19090')
            self.assertIsNone(engine.temp)

    def test_stop_timeout_never_kills_open_wallet(self):
        engine = Engine()
        engine.process = MagicMock()
        engine.process.poll.return_value = None
        engine.process.wait.side_effect = subprocess.TimeoutExpired('rpc', 15)
        engine.rpc = MagicMock()
        with self.assertRaises(WalletError):
            engine.stop()
        engine.process.kill.assert_not_called()
        engine.process.terminate.assert_not_called()


if __name__ == '__main__':
    unittest.main()
