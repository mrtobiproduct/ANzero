#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
name=${1:-test-wallet}; mode=${2:-remote}
wallet_path "$name"
[[ -f "$AN0_WALLET_PATH.keys" ]] || { echo 'Wallet keys file missing.' >&2; exit 1; }
case "$mode" in
  remote) port=$AN0_LOCAL_RPC_TUNNEL_PORT;;
  node) port=$AN0_NODE_RPC_PORT;;
  *) echo 'Usage: bash scripts/open-wallet.sh NAME remote|node' >&2; exit 1;;
esac
exec "$AN0_WALLET_BIN" --wallet-file "$AN0_WALLET_PATH"   --log-file "$AN0_STATE_HOME/wallets/$name.log" --daemon-address "127.0.0.1:$port" --untrusted-daemon
