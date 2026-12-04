import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import MAX_ATOMIC, Rpc, Wallet, WalletError, atomic, coins, node_address, wallet_name


class FakeRpc:
    def __init__(self):
        self.calls = []
        self.fail_relay = False
        self.valid = True
        self.result = {'amount': 100_000_001, 'fee': 200, 'tx_metadata': 'ab12', 'tx_hash': 'a' * 64}

    def call(self, method, params=None):
        self.calls.append((method, params))
        if method == 'validate_address':
            return {'valid': self.valid, 'nettype': 'mainnet'}
        if method == 'get_balance':
            return {'unlocked_balance': 200_000_000}
        if method == 'transfer':
            return self.result.copy()
        if method == 'relay_tx':
            if self.fail_relay:
                raise WalletError('network interrupted')
            return {'tx_hash': 'a' * 64}
        return {}


class AmountTests(unittest.TestCase):
    def test_exact_units(self):
        self.assertEqual(atomic('0.00000001'), 1)
        self.assertEqual(atomic('1,00000001'), 100_000_001)
        self.assertEqual(atomic('21000000'), MAX_ATOMIC)
        self.assertEqual(coins(100_000_001), '1.00000001')

    def test_reject_unsafe_amounts(self):
        for value in ['0', '-1', 'NaN', 'Infinity', '1e2', '1.000000001', '21000001', '01', '1_000', '1 000', '0.000000001']:
            with self.subTest(value=value), self.assertRaises(WalletError):
                atomic(value)

    def test_reject_noninteger_rpc_amounts(self):
        for value in [True, 1.0, '1', -1, MAX_ATOMIC + 1, None]:
            with self.subTest(value=value), self.assertRaises(WalletError):
                coins(value)

    def test_names(self):
        self.assertEqual(wallet_name('wallet-2'), 'wallet-2')
        for value in ['../keys', '.', '..', '/tmp/a', 'a:b', 'a\\b', '', 'a\nb']:
            with self.subTest(value=value), self.assertRaises(WalletError):
                wallet_name(value)

    def test_nodes(self):
        for value in ['127.0.0.1:19090', 'https://example.org:443', '[::1]:19181']:
            self.assertEqual(node_address(value), value)
        for value in ['x:0', 'x:65536', 'https://user:pass@host:80', 'x:80/path', 'x:80\nrpc-login=x:y', 'test.onion:80', 'http://x:80?x=y']:
            with self.subTest(value=value), self.assertRaises(WalletError):
                node_address(value)


class PaymentTests(unittest.TestCase):
    def setUp(self):
        self.rpc = FakeRpc()
        self.wallet = Wallet(self.rpc)

    def prepare(self):
        return self.wallet.prepare('X8test', '1.00000001')

    def test_prepare_never_relays_and_checks_fees(self):
        tx = self.prepare()
        self.assertEqual(tx.amount, 100_000_001)
        self.assertEqual(tx.fee, 200)
        transfer = next(p for m, p in self.rpc.calls if m == 'transfer')
        self.assertIs(transfer['do_not_relay'], True)
        self.assertIs(transfer['get_tx_metadata'], True)
        self.assertNotIn('relay_tx', [m for m, _ in self.rpc.calls])

    def test_confirmation_consumed_once(self):
        self.prepare()
        self.assertEqual(self.wallet.relay(), 'a' * 64)
        with self.assertRaises(WalletError):
            self.wallet.relay()
        self.assertEqual(sum(m == 'relay_tx' for m, _ in self.rpc.calls), 1)

    def test_ambiguous_send_never_retries(self):
        self.prepare()
        self.rpc.fail_relay = True
        with self.assertRaises(WalletError):
            self.wallet.relay()
        with self.assertRaises(WalletError):
            self.wallet.relay()
        self.assertEqual(sum(m == 'relay_tx' for m, _ in self.rpc.calls), 1)

    def test_invalid_destination_clears_previous_preparation(self):
        self.prepare()
        self.rpc.valid = False
        with self.assertRaises(WalletError):
            self.prepare()
        self.assertIsNone(self.wallet.pending)

    def test_mismatched_amount_not_sendable(self):
        self.rpc.result['amount'] += 1
        with self.assertRaises(WalletError):
            self.prepare()
        self.assertIsNone(self.wallet.pending)

    def test_fee_exceeds_balance(self):
        self.rpc.result['fee'] = 100_000_000
        with self.assertRaises(WalletError):
            self.prepare()
        self.assertIsNone(self.wallet.pending)

    def test_node_always_untrusted_and_invalidates_prepared(self):
        self.prepare()
        self.wallet.set_node('127.0.0.1:19090')
        self.assertIsNone(self.wallet.pending)
        self.assertIs(self.rpc.calls[-1][1]['trusted'], False)
        self.assertIs(self.rpc.calls[-1][1]['ssl_allow_any_cert'], False)


class RpcTransportTests(unittest.TestCase):
    """Exercise actual HTTP Digest on loopback with a deliberately fake wallet."""
    def setUp(self):
        self.received = []
        self.mode = 'ok'
        case = self
        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def setup(self):
                super().setup()
                self.nonce = secrets.token_hex(16)
            def log_message(self, *args):
                pass
            def do_POST(self):
                raw = self.rfile.read(int(self.headers['Content-Length']))
                auth = self.headers.get('Authorization', '')
                if not auth.startswith('Digest '):
                    self.send_response(401)
                    self.send_header('WWW-Authenticate', f'Digest realm="anzero-test", nonce="{self.nonce}", algorithm=MD5, qop="auth"')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                fields = urllib.request.parse_keqv_list(urllib.request.parse_http_list(auth[7:]))
                md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
                ha1 = md5('anzero:anzero-test:password')
                ha2 = md5('POST:/json_rpc')
                expected = md5(f'{ha1}:{self.nonce}:{fields["nc"]}:{fields["cnonce"]}:auth:{ha2}')
                if fields['nonce'] != self.nonce or fields['response'] != expected:
                    self.send_response(403)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                case.received.append(json.loads(raw))
                if case.mode == 'redirect':
                    self.send_response(307)
                    self.send_header('Location', 'http://example.invalid/steal')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                result = {'jsonrpc': '2.0', 'id': 'anzero-desktop', 'result': {'version': 1}}
                if case.mode == 'error':
                    result = {'id': 'anzero-desktop', 'error': {'code': -22, 'message': 'PRIVATE_SEED_DO_NOT_SHOW'}}
                body = json.dumps(result).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.rpc = Rpc(self.server.server_port, 'anzero', 'password', timeout=2)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_digest_authenticated_request(self):
        self.assertEqual(self.rpc.call('get_version')['version'], 1)
        self.assertEqual(len(self.received), 1)

    def test_remote_error_does_not_disclose_body(self):
        self.mode = 'error'
        with self.assertRaises(WalletError) as caught:
            self.rpc.call('open_wallet', {'password': 'private'})
        self.assertNotIn('PRIVATE', str(caught.exception))
        self.assertIn('Mot de passe', str(caught.exception))

    def test_redirect_rejected(self):
        self.mode = 'redirect'
        with self.assertRaises(WalletError):
            self.rpc.call('get_version')

    def test_environment_proxy_not_used(self):
        with patch.dict('os.environ', {'HTTP_PROXY': 'http://127.0.0.1:1', 'http_proxy': 'http://127.0.0.1:1'}):
            rpc = Rpc(self.server.server_port, 'anzero', 'password', timeout=2)
            self.assertEqual(rpc.call('get_version')['version'], 1)


if __name__ == '__main__':
    unittest.main()
