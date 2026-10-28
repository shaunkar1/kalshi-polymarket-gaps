"""Build data/lake/markets.parquet: all Kalshi + Polymarket markets in the study's categories.

    uv run python scripts/build_catalog.py
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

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
)
from kpgap.kalshi import Kalshi
from kpgap.polymarket import Polymarket

LAKE = Path(__file__).resolve().parents[1] / "data" / "lake"


def main() -> None:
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

    df = schema.frame(list(rows.values()), schema.MARKETS)
    schema.write(df, LAKE / "markets.parquet", schema.MARKETS)
    summary = df.groupby(["venue", "category", "status"]).size().unstack(fill_value=0)
    print(summary.to_string())
    print(f"wrote {len(df)} markets to {LAKE / 'markets.parquet'}")


if __name__ == "__main__":
    main()
