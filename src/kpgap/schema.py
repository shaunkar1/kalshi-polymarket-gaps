"""Table schemas for the parquet data lake (see docs/schema.md for column semantics).

All timestamps are UTC. Prices are YES-contract prices in dollars (0-1) on both venues.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

TS = pa.timestamp("us", tz="UTC")

MARKETS = pa.schema(
    [
        ("venue", pa.string()),  # kalshi | polymarket
        ("market_id", pa.string()),  # Kalshi ticker | Polymarket condition id
        ("event_id", pa.string()),  # Kalshi event ticker | Polymarket event id
        ("series_id", pa.string()),  # Kalshi series ticker | Polymarket event slug
        ("category", pa.string()),  # fed | election | shutdown | cpi
        ("title", pa.string()),
        ("outcome", pa.string()),  # Kalshi yes_sub_title | Polymarket groupItemTitle
        ("rules", pa.string()),
        ("yes_token_id", pa.string()),  # Polymarket only
        ("no_token_id", pa.string()),  # Polymarket only
        ("open_ts", TS),
        ("close_ts", TS),
        ("settle_ts", TS),
        ("status", pa.string()),  # open | closed | settled
        ("result", pa.float64()),  # 1 = YES, 0 = NO, null = unresolved
        ("volume_contracts", pa.float64()),  # Kalshi
        ("volume_usd", pa.float64()),  # Polymarket (Gamma volumeNum)
        ("tick_size", pa.float64()),
        ("neg_risk", pa.bool_()),
        ("source_tier", pa.string()),  # Kalshi live | historical; Polymarket v1 | v2
        ("url", pa.string()),
        ("pulled_at", TS),
    ]
)

PRICES_1M = pa.schema(
    [
        ("venue", pa.string()),
        ("market_id", pa.string()),
        ("ts", TS),  # Kalshi: candle end; Polymarket: sample time
        ("yes_bid", pa.float64()),  # Kalshi only
        ("yes_ask", pa.float64()),  # Kalshi only
        ("mid", pa.float64()),  # Kalshi (bid+ask)/2 when both quoted; Polymarket price
        ("last", pa.float64()),  # Kalshi last trade close in the minute
        ("volume", pa.float64()),  # Kalshi contracts traded in the minute
        ("open_interest", pa.float64()),  # Kalshi
        ("source", pa.string()),
    ]
)

TRADES = pa.schema(
    [
        ("venue", pa.string()),
        ("market_id", pa.string()),
        ("trade_id", pa.string()),
        ("ts", TS),
        ("yes_price", pa.float64()),  # price expressed as the YES contract
        ("size", pa.float64()),  # contracts (Kalshi) | shares (Polymarket)
        ("taker_side", pa.string()),  # buy_yes | sell_yes | unknown
        ("source", pa.string()),
    ]
)

PAIRS = pa.schema(
    [
        ("pair_id", pa.string()),
        ("category", pa.string()),
        ("kalshi_market_id", pa.string()),
        ("pm_market_id", pa.string()),
        ("pm_yes_is_kalshi_yes", pa.bool_()),  # False: Polymarket YES == Kalshi NO
        ("label", pa.string()),  # equivalent | subset | mismatched
        ("w_flag", pa.int8()),  # wording differs
        ("s_flag", pa.int8()),  # resolution source differs
        ("t_flag", pa.int8()),  # timing differs
        ("o_flag", pa.int8()),  # judgment-based resolution
        ("rubric_score", pa.int8()),  # min(3, w + s + t + o)
        ("rationale", pa.string()),
    ]
)

ORDERBOOKS = pa.schema(
    [
        ("venue", pa.string()),
        ("market_id", pa.string()),
        ("ts", TS),  # snapshot time (local clock), shared by both venues in a cycle
        ("fetched_at", TS),  # when this venue's response arrived; null before 2026-11-16
        ("side", pa.string()),  # bid | ask, for the YES contract
        ("level", pa.int16()),  # 0 = best
        ("price", pa.float64()),
        ("size", pa.float64()),
    ]
)


def frame(rows: list[dict], schema: pa.Schema) -> pd.DataFrame:
    """Rows -> DataFrame with exactly the schema's columns, in order, with arrow-backed dtypes."""
    table = pa.Table.from_pylist(rows, schema=schema) if rows else schema.empty_table()
    return table.to_pandas(types_mapper=pd.ArrowDtype)


def write(df: pd.DataFrame, path: str | Path, schema: pa.Schema) -> None:
    """Atomic parquet write (tmp file + rename) so an interrupted pull never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pandas(df, schema=schema, preserve_index=False), tmp)
    tmp.replace(path)


def read(path: str | Path) -> pd.DataFrame:
    return pq.read_table(path).to_pandas(types_mapper=pd.ArrowDtype)
