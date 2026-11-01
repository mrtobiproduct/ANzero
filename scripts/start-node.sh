#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
[[ -x "$AN0_DAEMON_BIN" ]] || { echo 'Daemon binary missing. Build node first.' >&2; exit 1; }
mkdir -p "$AN0_STATE_HOME/node"
printf 'Independent local node. Needs start-tor.sh and start-p2p-tunnel.sh.\n'
exec "$AN0_DAEMON_BIN" --data-dir "$AN0_STATE_HOME/node"   --p2p-bind-ip 127.0.0.1 --p2p-bind-port "$AN0_NODE_P2P_PORT"   --rpc-bind-ip 127.0.0.1 --rpc-bind-port "$AN0_NODE_RPC_PORT"   --add-exclusive-node "127.0.0.1:$AN0_LOCAL_P2P_TUNNEL_PORT"   --allow-local-ip --no-igd --hide-my-port   --disable-dns-checkpoints --check-updates disabled --no-zmq
