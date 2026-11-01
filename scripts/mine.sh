#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
address=${1:?Usage: bash scripts/mine.sh YOUR_STANDARD_PUBLIC_AN0_ADDRESS [threads] [remote|node]}
threads=${2:-2}; mode=${3:-remote}
if [[ ${#address} != 97 || ! "$address" =~ ^[1-9A-HJ-NP-Za-km-z]+$ ]]; then
  echo 'Expected a 97-character standard AN0 address. Do not pass seed words or private keys.' >&2; exit 1
fi
[[ "$threads" =~ ^[1-9][0-9]?$ ]] || { echo 'Invalid thread count.' >&2; exit 1; }
case "$mode" in remote) port=$AN0_LOCAL_RPC_TUNNEL_PORT;; node) port=$AN0_NODE_RPC_PORT;; *) echo 'Mode must be remote or node.' >&2; exit 1;; esac
miner=${XMRIG_BIN:-}
if [[ -z "$miner" ]]; then
  if command -v xmrig >/dev/null 2>&1; then miner=$(command -v xmrig); else miner="$HOME/xmrig/build/xmrig"; fi
fi
[[ -x "$miner" ]] || { echo 'XMRig missing. Install and verify it separately; no miner binary is included.' >&2; exit 1; }
exec "$miner" --daemon -o "127.0.0.1:$port" -a rx/0 -u "$address"   --randomx-mode=light -t "$threads" --daemon-poll-interval=5000 --daemon-job-timeout=60000
