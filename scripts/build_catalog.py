"""Build data/lake/markets.parquet: all Kalshi + Polymarket markets in the study's categories.

    uv run python scripts/build_catalog.py
    uv run python scripts/build_catalog.py --settlement-only   # fill Polymarket settle_ts only
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from kpgap import schema
from kpgap.catalog import (
    PM_SEARCHES,
    PM_TAGS,
    pm_search_events,
    kalshi_rows,
    kalshi_series_category,
    pm_event_in_scope,
    pm_events,
    pm_rows,
    pm_settle_ts,
)
from kpgap.kalshi import Kalshi
from kpgap.polymarket import Polymarket

LAKE = Path(__file__).resolve().parents[1] / "data" / "lake"


def fill_pm_settlement(df: pd.DataFrame, known: dict[str, pd.Timestamp]) -> pd.DataFrame:
    """Fill settle_ts for closed Polymarket markets. A settlement time found earlier is kept, so only new ones cost a call."""
    is_pm = df.venue == "polymarket"
    todo = [m for m in df[is_pm & (df.status != "open")].market_id if m not in known]
    print(f"polymarket settlement: {len(todo)} closed markets to look up", flush=True)
    pm = Polymarket(min_interval=0.06)
    found = dict(known)
    for i, market_id in enumerate(todo, 1):
        if (ts := pm_settle_ts(pm, market_id)) is not None:
            found[market_id] = ts
        if i % 500 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    settle = [found.get(m) if pm_row else s for m, pm_row, s in zip(df.market_id, is_pm, df.settle_ts)]
    df = df.copy()
    df["settle_ts"] = pd.Series(pd.to_datetime(settle, utc=True), index=df.index).astype("datetime64[us, UTC]")
    print(f"polymarket settlement: {int(df[is_pm].settle_ts.notna().sum())} of {int(is_pm.sum())} markets have settle_ts", flush=True)
    return df


def known_settlements() -> dict[str, pd.Timestamp]:
    path = LAKE / "markets.parquet"
    if not path.exists():
        return {}
    old = schema.read(path)
    old = old[(old.venue == "polymarket") & old.settle_ts.notna()]
    return dict(zip(old.market_id, old.settle_ts))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--settlement-only", action="store_true", help="fill Polymarket settle_ts in the existing catalog")
    args = parser.parse_args()
    if args.settlement_only:
        df = fill_pm_settlement(schema.read(LAKE / "markets.parquet"), known_settlements())
        schema.write(df, LAKE / "markets.parquet", schema.MARKETS)
        return

    pulled_at = datetime.now(timezone.utc)
    k, pm = Kalshi(), Polymarket()
    rows: dict[tuple[str, str], dict] = {}

    all_series = k.http.get("/series", {}).get("series") or []
    in_scope = [(s, cat) for s in all_series if (cat := kalshi_series_category(s))]
    print(f"kalshi: {len(in_scope)} series in scope of {len(all_series)}", flush=True)
    for i, (series, category) in enumerate(in_scope, 1):
        for row in kalshi_rows(k, series, category, pulled_at):
            rows[("kalshi", row["market_id"])] = row
        if i % 50 == 0:
            print(f"  kalshi series {i}/{len(in_scope)}, {len(rows)} markets", flush=True)

    for category, tags in PM_TAGS.items():
        seen_events: set[str] = set()
        sources = [pm_events(pm, tag) for tag in tags] + [pm_search_events(pm, q) for q in PM_SEARCHES[category]]
        for events in sources:
            for event in events:
                if event["id"] in seen_events or not pm_event_in_scope(category, event):
                    continue
                seen_events.add(event["id"])
                if not event.get("markets"):  # search hits can omit nested markets
                    event = pm.event(event["id"])
                for row in pm_rows(event, category, pulled_at):
                    rows.setdefault(("polymarket", row["market_id"]), row)
        print(f"polymarket {category}: {len(seen_events)} events", flush=True)

    df = fill_pm_settlement(schema.frame(list(rows.values()), schema.MARKETS), known_settlements())
    schema.write(df, LAKE / "markets.parquet", schema.MARKETS)
    summary = df.groupby(["venue", "category", "status"]).size().unstack(fill_value=0)
    print(summary.to_string())
    print(f"wrote {len(df)} markets to {LAKE / 'markets.parquet'}")


if __name__ == "__main__":
    main()
