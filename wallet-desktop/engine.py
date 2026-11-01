"""Own one wallet RPC child; never expose it to the LAN or disable authentication."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import tempfile
import time
from core import Rpc, WalletError, node_address


class Engine:
    def __init__(self):
        self.process = None
        self.temp = None
        self.rpc = None

    def start(self, binary, directory, daemon):
        if self.process is not None:
            raise WalletError("Un moteur a déjà été lancé dans cette session.")
        binary = Path(binary).expanduser().resolve()
        if not binary.is_file():
            raise WalletError("Sélectionnez le binaire wallet RPC compilé depuis ANzero.")
        directory = Path(directory).expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        daemon = node_address(daemon)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        user, password = 'anzero', secrets.token_hex(32)
        # The config contains only a short-lived RPC credential, never a wallet seed/password.
        # mkdtemp is private on POSIX; Windows uses the current user's temp directory ACL.
        self.temp = tempfile.TemporaryDirectory(prefix='anzero-rpc-')
        config = Path(self.temp.name) / 'rpc.conf'
        fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(f'rpc-login={user}:{password}\n')
        flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        try:
            self.process = subprocess.Popen([str(binary), '--config-file', str(config),
                '--wallet-dir', str(directory), '--rpc-bind-ip', '127.0.0.1',
                '--rpc-bind-port', str(port), '--daemon-address', daemon,
                '--untrusted-daemon', '--no-initial-sync',
                '--log-file', str(Path(self.temp.name) / 'engine.log'), '--log-level', '0'],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags)
            self.rpc = Rpc(port, user, password, timeout=2)
            last_error = 'Aucune réponse'
            for _ in range(100):
                if self.process.poll() is not None:
                    raise WalletError("Le moteur s’est arrêté au démarrage. Vérifiez le binaire et ses dépendances.")
                try:
                    self.rpc.call('get_version')
                    self.rpc.timeout = 120
                    return self.rpc
                except WalletError as exc:
                    last_error = str(exc)
                    time.sleep(0.1)
            raise WalletError("Le moteur ne répond pas après 10 secondes : " + last_error)
        except Exception:
            self.abort_start()
            raise

    def abort_start(self):
        # No wallet has been opened yet at this point.
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        self.process = None
        self.cleanup()

    def stop(self, has_wallet=True):
        if self.process is None:
            return
        if self.process.poll() is None:
            if has_wallet:
                self.rpc.call('stop_wallet')
            else:
                # The upstream stop_wallet RPC refuses when no wallet is open.
                # Only an empty, owned engine can be terminated directly.
                self.process.terminate()
            try:
                self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                raise WalletError("Arrêt encore en cours. Attendez puis réessayez ; aucun arrêt forcé effectué.") from None
        if has_wallet and self.process.returncode != 0:
            raise WalletError("Le moteur s’est arrêté avec une erreur. Vérifiez votre sauvegarde avant de fermer.")
        self.cleanup()

    def cleanup(self):
        if self.temp:
            self.temp.cleanup()
            self.temp = None
