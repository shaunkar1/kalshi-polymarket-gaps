#!/usr/bin/env bash
# Deploy the live order-book recorder to an always-on Linux host as a systemd service.
#
#   scripts/deploy_recorder.sh user@host             # install or update code and targets, then (re)start
#   scripts/deploy_recorder.sh user@host --targets   # push data/recorder_targets.csv only
#
# The host needs python3.11+, rsync and passwordless sudo. The service runs as the SSH user from
# /opt/kpgap-recorder and writes snapshots to /opt/kpgap-recorder/data/orderbooks; fetch them with
# scripts/sync_orderbooks.sh. KPGAP_RECORDER_HOST can stand in for the host argument.
set -euo pipefail

HOST="${1:-${KPGAP_RECORDER_HOST:-}}"
[[ -n "$HOST" ]] || { echo "usage: $0 user@host [--targets]" >&2; exit 2; }
MODE="${2:-full}"
APP=/opt/kpgap-recorder
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=15 "$HOST")

if [[ "$MODE" == "--targets" ]]; then
  rsync -az "$ROOT/data/recorder_targets.csv" "$HOST:$APP/data/recorder_targets.csv"
  echo "targets pushed; the recorder re-reads them within 10 minutes"
  exit 0
fi

"${SSH[@]}" "sudo mkdir -p $APP && sudo chown \$(id -un): $APP && mkdir -p $APP/data $APP/logs $APP/scripts"
rsync -az --delete --exclude __pycache__ "$ROOT/src/" "$HOST:$APP/src/"
rsync -az "$ROOT/scripts/record_books.py" "$HOST:$APP/scripts/"
rsync -az "$ROOT/data/recorder_targets.csv" "$HOST:$APP/data/"
rsync -az "$ROOT/deploy/recorder/kpgap-recorder.service" "$HOST:/tmp/kpgap-recorder.service"

"${SSH[@]}" bash -s <<EOF
set -euo pipefail
cd $APP
PY=\$(command -v python3.12 || command -v python3.11 || command -v python3)
[ -x .venv/bin/python ] || "\$PY" -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet requests pandas pyarrow
sed "s/__USER__/\$(id -un)/" /tmp/kpgap-recorder.service | sudo tee /etc/systemd/system/kpgap-recorder.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --quiet kpgap-recorder.service
sudo systemctl restart kpgap-recorder.service
sleep 5
systemctl is-active kpgap-recorder.service
EOF
echo "deployed to $HOST:$APP"
