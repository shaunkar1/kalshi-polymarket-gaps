#!/usr/bin/env bash
# Rebuild every result from the raw APIs, in order. Each step is resumable and can be run alone.
#
#   scripts/run_pipeline.sh [vm-host]        # e.g. user@recorder-host; omit to skip the VM steps
#
# Long steps: the Kalshi price and trade pulls (hours; run them on the VM with remote_pull.sh) and
# the Polymarket price pull (about 730M rows). Everything after step 4 runs in about 20 minutes.
set -euo pipefail
cd "$(dirname "$0")/.."
HOST="${1:-}"

# 1. Market catalog (both venues, four categories) and settlement times.
uv run python scripts/build_catalog.py

# 2. Pairing and rubric scores. Committed rows of data/pairs.csv are frozen; only status updates.
uv run python scripts/match.py

# 3. Prices and trades. Kalshi on the VM if a host is given, Polymarket locally.
if [[ -n "$HOST" ]]; then
  scripts/remote_pull.sh "$HOST" start "--pairs-only --workers 2"
  echo "Kalshi pulls running on $HOST; run 'scripts/remote_pull.sh $HOST fetch' when status shows done, then rerun from step 4."
else
  uv run python scripts/pull.py prices --venue kalshi
  uv run python scripts/pull.py trades --venue kalshi
fi
uv run python scripts/pull.py prices --venue polymarket
uv run python scripts/pull.py trades --venue polymarket --max-pages 300

# 4. Recorded order books from the always-on recorder.
if [[ -n "$HOST" ]]; then
  scripts/sync_orderbooks.sh "$HOST"
fi

# 5. Milestone 1: alignment, pre-cost gap statistics, case studies, election night, previews.
uv run python scripts/backtest.py
uv run python scripts/case_studies.py
uv run python scripts/election_night.py
uv run python scripts/hypothesis_preview.py

# 6. Milestone 2: cost inputs, trade-level spreads and latency, the net-P&L engine, tests and figures.
uv run python scripts/fetch_cost_inputs.py
uv run python scripts/fee_dates.py        # on-chain fee start dates for older Polymarket markets (public Polygon RPCs)
uv run python scripts/microstructure.py
uv run python scripts/netpnl.py
uv run python scripts/analysis.py
uv run python scripts/explore.py          # paper Section 7
uv run python scripts/pair_audit.py report
uv run pytest -q
