"""Full, resumable pulls of 1-minute prices and trades for every catalogued market.

    uv run python scripts/pull.py prices --venue kalshi
    uv run python scripts/pull.py trades --venue polymarket --max-pages 300

Markets in data/pairs.csv go first, then the rest by traded volume. Zero-volume markets are
skipped. Re-running resumes from data/state/ checkpoints; Ctrl-C is safe.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from kpgap import pull

ROOT = Path(__file__).resolve().parents[1]


def ordered_markets(venue: str, pairs_only: bool) -> pd.DataFrame:
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    markets = markets[markets.venue == venue].copy()
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    paired = set(pairs.kalshi_market_id if venue == "kalshi" else pairs.pm_market_id)
    markets["paired"] = markets.market_id.isin(paired)
    volume = markets.volume_contracts if venue == "kalshi" else markets.volume_usd
    markets["volume"] = volume.fillna(0).astype(float)
    markets = markets[(markets.volume > 0) | markets.paired]
    if pairs_only:
        markets = markets[markets.paired]
    markets = markets.dropna(subset=["open_ts", "close_ts"])
    if venue == "polymarket":
        markets = markets.dropna(subset=["yes_token_id"])
    # resolved paired markets first (they feed the backtest), shortest-lived first so the most
    # pairs complete per request; then everything else by volume
    markets["resolved"] = markets.status != "open"
    markets["span"] = (markets.close_ts - markets.open_ts).dt.total_seconds()
    markets["span_key"] = markets.span.where(markets.paired & markets.resolved, 0)
    return markets.sort_values(["paired", "resolved", "span_key", "volume"], ascending=[False, False, True, False])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset", choices=["prices", "trades"])
    parser.add_argument("--venue", choices=["kalshi", "polymarket"], required=True)
    parser.add_argument("--pairs-only", action="store_true")
    parser.add_argument("--max-pages", type=int, default=300, help="trade pages (1000 rows) per market")
    parser.add_argument("--workers", type=int, default=None, help="parallel workers (prices 6, trades 2)")
    args = parser.parse_args()

    def log(msg: str) -> None:
        print(f"{datetime.now(timezone.utc):%H:%M:%S} {msg}", flush=True)

    markets = ordered_markets(args.venue, args.pairs_only)
    if args.dataset == "prices":
        pull.run_prices(args.venue, markets, workers=args.workers or 6, log=log)
    else:
        pull.run_trades(args.venue, markets, args.max_pages, workers=args.workers or 2, log=log)
    log("done")


if __name__ == "__main__":
    main()
