"""Time-align a pair's two price series onto a common 1-minute grid (YES terms of the Kalshi market).

Each grid minute T takes each venue's latest observation at or before T (Kalshi: candle ending at
or before T; Polymarket: last sample at or before T). Observations older than `max_age` are
treated as missing, and grid minutes missing either side are dropped. The grid runs over the
overlap of both series, and stops at the earlier of the two markets' close times.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .pull import LAKE, safe

ALIGNED = LAKE / "aligned"


def load_prices(venue: str, market_id: str) -> pd.DataFrame | None:
    path = LAKE / "prices_1m" / venue / f"{safe(market_id)}.parquet"
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    if df.empty:
        return None
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df.sort_values("ts")


def drop_placeholder_mids(p: pd.DataFrame) -> pd.DataFrame:
    """Remove Polymarket midpoints that come from an empty book rather than from quotes.

    - Before anyone quotes a new market it reports exactly 0.50, so the leading 0.50 run is dropped.
    - When a book empties (seen around news, e.g. 2024-04-04), the mid snaps to about 0.50 although
      the market had been trading far away. Points within 3¢ of 0.50 are dropped while the market's
      own trailing 24h median is at least 20¢ from 0.50. This uses only Polymarket's own history.
    """
    real = ((p["mid"] - 0.5).abs() > 1e-9).to_numpy()
    p = p[np.maximum.accumulate(real)]
    if p.empty:
        return p
    trailing = p.set_index("ts")["mid"].rolling("24h").median().to_numpy()
    snapped = ((p["mid"] - 0.5).abs() <= 0.03).to_numpy() & (np.abs(trailing - 0.5) >= 0.2)
    return p[~snapped]


def align_pair(pair: pd.Series, markets: pd.DataFrame, max_age: pd.Timedelta = pd.Timedelta("60min")) -> pd.DataFrame | None:
    k = load_prices("kalshi", pair.kalshi_market_id)
    p = load_prices("polymarket", pair.pm_market_id)
    if k is None or p is None:
        return None
    k = k.dropna(subset=["mid"])
    p = drop_placeholder_mids(p.dropna(subset=["mid"]))
    if k.empty or p.empty:
        return None
    k_close = markets.loc[("kalshi", pair.kalshi_market_id), "close_ts"]
    p_close = markets.loc[("polymarket", pair.pm_market_id), "close_ts"]
    start = max(k.ts.iloc[0], p.ts.iloc[0]).ceil("min")
    end = min(k.ts.iloc[-1], p.ts.iloc[-1], k_close, p_close).floor("min")
    if end <= start:
        return None
    grid = pd.DataFrame({"ts": pd.date_range(start, end, freq="min")})

    k_cols = k[["ts", "yes_bid", "yes_ask", "mid", "last", "volume"]].rename(
        columns={"yes_bid": "k_bid", "yes_ask": "k_ask", "mid": "k_mid", "last": "k_last", "volume": "k_vol"}
    ).assign(k_obs=lambda d: d.ts)
    p_cols = p[["ts", "mid"]].rename(columns={"mid": "p_mid"}).assign(p_obs=lambda d: d.ts)
    for df in (k_cols, p_cols):
        for c in df.columns:
            if c not in ("ts", "k_obs", "p_obs"):
                df[c] = df[c].astype("float64")
        df["ts"] = df["ts"].astype("datetime64[us, UTC]")
    grid["ts"] = grid["ts"].astype("datetime64[us, UTC]")
    out = pd.merge_asof(grid, k_cols, on="ts", direction="backward", tolerance=max_age)
    out = pd.merge_asof(out, p_cols, on="ts", direction="backward", tolerance=max_age)
    out = out.dropna(subset=["k_mid", "p_mid"])
    if not pair.pm_yes_is_kalshi_yes:  # express Polymarket in the Kalshi market's YES terms
        out["p_mid"] = 1 - out["p_mid"]
    out["k_age_s"] = (out.ts - out.k_obs).dt.total_seconds()
    out["p_age_s"] = (out.ts - out.p_obs).dt.total_seconds()
    out["resolution_ts"] = min(k_close, p_close)
    out["pair_id"] = pair.pair_id
    return out.drop(columns=["k_obs", "p_obs"]).reset_index(drop=True)


def aligned_path(pair_id: str) -> Path:
    return ALIGNED / f"{safe(pair_id)}.parquet"


def mid_gap(df: pd.DataFrame) -> np.ndarray:
    return (df.p_mid - df.k_mid).to_numpy()
