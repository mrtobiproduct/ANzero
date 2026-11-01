#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
need socat
printf 'Restricted RPC tunnel: 127.0.0.1:%s -> onion:%s\n' "$AN0_LOCAL_RPC_TUNNEL_PORT" "$AN0_REMOTE_RPC_PORT"
exec socat -d -d "TCP4-LISTEN:$AN0_LOCAL_RPC_TUNNEL_PORT,bind=127.0.0.1,reuseaddr,fork"   "SOCKS4A:127.0.0.1:$AN0_ONION:$AN0_REMOTE_RPC_PORT,socksport=$AN0_SOCKS_PORT"
