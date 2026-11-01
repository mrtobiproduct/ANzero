#!/usr/bin/env bash
# Shared local configuration; no secrets belong in the public config.
set -euo pipefail
umask 077
AN0_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
AN0_ONION=${AN0_ONION:-htbsp2ucye25g4tg2pt45a3f6rpnjrfaah35qdvz4gzf2ff37y5ihdqd.onion}
AN0_REMOTE_P2P_PORT=${AN0_REMOTE_P2P_PORT:-19080}
AN0_REMOTE_RPC_PORT=${AN0_REMOTE_RPC_PORT:-19089}
AN0_SOCKS_PORT=${AN0_SOCKS_PORT:-19050}
AN0_LOCAL_RPC_TUNNEL_PORT=${AN0_LOCAL_RPC_TUNNEL_PORT:-19090}
AN0_LOCAL_P2P_TUNNEL_PORT=${AN0_LOCAL_P2P_TUNNEL_PORT:-19280}
AN0_NODE_P2P_PORT=${AN0_NODE_P2P_PORT:-19180}
AN0_NODE_RPC_PORT=${AN0_NODE_RPC_PORT:-19181}
if [[ -f "$AN0_ROOT/config/public.env" ]]; then
  source "$AN0_ROOT/config/public.env"
fi
if [[ ! "$AN0_ONION" =~ ^[a-z2-7]{56}\.onion$ ]]; then
  echo 'Invalid v3 onion address in configuration.' >&2; exit 1
fi
ports=()
for name in AN0_REMOTE_P2P_PORT AN0_REMOTE_RPC_PORT AN0_SOCKS_PORT AN0_LOCAL_RPC_TUNNEL_PORT AN0_LOCAL_P2P_TUNNEL_PORT AN0_NODE_P2P_PORT AN0_NODE_RPC_PORT; do
  value=${!name}
  if [[ ! "$value" =~ ^[1-9][0-9]{0,4}$ ]] || (( value > 65535 )); then
    echo "Invalid port: $name" >&2; exit 1
  fi
  case "$name" in AN0_REMOTE_*) ;; *) ports+=("$value");; esac
done
for ((i=0;i<${#ports[@]};i++)); do
  for ((j=i+1;j<${#ports[@]};j++)); do
    if [[ ${ports[i]} == "${ports[j]}" ]]; then echo 'Local ports must differ.' >&2; exit 1; fi
  done
done
AN0_STATE_HOME=${AN0_STATE_HOME:-$HOME/.local/share/anzero}
AN0_BUILD_DIR=${AN0_BUILD_DIR:-$AN0_ROOT/build/native}
AN0_WALLET_BIN=${AN0_WALLET_BIN:-$AN0_BUILD_DIR/bin/an0crime-wallet-cli}
AN0_DAEMON_BIN=${AN0_DAEMON_BIN:-$AN0_BUILD_DIR/bin/an0crimed}
need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing command: $1" >&2; exit 1; }; }
wallet_path() {
  local name=${1:-test-wallet}
  [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$ ]] || { echo 'Use a simple wallet name (letters, numbers, - or _).' >&2; exit 1; }
  mkdir -p "$AN0_STATE_HOME/wallets"
  chmod 700 "$AN0_STATE_HOME/wallets"
  AN0_WALLET_PATH="$AN0_STATE_HOME/wallets/$name"
  [[ -x "$AN0_WALLET_BIN" ]] || { echo 'Wallet binary missing. Build wallet first.' >&2; exit 1; }
}
