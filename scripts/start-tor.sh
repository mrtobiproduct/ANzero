#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
need tor
state="$AN0_STATE_HOME/tor-client"
mkdir -p "$state/data"
chmod 700 "$state" "$state/data"
# A real empty configuration file is used; this Tor version rejected /dev/null.
touch "$state/torrc"
printf 'Client Tor SOCKS: 127.0.0.1:%s. Keep this terminal open.\n' "$AN0_SOCKS_PORT"
exec tor -f "$state/torrc" --ClientOnly 1 --DataDirectory "$state/data" --SocksPort "127.0.0.1:$AN0_SOCKS_PORT"
