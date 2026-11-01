#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
need cmake
mode=${1:-wallet}
case "$mode" in
  wallet) targets=(simplewallet);;
  node) targets=(daemon);;
  all) targets=(daemon simplewallet wallet_rpc_server);;
  *) echo 'Usage: bash scripts/build.sh wallet|node|all' >&2; exit 1;;
esac
jobs=${AN0_BUILD_JOBS:-1}
[[ "$jobs" =~ ^[1-9][0-9]?$ ]] || { echo 'AN0_BUILD_JOBS must be 1..99.' >&2; exit 1; }
cmake -S "$AN0_ROOT/source" -B "$AN0_BUILD_DIR"   -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=OFF -DBUILD_GUI_DEPS=OFF   -DBUILD_DOCUMENTATION=OFF -DBUILD_SHARED_LIBS=OFF   -DUSE_DEVICE_TREZOR=OFF -DMANUAL_SUBMODULES=ON
cmake --build "$AN0_BUILD_DIR" --target "${targets[@]}" --parallel "$jobs"
