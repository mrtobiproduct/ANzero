"""ANzero desktop wallet: exact amounts and authenticated local RPC only."""
from dataclasses import dataclass
from decimal import Decimal
import http.client
import json
import re
import urllib.error
import urllib.request

COIN = 100_000_000
MAX_ATOMIC = 21_000_000 * COIN


class WalletError(Exception):
    pass


def atomic(text):
    text = text.strip()
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,7})(?:[.,][0-9]{1,8})?", text):
        raise WalletError("Montant invalide : 8 décimales maximum, sans exposant.")
    result = int(Decimal(text.replace(',', '.')) * COIN)
    if not 0 < result <= MAX_ATOMIC:
        raise WalletError("Montant hors limites.")
    return result


def coins(value):
    if type(value) is not int or not 0 <= value <= MAX_ATOMIC:
        raise WalletError("Montant incohérent reçu du moteur.")
    return f"{value // COIN}.{value % COIN:08d}"


def wallet_name(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise WalletError("Nom : 1 à 64 lettres, chiffres, tirets ou underscores.")
    return value


def node_address(value):
    """Explicit endpoint; no credentials, paths, DNS aliases or URL query."""
    value = value.strip()
    match = re.fullmatch(r"(https?://)?([A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\]):([0-9]{1,5})", value)
    if not match or not 1 <= int(match[3]) <= 65535:
        raise WalletError("Nœud attendu : hôte:port ou https://hôte:port.")
    if match[2].endswith('.onion'):
        raise WalletError("Pour Tor, utilisez le tunnel local 127.0.0.1:19090 du kit.")
    return value


class Rpc:
    """Connection-scoped Digest handshake; no proxies, redirects or I/O retries."""
    def __init__(self, port, user, password, timeout=120):
        if type(port) is not int or not 1 <= port <= 65535:
            raise WalletError("Port RPC invalide.")
        self.port = port
        self.url = f"http://127.0.0.1:{port}/json_rpc"
        self.timeout = timeout
        self.credentials = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        self.credentials.add_password(None, self.url, user, password)

    def call(self, method, params=None):
        payload = json.dumps({"jsonrpc": "2.0", "id": "anzero-desktop",
                              "method": method, "params": params or {}}).encode()
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=self.timeout)
        headers = {"Content-Type": "application/json", "Connection": "keep-alive"}
        try:
            connection.request('POST', '/json_rpc', payload, headers)
            response = connection.getresponse()
            raw = response.read(8_388_609)
            if response.status == 401:
                # Monero-derived RPC nonces belong to this TCP connection.
                # urllib's opener closes the connection on 401, so use it only
                # to compute Digest while retaining the http.client socket.
                challenge = None
                for name, value in response.getheaders():
                    if name.lower() == 'www-authenticate' and value.lower().startswith('digest '):
                        candidate = urllib.request.parse_keqv_list(urllib.request.parse_http_list(value[7:]))
                        if candidate.get('algorithm', 'MD5') == 'MD5':
                            challenge = candidate
                            break
                if challenge is None or response.will_close:
                    raise WalletError("Le moteur ne propose pas une authentification Digest persistante compatible.")
                digest = urllib.request.HTTPDigestAuthHandler(self.credentials)
                request = urllib.request.Request(self.url, payload)
                authorization = digest.get_authorization(request, challenge)
                if not authorization:
                    raise WalletError("Authentification du moteur impossible.")
                headers['Authorization'] = 'Digest ' + authorization
                connection.request('POST', '/json_rpc', payload, headers)
                response = connection.getresponse()
                raw = response.read(8_388_609)
            if response.status != 200:
                raise WalletError(f"Le moteur répond HTTP {response.status}.")
            if len(raw) > 8_388_608:
                raise WalletError("Réponse RPC trop volumineuse.")
            result = json.loads(raw)
        except WalletError:
            raise
        except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException):
            raise WalletError("Communication avec le moteur interrompue. Pour un envoi, vérifiez l’historique avant toute nouvelle tentative.") from None
        finally:
            connection.close()
        if not isinstance(result, dict) or result.get('id') != 'anzero-desktop':
            raise WalletError("Réponse RPC invalide.")
        if 'error' in result:
            code = result['error'].get('code') if isinstance(result['error'], dict) else None
            messages = {-2: "Adresse invalide.", -4: "Préparation du transfert impossible.",
                        -17: "Fonds insuffisants.", -37: "Fonds disponibles insuffisants.",
                        -38: "Le moteur ne parvient pas à joindre le nœud.",
                        -19: "Pas assez de sorties disponibles pour construire la transaction.",
                        -13: "Aucun portefeuille ouvert.", -21: "Ce nom de portefeuille existe déjà.",
                        -22: "Mot de passe incorrect.", -1: "Opération refusée par le moteur."}
            raise WalletError(messages.get(code, f"Opération refusée par le moteur (code {code if type(code) is int else 'inconnu'})."))
        if not isinstance(result.get('result'), dict):
            raise WalletError("Résultat RPC invalide.")
        return result['result']


@dataclass(frozen=True)
class Prepared:
    address: str
    amount: int
    fee: int
    metadata: str
    tx_hash: str


class Wallet:
    def __init__(self, rpc):
        self.rpc = rpc
        self.pending = None

    def set_node(self, address):
        self.pending = None
        return self.rpc.call('set_daemon', {'address': node_address(address),
            'trusted': False, 'ssl_support': 'autodetect', 'ssl_allow_any_cert': False})

    def prepare(self, address, amount):
        self.pending = None
        amount = atomic(amount)
        address = address.strip()
        if not address or len(address) > 256 or any(c.isspace() for c in address):
            raise WalletError("Adresse invalide.")
        check = self.rpc.call('validate_address', {'address': address,
            'any_net_type': False, 'allow_openalias': False})
        if check.get('valid') is not True or check.get('nettype') != 'mainnet':
            raise WalletError("Cette adresse ne correspond pas au réseau ANzero principal.")
        balance = self.rpc.call('get_balance', {'account_index': 0})
        if amount > balance['unlocked_balance']:
            raise WalletError("Fonds disponibles insuffisants.")
        result = self.rpc.call('transfer', {'destinations': [{'address': address, 'amount': amount}],
            'account_index': 0, 'priority': 0, 'unlock_time': 0,
            'do_not_relay': True, 'get_tx_metadata': True})
        fee = result.get('fee')
        coins(fee)
        if result.get('amount') != amount or amount + fee > balance['unlocked_balance']:
            raise WalletError("Montant ou frais incohérents. Transaction non diffusée.")
        metadata, tx_hash = result.get('tx_metadata'), result.get('tx_hash')
        if not isinstance(metadata, str) or not re.fullmatch('[0-9a-fA-F]+', metadata):
            raise WalletError("Transaction préparée invalide.")
        if not isinstance(tx_hash, str) or not re.fullmatch('[0-9a-fA-F]{64}', tx_hash):
            raise WalletError("Identifiant de transaction invalide.")
        self.pending = Prepared(address, amount, fee, metadata, tx_hash)
        return self.pending

    def relay(self):
        prepared, self.pending = self.pending, None
        if prepared is None:
            raise WalletError("Aucune transaction à confirmer.")
        # Consume before network I/O: never automatically retry an ambiguous send.
        result = self.rpc.call('relay_tx', {'hex': prepared.metadata})
        if result.get('tx_hash') != prepared.tx_hash:
            raise WalletError("Réponse d’envoi inattendue. Vérifiez l’historique avant de recommencer.")
        return prepared.tx_hash
