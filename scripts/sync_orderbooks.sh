#!/usr/bin/env bash
# Copy order-book snapshots from the recorder host into the local data lake (incremental, append-only).
#
#   scripts/sync_orderbooks.sh user@host     (or set KPGAP_RECORDER_HOST)
set -euo pipefail

HOST="${1:-${KPGAP_RECORDER_HOST:-}}"
[[ -n "$HOST" ]] || { echo "usage: $0 user@host" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/data/orderbooks"
rsync -az "$HOST:/opt/kpgap-recorder/data/orderbooks/" "$ROOT/data/orderbooks/"
echo "synced: $(find "$ROOT/data/orderbooks" -name '*.parquet' | wc -l | tr -d ' ') snapshot files locally"
