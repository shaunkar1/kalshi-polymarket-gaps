#!/usr/bin/env bash
# Run the long Kalshi pulls on the always-on host (see deploy_recorder.sh) and fetch results back.
#
#   scripts/remote_pull.sh user@host start [--pairs-only]   # push code, catalog, pairs and Kalshi checkpoints; start the pulls
#   scripts/remote_pull.sh user@host status   # progress from the host's checkpoints and logs
#   scripts/remote_pull.sh user@host fetch    # copy new Kalshi price/trade files and checkpoints back
#
# The host's checkpoints take over from the local ones: while the remote job runs, don't run
# Kalshi pulls locally, and `fetch` overwrites data/state/{prices_1m,trades}_kalshi.json here.
# The job runs as a transient systemd unit (kpgap-pull), so it survives SSH disconnects.
# KPGAP_RECORDER_HOST can stand in for the host argument.
set -euo pipefail

HOST="${1:-${KPGAP_RECORDER_HOST:-}}"
CMD="${2:-status}"
PRICE_ARGS="${3:-}"  # --pairs-only limits the prices pull to paired markets (trades are always paired only)
[[ -n "$HOST" ]] || { echo "usage: $0 user@host start|status|fetch" >&2; exit 2; }
APP=/opt/kpgap-recorder
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=15 "$HOST")
STATE_FILES=(prices_1m_kalshi.json trades_kalshi.json)

case "$CMD" in
start)
  if "${SSH[@]}" "systemctl is-active --quiet kpgap-pull"; then
    echo "kpgap-pull is already running on $HOST" >&2
    exit 1
  fi
  "${SSH[@]}" "sudo mkdir -p $APP && sudo chown \$(id -un): $APP && mkdir -p $APP/data/lake $APP/data/state $APP/logs $APP/scripts"
  rsync -az --delete --exclude __pycache__ "$ROOT/src/" "$HOST:$APP/src/"
  rsync -az "$ROOT/scripts/pull.py" "$HOST:$APP/scripts/"
  rsync -az "$ROOT/data/lake/markets.parquet" "$HOST:$APP/data/lake/"
  rsync -az "$ROOT/data/pairs.csv" "$HOST:$APP/data/"
  for f in "${STATE_FILES[@]}"; do
    [[ -f "$ROOT/data/state/$f" ]] && rsync -az "$ROOT/data/state/$f" "$HOST:$APP/data/state/"
  done
  "${SSH[@]}" bash -s <<EOF
set -euo pipefail
cd $APP
PY=\$(command -v python3.12 || command -v python3.11 || command -v python3)
[ -x .venv/bin/python ] || "\$PY" -m venv .venv
.venv/bin/pip install --quiet requests pandas pyarrow
sudo systemctl reset-failed kpgap-pull 2>/dev/null || true
sudo systemd-run --quiet --unit=kpgap-pull --uid="\$(id -un)" --working-directory=$APP \
  --setenv=PYTHONPATH=$APP/src \
  /bin/bash -c '.venv/bin/python -u scripts/pull.py prices --venue kalshi --workers 5 $PRICE_ARGS >> logs/pull_prices_kalshi.log 2>&1;
                .venv/bin/python -u scripts/pull.py trades --venue kalshi --pairs-only --workers 1 --max-pages 1000 >> logs/pull_trades_kalshi.log 2>&1'
sleep 3
systemctl is-active kpgap-pull
EOF
  echo "started kpgap-pull on $HOST"
  ;;
status)
  "${SSH[@]}" bash -s <<EOF
cd $APP
echo "job: \$(systemctl is-active kpgap-pull)"
for f in ${STATE_FILES[*]}; do
  [ -f data/state/\$f ] && .venv/bin/python -c "import json,collections; s=json.load(open('data/state/\$f')); print('\$f', dict(collections.Counter(v.get('status') for v in s.values())))"
done
tail -n 2 logs/pull_prices_kalshi.log logs/pull_trades_kalshi.log 2>/dev/null
df -h $APP | tail -1
EOF
  ;;
fetch)
  mkdir -p "$ROOT/data/lake/prices_1m/kalshi" "$ROOT/data/lake/trades/kalshi" "$ROOT/data/state"
  rsync -az "$HOST:$APP/data/lake/prices_1m/kalshi/" "$ROOT/data/lake/prices_1m/kalshi/"
  rsync -az "$HOST:$APP/data/lake/trades/kalshi/" "$ROOT/data/lake/trades/kalshi/" 2>/dev/null || true
  for f in "${STATE_FILES[@]}"; do
    rsync -az "$HOST:$APP/data/state/$f" "$ROOT/data/state/" 2>/dev/null || true
  done
  echo "fetched Kalshi prices, trades and checkpoints from $HOST"
  ;;
*)
  echo "unknown command: $CMD (start|status|fetch)" >&2
  exit 2
  ;;
esac
