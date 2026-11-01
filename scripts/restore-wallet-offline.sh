#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
wallet_path "${1:-restore-test}"
if [[ -e "$AN0_WALLET_PATH" || -e "$AN0_WALLET_PATH.keys" ]]; then
  echo 'Wallet path already exists. Choose a new name; nothing overwritten.' >&2; exit 1
fi
printf 'Enter words only at the wallet prompt. Never pass them as command arguments.\n'
exec "$AN0_WALLET_BIN" --offline --restore-deterministic-wallet --restore-height 0   --log-file "$AN0_STATE_HOME/wallets/${1:-restore-test}.log"   --generate-new-wallet "$AN0_WALLET_PATH"
