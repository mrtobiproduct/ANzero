#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
need curl
exec curl --fail --show-error --connect-timeout 15 --max-time 45 "http://127.0.0.1:$AN0_LOCAL_RPC_TUNNEL_PORT/get_height"
