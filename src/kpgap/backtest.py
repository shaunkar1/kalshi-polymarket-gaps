"""v0 backtester: pre-cost gap statistics and gross cross-venue P&L.

For each aligned pair (see kpgap.align), every minute has a Kalshi bid/ask and a Polymarket
midpoint. Polymarket's historical bid/ask is unknown, so it is approximated as mid ± `pm_half_spread`.

    gap_buy_k  = (p_mid - h) - k_ask    # buy YES on Kalshi, sell YES (buy NO) on Polymarket
    gap_buy_p  = k_bid - (p_mid + h)    # buy YES on Polymarket, sell YES (buy NO) on Kalshi
    g_exec     = max(gap_buy_k, gap_buy_p, 0)

Subset pairs (one venue's YES contains the other's) are one-sided: the subset contract should
never trade above the superset, so only `subset bid - superset ask` counts as a gap, and
`gap_mid` is the size of that violation (0 when the bound holds).

An episode is a run of consecutive minutes with g_exec >= `threshold`. The v0 strategy enters one
unit at each episode's first minute in that minute's better direction and holds to resolution.
Its gross P&L uses each venue's *actual* result, so pairs that resolve differently show up as
wins or losses of a whole dollar rather than the quoted gap.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Params:
    threshold: float = 0.01  # $ per contract
    pm_half_spread: float = 0.005  # assumed Polymarket half-spread, until recorder data replaces it
    persistent_minutes: int = 60


def add_gaps(df: pd.DataFrame, params: Params, superset: str = "") -> pd.DataFrame:
    """`superset`: '' for two-sided pairs, else the venue whose YES contains the other's.

    A `pm_h` column, if present, gives the Polymarket half-spread per minute instead of the flat
    `params.pm_half_spread`.
    """
    h = df["pm_h"] if "pm_h" in df.columns else params.pm_half_spread
    df = df.copy()
    df["gap_buy_k"] = (df.p_mid - h) - df.k_ask
    df["gap_buy_p"] = df.k_bid - (df.p_mid + h)
    if superset == "kalshi":  # Polymarket is the subset: only PM above Kalshi is a violation
        df["gap_mid"] = np.maximum(df.p_mid - df.k_mid, 0)
        df["g_exec"] = np.maximum(df.gap_buy_k, 0).fillna(0)
        df["direction"] = "buy_kalshi"
    elif superset == "polymarket":
        df["gap_mid"] = np.maximum(df.k_mid - df.p_mid, 0)
        df["g_exec"] = np.maximum(df.gap_buy_p, 0).fillna(0)
        df["direction"] = "buy_polymarket"
    else:
        df["gap_mid"] = df.p_mid - df.k_mid
        df["g_exec"] = np.maximum(np.maximum(df.gap_buy_k, df.gap_buy_p), 0).fillna(0)
        df["direction"] = np.where(df.gap_buy_k >= df.gap_buy_p, "buy_kalshi", "buy_polymarket")
    return df


def resolution_diverged(k_result: float | None, p_result: float | None, superset: str = "") -> bool | None:
    """Did the venues pay out inconsistently with the contracts' relationship?"""
    if k_result is None or p_result is None:
        return None
    if superset == "kalshi":
        return p_result > 0.5 and k_result < 0.5  # subset YES but superset NO
    if superset == "polymarket":
        return k_result > 0.5 and p_result < 0.5
    return abs(k_result - p_result) > 0.5


def episodes(df: pd.DataFrame, params: Params) -> pd.DataFrame:
    on = (df.g_exec >= params.threshold).to_numpy()
    if not on.any():
        return pd.DataFrame()
    ts = df.ts.to_numpy()
    consecutive = np.r_[False, (np.diff(ts) == np.timedelta64(60, "s"))]
    new = on & ~(np.r_[False, on[:-1]] & consecutive)
    episode_id = np.cumsum(new)
    sub = df.loc[on].assign(episode=episode_id[on], gap_mid_abs=df.gap_mid.abs()[on])
    agg = sub.groupby("episode").agg(
        start=("ts", "first"),
        end=("ts", "last"),
        minutes=("ts", "size"),
        gap_entry=("g_exec", "first"),
        gap_median=("g_exec", "median"),
        gap_max=("g_exec", "max"),
        gap_mid_mean=("gap_mid_abs", "mean"),
        gap_mid_median=("gap_mid_abs", "median"),
        direction=("direction", "first"),
        k_ask_entry=("k_ask", "first"),
        k_bid_entry=("k_bid", "first"),
        p_mid_entry=("p_mid", "first"),
        mid_entry=("k_mid", "first"),
        resolution_ts=("resolution_ts", "first"),
    )
    agg["persistent"] = agg.minutes >= params.persistent_minutes
    agg["days_to_resolution"] = (agg.resolution_ts - agg.start).dt.total_seconds() / 86_400
    return agg.reset_index(drop=True)


def gross_pnl(ep: pd.DataFrame, k_result: float | None, p_result: float | None, params: Params) -> pd.Series:
    """Hold-to-resolution P&L per unit, both legs, using each venue's own outcome (YES terms)."""
    if ep.empty or k_result is None or p_result is None:
        return pd.Series(np.nan, index=ep.index)
    h = params.pm_half_spread
    buy_k = ep.direction == "buy_kalshi"
    # buy_kalshi: long YES on Kalshi at k_ask, long NO on Polymarket at 1 - (p_mid - h)
    pnl_buy_k = (k_result - ep.k_ask_entry) + ((1 - p_result) - (1 - (ep.p_mid_entry - h)))
    # buy_polymarket: long YES on Polymarket at p_mid + h, long NO on Kalshi at 1 - k_bid
    pnl_buy_p = (p_result - (ep.p_mid_entry + h)) + ((1 - k_result) - (1 - ep.k_bid_entry))
    return pd.Series(np.where(buy_k, pnl_buy_k, pnl_buy_p), index=ep.index)


def pair_summary(df: pd.DataFrame, ep: pd.DataFrame, params: Params) -> dict:
    gap = df.gap_mid.abs()
    out = {
        "minutes": len(df),
        "days": len(df) / 1440,
        "mean_abs_gap_mid": gap.mean(),
        "median_abs_gap_mid": gap.median(),
        "p90_abs_gap_mid": gap.quantile(0.9),
        "share_exec_ge_1c": (df.g_exec >= 0.01).mean(),
        "share_exec_ge_2c": (df.g_exec >= 0.02).mean(),
        "share_exec_ge_3c": (df.g_exec >= 0.03).mean(),  # ~break-even in docs/cost_model.md's worked example
        "share_exec_ge_5c": (df.g_exec >= 0.05).mean(),
        "n_episodes": len(ep),
        "n_persistent": int(ep.persistent.sum()) if len(ep) else 0,
        "median_episode_min": ep.minutes.median() if len(ep) else np.nan,
        "mean_episode_gap": ep.gap_median.mean() if len(ep) else np.nan,
        "persistent_gap_tw": (
            np.average(ep.loc[ep.persistent, "gap_median"], weights=ep.loc[ep.persistent, "minutes"])
            if len(ep) and ep.persistent.any() else np.nan
        ),
        "gross_gap_captured": ep.gap_entry.sum() if len(ep) else 0.0,
        "gross_pnl_resolution": ep.pnl.sum() if len(ep) and "pnl" in ep else np.nan,
    }
    return out
