"""Election night 2026: how matched Kalshi and Polymarket midterm markets priced each other.

    scripts/sync_orderbooks.sh opc@132.145.142.193    # first, to copy the snapshots here
    uv run python scripts/election_night.py [--refresh-status]

Reads data/orderbooks (top of book only) and each venue's current market status, cached in
data/state/ because settled status only needs fetching once. Writes docs/results/election_night.md
and docs/figures/election_*.png. The arb numbers are preliminary: fees only, top-level size.

Sample: the 2026 election pairs, which means Kalshi tickers with -26 plus the four chamber-control
pairs (CONTROLH/CONTROLS-2026). Two groups are left out of every statistic and reported on their own:
- KXSENATE*: empty Kalshi listings settled in Dec 2025, duplicates of the SENATE* pairs.
- SENATELA-26: the Kalshi market behind that ticker is the Kentucky race, the Polymarket one Louisiana.
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from kpgap.http import ApiError
from kpgap.kalshi import Kalshi
from kpgap.polymarket import Polymarket

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state"
TOP_CACHE = STATE / "election_night_top.parquet"
STATUS_CACHE = STATE / "election_night_status.json"
TABLES = ROOT / "docs" / "results"
FIGS = ROOT / "docs" / "figures"

ET = "America/New_York"
# Before 22:05Z on Oct 28 the recorder was being restarted, with holes of up to 19 minutes.
BASE_START = pd.Timestamp("2026-10-28 22:05", tz="UTC")
NIGHT_START = pd.Timestamp("2026-11-03 18:00", tz=ET).tz_convert("UTC")
NIGHT_END = pd.Timestamp("2026-11-04 12:00", tz=ET).tz_convert("UTC")
LIQUID_KALSHI_CONTRACTS, LIQUID_PM_USD = 25_000, 100_000  # same screen as scripts/backtest.py
CONTESTED = (0.10, 0.90)  # on the pair's median Kalshi mid in the baseline week
THRESHOLD = 0.01
V0_HALF_SPREAD = 0.005
MAX_GRID_GAP_S = 135  # three 45 s snapshots: a longer hole ends an episode
KALSHI_COEF = 0.07
SWING_MOVE, SWING_CYCLES, SWING_SPACING = 0.05, 8, 40  # 5¢ in ~6 min; events ≥ ~30 min apart
LAGS = np.arange(-8, 9)
SEED = 0
MIN_PAIRS_PLOTTED = 5

COLORS = {"kalshi": "#2a78d6", "polymarket": "#eb6834"}  # validated, fixed order (scripts/backtest.py)
SAMPLE_COLORS = {"liquid": "#1baf7a", "contested": "#eda100"}
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
        "axes.spines.right": False, "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold",
        "axes.titlecolor": INK, "legend.frameon": False, "lines.linewidth": 2,
    })


# --- Inputs ------------------------------------------------------------------------------------


def election_pairs() -> pd.DataFrame:
    # the pair list as analyzed: the Louisiana-matched SENATELA-26 pairs stay in as "wrong_state", the
    # Kentucky pairs that replaced them on 2026-11-05 stay out
    excluded = pd.read_csv(ROOT / "data" / "pair_exclusions.csv").drop(columns=["excluded_on", "reason"])
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    pairs = pd.concat([pairs[~pairs.pair_id.isin(["SENATELA-26-D~0xf27ea170", "SENATELA-26-R~0x4151b05d"])], excluded])
    pairs = pairs[(pairs.category == "election") & pairs.kalshi_market_id.str.contains(r"-26-|-2026-")].copy()
    pairs["superset"] = pairs.superset.fillna("")
    pairs["race"] = pairs.pair_id.str.split("~").str[0].str.rsplit("-", n=1).str[0]
    pairs["group"] = np.select(
        [pairs.kalshi_market_id.str.startswith("KXSENATE"), pairs.kalshi_market_id.str.startswith("SENATELA-")],
        ["dead_listing", "wrong_state"], "sample",
    )
    return pairs


def load_top(pairs: pd.DataFrame) -> pd.DataFrame:
    """Top-of-book rows for these markets. Pyarrow's `filters=` runs ~1000x slower here, so filter after reading."""
    files = sorted(glob.glob(str(ROOT / "data" / "orderbooks" / "*" / "*" / "*.parquet")))
    if TOP_CACHE.exists() and pq.read_schema(TOP_CACHE).metadata.get(b"n_files") == str(len(files)).encode():
        return pd.read_parquet(TOP_CACHE)
    ids = pa.array(sorted(set(pairs.kalshi_market_id) | set(pairs.pm_market_id)))
    parts = []
    for f in files:
        t = pq.read_table(f)
        parts.append(t.filter(pc.and_(pc.equal(t["level"], 0), pc.is_in(t["market_id"].cast(pa.string()), value_set=ids))))
    table = pa.concat_tables(parts, promote_options="permissive").drop_columns(["level"])
    STATE.mkdir(parents=True, exist_ok=True)
    pq.write_table(table.replace_schema_metadata({"n_files": str(len(files))}), TOP_CACHE)
    return pd.read_parquet(TOP_CACHE)


def load_status(pairs: pd.DataFrame, refresh: bool) -> dict:
    """Kalshi market + series fee fields, Gamma market and /v2/resolutions for every pair."""
    if STATUS_CACHE.exists() and not refresh:
        return json.loads(STATUS_CACHE.read_text())
    k, pm = Kalshi(min_interval=0.15), Polymarket(min_interval=0.15)
    out, series = {}, {}
    for r in pairs.itertuples():
        m, tier = k.market_any_tier(r.kalshi_market_id)
        ev = m["event_ticker"]
        if ev not in series:
            try:
                ticker = k.event(ev, nested_markets=False)
                ticker = ticker.get("event", ticker).get("series_ticker")
                s = k.http.get(f"/series/{ticker}")["series"]
                series[ev] = {"fee_type": s.get("fee_type"), "fee_multiplier": s.get("fee_multiplier")}
            except ApiError as err:
                series[ev] = {"series_error": str(err)[:200]}
        gamma = pm.markets(condition_ids=r.pm_market_id, closed="true") or pm.markets(condition_ids=r.pm_market_id, closed="false")
        out[r.pair_id] = {
            "kalshi": {**m, "tier": tier, **series[ev]},
            "pm": gamma[0] if gamma else None,
            "pm_res": pm.resolutions(r.pm_market_id),
        }
    out["_fetched_at"] = pd.Timestamp.now(tz="UTC").isoformat()
    STATE.mkdir(parents=True, exist_ok=True)
    STATUS_CACHE.write_text(json.dumps(out))
    return out


def status_table(pairs: pd.DataFrame, status: dict) -> pd.DataFrame:
    rows = []
    for r in pairs.itertuples():
        K, P = status[r.pair_id]["kalshi"], status[r.pair_id]["pm"]
        res = (status[r.pair_id]["pm_res"] or [{}])[0]
        prices = json.loads(P.get("outcomePrices") or "[]")
        p_res = None
        if P.get("closed") and P.get("umaResolutionStatus") == "resolved" and prices:
            p_res = float(prices[0]) if r.pm_yes_is_kalshi_yes else 1 - float(prices[0])
        k_res = {"yes": 1.0, "no": 0.0}.get(K.get("result"))
        rate = (P.get("feeSchedule") or {}).get("rate", 0) if P.get("feesEnabled") else 0
        rows.append({
            "pair_id": r.pair_id,
            "k_status": K["status"], "k_res": k_res, "p_res": p_res,
            "k_close": pd.to_datetime(K.get("close_time"), utc=True),
            "k_settle": pd.to_datetime(K.get("settlement_ts"), utc=True, format="ISO8601"),
            "p_closed_ts": pd.to_datetime(P.get("closedTime"), utc=True, format="ISO8601"),
            "p_res_status": res.get("status"), "p_disputed": res.get("was_disputed"),
            "k_volume": float(K.get("volume_fp") or 0), "p_volume": float(P.get("volumeNum") or 0),
            "k_title": K.get("title"), "p_question": P.get("question"),
            "k_multiplier": float(K.get("fee_multiplier") or 1), "pm_fee_rate": float(rate),
        })
    return pd.DataFrame(rows)


def build_panel(top: pd.DataFrame, pairs: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    """One row per pair per snapshot while the markets trade, in Kalshi YES terms. Quotes never carry forward."""
    top = top.assign(ts=pd.to_datetime(top.ts, utc=True), price=top.price.astype(float), size=top["size"].astype(float))
    wide = top.pivot_table(index=["venue", "market_id", "ts"], columns="side", values=["price", "size"], observed=True)
    wide.columns = [f"{a}_{b}" for a, b in wide.columns]
    wide = wide.reset_index()
    kal = wide[wide.venue == "kalshi"].drop(columns="venue")
    kal = kal.rename(columns={"market_id": "kalshi_market_id", "price_bid": "k_bid", "price_ask": "k_ask", "size_bid": "k_bid_size", "size_ask": "k_ask_size"})
    pm = wide[wide.venue == "polymarket"].drop(columns="venue")
    pm = pm.rename(columns={"market_id": "pm_market_id", "price_bid": "p_bid", "price_ask": "p_ask", "size_bid": "p_bid_size", "size_ask": "p_ask_size"})
    meta = pairs[pairs.group == "sample"][["pair_id", "race", "family", "kalshi_market_id", "pm_market_id", "pm_yes_is_kalshi_yes", "superset"]]
    df = meta.merge(kal, on="kalshi_market_id").merge(pm, on=["pm_market_id", "ts"], how="outer", suffixes=("", "_y"))
    df = df[df.pair_id.notna()].drop(columns=[c for c in df if c.endswith("_y")])
    flip = ~df.pm_yes_is_kalshi_yes.astype(bool)
    if flip.any():  # Polymarket's YES bid at x is a Kalshi-YES ask at 1 - x
        bid, ask, bs, az = df.p_bid.copy(), df.p_ask.copy(), df.p_bid_size.copy(), df.p_ask_size.copy()
        df.loc[flip, "p_bid"], df.loc[flip, "p_ask"] = 1 - ask[flip], 1 - bid[flip]
        df.loc[flip, "p_bid_size"], df.loc[flip, "p_ask_size"] = az[flip], bs[flip]
    df = df.merge(st[["pair_id", "k_close", "p_closed_ts", "k_res", "p_res", "k_multiplier", "pm_fee_rate", "k_volume", "p_volume"]], on="pair_id")
    far = pd.Timestamp("2100-01-01", tz="UTC")
    df["resolution_ts"] = df[["k_close", "p_closed_ts"]].min(axis=1)
    open_k = df.k_close.fillna(far)
    open_p = df.p_closed_ts.fillna(far)
    df = df[(df.ts >= BASE_START) & (df.ts < open_k) & (df.ts < open_p)].sort_values(["pair_id", "ts"]).reset_index(drop=True)
    return add_book_gaps(df)


def add_book_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """kpgap.backtest.add_gaps with the real Polymarket bid and ask in place of mid ± h."""
    df["k_mid"], df["p_mid"] = (df.k_bid + df.k_ask) / 2, (df.p_bid + df.p_ask) / 2
    df["gap_buy_k"], df["gap_buy_p"] = df.p_bid - df.k_ask, df.k_bid - df.p_ask
    full = df[["k_bid", "k_ask", "p_bid", "p_ask"]].notna().all(axis=1)
    both = np.maximum(df.gap_buy_k, df.gap_buy_p)
    sub_k, sub_p = df.superset == "kalshi", df.superset == "polymarket"
    df["g_exec"] = np.select([sub_k, sub_p], [df.gap_buy_k, df.gap_buy_p], both)
    df["g_exec"] = df.g_exec.clip(lower=0).where(full)
    mid_gap = df.p_mid - df.k_mid
    df["abs_mid_gap"] = np.select([sub_k, sub_p], [mid_gap.clip(lower=0), (-mid_gap).clip(lower=0)], mid_gap.abs())
    df["abs_mid_gap"] = df.abs_mid_gap.where(full)
    df["direction"] = np.where(sub_k | (~sub_p & (df.gap_buy_k >= df.gap_buy_p)), "buy_kalshi", "buy_polymarket")
    p = (df.k_mid + df.p_mid) / 2
    df["norm_gap"] = (df.abs_mid_gap / np.sqrt(p * (1 - p))).where((p > 0.05) & (p < 0.95))
    h = V0_HALF_SPREAD
    v0 = np.maximum((df.p_mid - h) - df.k_ask, df.k_bid - (df.p_mid + h)).clip(lower=0)
    df["g_v0"] = v0.where(full)
    df["k_half"], df["p_half"] = (df.k_ask - df.k_bid) / 2, (df.p_ask - df.p_bid) / 2
    df["window"] = np.select([df.ts < NIGHT_START, df.ts < NIGHT_END], ["baseline", "night"], "after")
    return df


def add_flags(df: pd.DataFrame) -> pd.DataFrame:
    df["liquid"] = (df.k_volume >= LIQUID_KALSHI_CONTRACTS) & (df.p_volume >= LIQUID_PM_USD)
    med = df[df.window == "baseline"].groupby("pair_id").k_mid.median()
    df["contested"] = df.pair_id.map(med.between(*CONTESTED))
    return df


def bootstrap_mean(x: pd.Series, groups: pd.Series, n: int = 4000) -> tuple[float, float, float]:
    """Mean with a 95% CI that resamples whole races, since a race's D and R books move together."""
    by = x.groupby(groups).mean().dropna().to_numpy()
    rng = np.random.default_rng(SEED)
    draws = rng.choice(by, size=(n, len(by)), replace=True).mean(axis=1)
    return float(by.mean()), float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


# --- Q1: gaps ----------------------------------------------------------------------------------


def gap_rows(df: pd.DataFrame) -> pd.DataFrame:
    groups = [
        ("all pairs", df), ("liquid", df[df.liquid]), ("liquid, contested", df[df.liquid & df.contested]),
        ("liquid, safe seats", df[df.liquid & ~df.contested]),
        ("chamber control", df[df.family == "chamber_control"]),
        ("senate, liquid", df[df.liquid & (df.family == "senate_race")]),
        ("governor, liquid", df[df.liquid & (df.family == "governor_race")]),
    ]
    rows = []
    for name, g in groups:
        for w in ("baseline", "night"):
            d = g[(g.window == w) & g.g_exec.notna()]
            rows.append({
                "sample": name, "window": w, "pairs": d.pair_id.nunique(), "pair-snapshots": len(d),
                "mean exec gap (¢)": round(100 * d.g_exec.mean(), 2),
                "≥1¢": f"{(d.g_exec >= 0.01).mean():.1%}", "≥3¢": f"{(d.g_exec >= 0.03).mean():.1%}",
                "≥5¢": f"{(d.g_exec >= 0.05).mean():.1%}",
                "mean abs. mid gap (¢)": round(100 * d.abs_mid_gap.mean(), 2),
                "median abs. mid gap (¢)": round(100 * d.abs_mid_gap.median(), 2),
                "normalized gap (×100)": round(100 * d.norm_gap.mean(), 2),
            })
    return pd.DataFrame(rows)


def paired_change(df: pd.DataFrame, col: str, mask: pd.Series) -> dict:
    """Night minus baseline, within pair, so the shrinking night-time sample can't drive the result."""
    d = df[mask & df[col].notna()]
    t = d[d.window.isin(["baseline", "night"])].pivot_table(index=["race", "pair_id"], columns="window", values=col, aggfunc="mean").dropna().reset_index()
    diff = t.night - t.baseline
    mean, lo, hi = bootstrap_mean(diff, t.race)
    return {"pairs": len(t), "races": t.race.nunique(), "baseline": t.baseline.mean(), "night": t.night.mean(), "diff": mean, "lo": lo, "hi": hi, "share_up": float((diff > 0).mean())}


def dtr_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Milestone 1's normalized-gap table on the recorded books, by time to each pair's first close."""
    d = df[df.liquid & df.norm_gap.notna() & df.resolution_ts.notna()].copy()
    hours = (d.resolution_ts - d.ts).dt.total_seconds() / 3600
    rows = []
    for lo, hi, name in [(168, np.inf, ">7d"), (24, 168, "1-7d"), (6, 24, "6-24h"), (1, 6, "1-6h"), (0, 1, "<1h"), (0, 24, "<1d (all)")]:
        g = d[(hours >= lo) & (hours < hi)]
        c = g[g.contested]
        rows.append({
            "time to first close": name, "pairs": g.pair_id.nunique(), "pair-snapshots": len(g),
            "normalized gap (×100)": round(100 * g.norm_gap.mean(), 2),
            "contested only": round(100 * c.norm_gap.mean(), 2),
            "mean exec gap (¢)": round(100 * g.g_exec.mean(), 2),
        })
    return pd.DataFrame(rows)


def hourly(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df.g_exec.notna()].copy()
    d["hour"] = d.ts.dt.floor("h")
    return d.groupby("hour").agg(
        g_exec=("g_exec", "mean"), mid=("abs_mid_gap", "mean"), norm=("norm_gap", "mean"),
        share=("g_exec", lambda x: (x >= 0.01).mean()), k_half=("k_half", "median"), p_half=("p_half", "median"),
        k_size=("k_bid_size", "median"), p_size=("p_bid_size", "median"), pairs=("pair_id", "nunique"),
    )


# --- Q2: who moved first -----------------------------------------------------------------------


def lead_sample(df: pd.DataFrame) -> pd.DataFrame:
    """One book per race: the Democratic pair, liquid and contested, with both mids present."""
    d = df[df.liquid & df.contested & df.pair_id.str.split("~").str[0].str.endswith("-D")]
    return d[d.k_mid.notna() & d.p_mid.notna()].copy()


def cross_correlation(d: pd.DataFrame) -> pd.DataFrame:
    """corr(ΔKalshi_t, ΔPolymarket_{t+lag}) across pooled pair-snapshots. Positive lag: Kalshi moves first."""
    rows = []
    for lag in LAGS:
        xs, ys = [], []
        for _, g in d.groupby("pair_id"):
            dk, dp = g.k_mid.diff().to_numpy(), g.p_mid.diff().to_numpy()
            short = g.ts.diff().dt.total_seconds().to_numpy() <= MAX_GRID_GAP_S
            dk, dp = np.where(short, dk, np.nan), np.where(short, dp, np.nan)
            if lag >= 0:
                xs.append(dk[: len(dk) - lag]); ys.append(dp[lag:])
            else:
                xs.append(dk[-lag:]); ys.append(dp[: len(dp) + lag])
        x, y = np.concatenate(xs), np.concatenate(ys)
        ok = ~np.isnan(x) & ~np.isnan(y)
        rows.append({"lag": int(lag), "corr": float(np.corrcoef(x[ok], y[ok])[0, 1]), "n": int(ok.sum())})
    return pd.DataFrame(rows)


def swing_events(d: pd.DataFrame) -> pd.DataFrame:
    """Swings of ≥5¢ in ~6 min on the blended mid; compares when each venue first crossed the halfway level."""
    rows = []
    for (pair, race), g in d.groupby(["pair_id", "race"]):
        g = g.reset_index(drop=True)
        m = ((g.k_mid + g.p_mid) / 2).to_numpy()
        move = np.abs(m[SWING_CYCLES:] - m[:-SWING_CYCLES])
        for i in np.argsort(-move):  # biggest first, then drop overlaps
            if move[i] < SWING_MOVE:
                break
            start = int(i)
            if any(abs(start - e["i"]) < SWING_SPACING for e in rows if e["pair_id"] == pair):
                continue
            lo, hi = max(0, start - SWING_CYCLES), min(len(g), start + 2 * SWING_CYCLES + 1)
            if start < SWING_CYCLES or hi - (start + SWING_CYCLES) < SWING_CYCLES:
                continue
            pre, post = np.median(m[lo:start + 1]), np.median(m[start + SWING_CYCLES:hi])
            if abs(post - pre) < SWING_MOVE:
                continue
            level, sign = (pre + post) / 2, np.sign(post - pre)
            seg = g.iloc[lo:hi]
            k_cross = seg.ts[sign * (seg.k_mid - level) >= 0]
            p_cross = seg.ts[sign * (seg.p_mid - level) >= 0]
            if k_cross.empty or p_cross.empty:
                continue
            rows.append({
                "pair_id": pair, "race": race, "i": start, "ts": g.ts[start], "move": post - pre,
                "lead_s": (p_cross.iloc[0] - k_cross.iloc[0]).total_seconds(),  # > 0: Kalshi crossed first
            })
    return pd.DataFrame(rows)


def ccf_asymmetry(d: pd.DataFrame, lags: tuple[int, ...] = (1, 2, 3), n: int = 2000) -> dict:
    """Sum of corr at lags +1..+3 minus -1..-3, with a CI from resampling whole races."""
    parts = {}
    for race, g in d.groupby("race"):
        dk, dp = g.k_mid.diff().to_numpy(), g.p_mid.diff().to_numpy()
        short = g.ts.diff().dt.total_seconds().to_numpy() <= MAX_GRID_GAP_S
        dk, dp = np.nan_to_num(np.where(short, dk, np.nan)), np.nan_to_num(np.where(short, dp, np.nan))
        parts[race] = {
            "kk": float(dk @ dk), "pp": float(dp @ dp),
            "fwd": sum(float(dk[: -L] @ dp[L:]) for L in lags), "back": sum(float(dk[L:] @ dp[: -L]) for L in lags),
        }
    t = pd.DataFrame(parts).T
    stat = lambda x: (x.fwd.sum() - x.back.sum()) / np.sqrt(x.kk.sum() * x.pp.sum())
    rng = np.random.default_rng(SEED)
    draws = [stat(t.iloc[rng.integers(0, len(t), len(t))]) for _ in range(n)]
    return {"stat": float(stat(t)), "lo": float(np.quantile(draws, 0.025)), "hi": float(np.quantile(draws, 0.975)), "races": len(t)}


def call_events(d: pd.DataFrame) -> pd.DataFrame:
    """Race calls: when each venue's mid last entered 90¢+ for the eventual winner and stayed there."""
    rows = []
    for (pair, race), g in d[d.k_res.notna()].groupby(["pair_id", "race"]):
        winner = g.k_res.iloc[0]
        k = g.k_mid if winner == 1 else 1 - g.k_mid
        p = g.p_mid if winner == 1 else 1 - g.p_mid
        if k.iloc[0] >= 0.9 or p.iloc[0] >= 0.9 or k.iloc[-1] < 0.9 or p.iloc[-1] < 0.9:
            continue  # already decided at the start of the night, or never reached 90¢ on both
        tk = g.ts[(k < 0.9).to_numpy()[::-1].cumsum()[::-1] == 0].iloc[0]
        tp = g.ts[(p < 0.9).to_numpy()[::-1].cumsum()[::-1] == 0].iloc[0]
        rows.append({"pair_id": pair, "race": race, "ts": tk, "lead_s": (tp - tk).total_seconds()})
    return pd.DataFrame(rows)


def lead_summary(ev: pd.DataFrame) -> dict:
    if ev.empty:
        return {"events": 0}
    mean, lo, hi = bootstrap_mean(ev.lead_s, ev.race)
    return {
        "events": len(ev), "races": ev.race.nunique(), "mean": mean, "lo": lo, "hi": hi, "median": float(ev.lead_s.median()),
        "kalshi_first": int((ev.lead_s > 0).sum()), "pm_first": int((ev.lead_s < 0).sum()), "tie": int((ev.lead_s == 0).sum()),
    }


# --- Q3: spreads and depth ---------------------------------------------------------------------


def spread_rows(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    core = (df.p_bid > 0.05) & (df.p_ask < 0.95)  # the filter scripts/backtest.py used for its 0.5¢
    for name, g in (("all pairs", df), ("all pairs, priced 5-95¢", df[core]), ("liquid, contested", df[df.liquid & df.contested])):
        for w in ("baseline", "night"):
            d = g[g.window == w]
            p, k = d[d.p_half.notna()], d[d.k_half.notna()]
            rows.append({
                "sample": name, "window": w,
                "PM half-spread, median (¢)": round(100 * p.p_half.median(), 2), "PM mean (¢)": round(100 * p.p_half.mean(), 2),
                "PM p90 (¢)": round(100 * p.p_half.quantile(0.9), 2), "PM share > 0.5¢": f"{(p.p_half > 0.005 + 1e-9).mean():.1%}",
                "Kalshi median (¢)": round(100 * k.k_half.median(), 2), "Kalshi mean (¢)": round(100 * k.k_half.mean(), 2),
                "Kalshi p90 (¢)": round(100 * k.k_half.quantile(0.9), 2),
                "PM top size (shares)": round(pd.concat([d.p_bid_size, d.p_ask_size]).median()),
                "Kalshi top size (contracts)": round(pd.concat([d.k_bid_size, d.k_ask_size]).median()),
            })
    return pd.DataFrame(rows)


def v0_error(df: pd.DataFrame) -> dict:
    d = df[df.g_exec.notna() & df.g_v0.notna() & df.window.isin(["baseline", "night"])]
    out = {}
    for w, g in d.groupby("window"):
        out[w] = {
            "real_mean": g.g_exec.mean(), "v0_mean": g.g_v0.mean(), "real_ge1": (g.g_exec >= 0.01).mean(), "v0_ge1": (g.g_v0 >= 0.01).mean(),
            "v0_false": ((g.g_v0 >= 0.01) & (g.g_exec < 0.01)).sum() / max(1, (g.g_v0 >= 0.01).sum()),
        }
    return out


# --- Q4: naive arb -----------------------------------------------------------------------------


def ceil_cent(x: np.ndarray) -> np.ndarray:
    return np.ceil(np.round(x * 100, 8)) / 100


def add_trade_values(e: pd.DataFrame) -> pd.DataFrame:
    """Per-trade size, gross and fees at each entry's quotes, on the top level only."""
    buy_k = e.direction == "buy_kalshi"
    e["k_price"] = np.where(buy_k, e.k_ask, 1 - e.k_bid)  # Kalshi YES, or Kalshi NO at 1 - bid
    e["p_price"] = np.where(buy_k, 1 - e.p_bid, e.p_ask)  # Polymarket NO at 1 - bid, or YES at ask
    e["size"] = np.where(buy_k, np.minimum(e.k_ask_size, e.p_bid_size), np.minimum(e.k_bid_size, e.p_ask_size))
    e["fee_k"] = ceil_cent(KALSHI_COEF * e.k_multiplier * e["size"] * e.k_price * (1 - e.k_price))
    e["fee_p"] = np.round(e.pm_fee_rate * e["size"] * e.p_price * (1 - e.p_price), 5)
    e["gap"] = 1 - e.k_price - e.p_price
    # At resolution, the Kalshi leg pays k_res on YES (1 - k_res on NO), the Polymarket leg the reverse.
    payoff = np.where(buy_k, e.k_res + (1 - e.p_res), (1 - e.k_res) + e.p_res)
    e["payoff"] = payoff
    e["gross_per"] = payoff - e.k_price - e.p_price
    e["gross"] = e.gross_per * e["size"]
    e["net"] = e.gross - e.fee_k - e.fee_p
    # Per contract with no cent rounding, so the economics aren't dominated by 1¢ fees on small sizes.
    e["net_per"] = e.gross_per - KALSHI_COEF * e.k_multiplier * e.k_price * (1 - e.k_price) - e.pm_fee_rate * e.p_price * (1 - e.p_price)
    return e


def find_episodes(df: pd.DataFrame) -> pd.DataFrame:
    """First snapshot of each run of executable gaps ≥ 1¢, plus the same pair's next snapshot."""
    rows = []
    cols = ["ts", "g_exec", "direction", "k_bid", "k_ask", "p_bid", "p_ask", "k_bid_size", "k_ask_size", "p_bid_size", "p_ask_size"]
    for pair, g in df[df.g_exec.notna()].groupby("pair_id"):
        g = g.reset_index(drop=True)
        on = (g.g_exec >= THRESHOLD).to_numpy()
        if not on.any():
            continue
        near = np.r_[False, g.ts.diff().dt.total_seconds().to_numpy()[1:] <= MAX_GRID_GAP_S]
        new = on & ~(np.r_[False, on[:-1]] & near)
        ids = np.cumsum(new)
        lengths = pd.Series(ids[on]).value_counts()
        first = g.loc[new, cols].copy()
        first["snapshots"] = lengths.reindex(ids[new]).to_numpy()
        nxt = (np.flatnonzero(new) + 1)
        has = nxt < len(g)
        first["next_gap"] = np.nan
        first.loc[first.index[has], "next_gap"] = g.g_exec.to_numpy()[nxt[has]]
        for c in ("pair_id", "race", "family", "k_res", "p_res", "k_multiplier", "pm_fee_rate", "liquid", "contested", "window"):
            first[c] = g.loc[new, c].to_numpy()
        rows.append(first)
    return add_trade_values(pd.concat(rows, ignore_index=True))


def arb_rows(ep: pd.DataFrame) -> pd.DataFrame:
    rows = []
    done = ep[ep.k_res.notna() & ep.p_res.notna()]
    for name, g in (("all", done), ("baseline", done[done.window == "baseline"]), ("night", done[done.window == "night"]),
                    ("liquid", done[done.liquid]), ("contested, liquid", done[done.liquid & done.contested])):
        if g.empty:
            continue
        rows.append({
            "entered": name, "episodes": len(g), "pairs": g.pair_id.nunique(),
            "median size (contracts)": round(g["size"].median(), 1), "median gap (¢)": round(100 * g.gap.median(), 2),
            "gross/contract (¢)": round(100 * np.average(g.gross_per, weights=g["size"]), 2),
            "net/contract, no rounding (¢)": round(100 * np.average(g.net_per, weights=g["size"]), 2),
            "share net > 0": f"{(g.net > 0).mean():.1%}",
            "gross ($)": round(g.gross.sum(), 0), "fees ($)": round((g.fee_k + g.fee_p).sum(), 0), "net ($)": round(g.net.sum(), 0),
            "gap gone next snapshot": f"{(g.next_gap < THRESHOLD).mean():.1%}",
        })
    return pd.DataFrame(rows)


# --- Output ------------------------------------------------------------------------------------


def et_axis(ax: plt.Axes, fmt: str = "%b %-d\n%-I%p") -> None:
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18], tz=ET))
    ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt, tz=ET))


def shade_night(ax: plt.Axes) -> None:
    ax.axvspan(NIGHT_START, NIGHT_END, color=GRID, alpha=0.5, lw=0, zorder=0)


def make_figures(h_liq: pd.DataFrame, h_con: pd.DataFrame, ccf: pd.DataFrame, ev: pd.DataFrame, ep: pd.DataFrame) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    # With fewer pairs left than this, the hourly lines are mostly Mississippi: leave them out.
    enough = lambda h: h.where(h.pairs >= MIN_PAIRS_PLOTTED)
    gap_liq, gap_con = enough(h_liq), enough(h_con)
    start, end = pd.Timestamp("2026-11-02 00:00", tz=ET), pd.Timestamp("2026-11-04 18:00", tz=ET)

    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True, height_ratios=[3, 1])
    ax = axes[0]
    shade_night(ax)
    for name, h in (("liquid", gap_liq), ("contested", gap_con)):
        ax.plot(h.index, 100 * h.g_exec, color=SAMPLE_COLORS[name], label=f"{name}: executable gap")
        ax.plot(h.index, 100 * h.mid, color=SAMPLE_COLORS[name], lw=1.2, ls="--", label=f"{name}: |mid gap|")
    ax.set(ylabel="hourly mean gap (¢)", xlim=(start, end))
    ax.set_ylim(bottom=0)
    ax.set_title(f"Cross-venue gaps around election night (shaded: night window; lines stop below {MIN_PAIRS_PLOTTED} pairs)")
    ax.legend(ncol=2, loc="upper left", fontsize=8)
    ax = axes[1]
    shade_night(ax)
    ax.plot(h_liq.index, h_liq.pairs, color=SAMPLE_COLORS["liquid"], label="liquid")
    ax.plot(h_con.index, h_con.pairs, color=SAMPLE_COLORS["contested"], label="contested")
    ax.set(ylabel="pairs with\nboth books", xlabel="US Eastern time")
    ax.set_ylim(bottom=0)
    et_axis(ax)
    fig.tight_layout(); fig.savefig(FIGS / "election_gaps.png", dpi=160); plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    ax = axes[0]
    shade_night(ax)
    ax.plot(gap_con.index, 100 * gap_con.p_half, color=COLORS["polymarket"], label="Polymarket")
    ax.plot(gap_con.index, 100 * gap_con.k_half, color=COLORS["kalshi"], label="Kalshi")
    ax.axhline(100 * V0_HALF_SPREAD, color=INK2, lw=1, ls=":")
    ax.annotate("v0 backtest: flat 0.5¢", (start, 100 * V0_HALF_SPREAD), xytext=(4, 4), textcoords="offset points", color=INK2, fontsize=8)
    ax.set(ylabel="median half-spread (¢)", xlim=(start, end))
    ax.set_ylim(0, 0.8)
    ax.set_title("Quoted half-spread and top-of-book size, liquid contested pairs")
    ax.legend(loc="lower left", fontsize=8)
    ax = axes[1]
    shade_night(ax)
    ax.plot(gap_con.index, gap_con.p_size, color=COLORS["polymarket"], label="Polymarket")
    ax.plot(gap_con.index, gap_con.k_size, color=COLORS["kalshi"], label="Kalshi")
    ax.set(yscale="log", ylabel="median size at best bid\n(contracts, log scale)", xlabel="US Eastern time")
    ax.legend(loc="lower left", fontsize=8)
    et_axis(ax)
    fig.tight_layout(); fig.savefig(FIGS / "election_spreads_depth.png", dpi=160); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    ax = axes[0]
    ax.axvline(0, color=INK2, lw=1)
    ax.plot(0.75 * ccf.lag, ccf["corr"], marker="o", markersize=8, color=SAMPLE_COLORS["contested"])
    ax.set(xlabel="lag in minutes (positive: Kalshi moves first)", ylabel="correlation of mid changes")
    ax.set_title("Cross-correlation, election night")
    ax = axes[1]
    if len(ev):
        lim = 480
        bins = np.arange(-lim - 22.5, lim + 45, 45)
        ax.hist(ev.lead_s.clip(-lim, lim), bins=bins, color=SAMPLE_COLORS["contested"], edgecolor=SURFACE, linewidth=2)
        ax.annotate("−480 s or earlier", (-lim, 3), xytext=(-8, 6), textcoords="offset points", fontsize=8, color=INK2)
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.axvline(0, color=INK2, lw=1)
    ax.set(xlabel="seconds (positive: Kalshi crossed first)", ylabel="swings")
    ax.set_title("Halfway crossing in ≥5¢ swings")
    fig.tight_layout(); fig.savefig(FIGS / "election_lead_lag.png", dpi=160); plt.close(fig)

    done = ep[ep.k_res.notna() & ep.p_res.notna()]
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.arange(-2.5, 4.25, 0.25)
    ax.hist(100 * done.gross_per.clip(-2.5, 4), bins=bins, histtype="step", linewidth=2, color=SAMPLE_COLORS["liquid"], label="gross")
    ax.hist(100 * done.net_per.clip(-2.5, 4), bins=bins, histtype="step", linewidth=2, color=COLORS["polymarket"], label="after fees")
    ax.axvline(0, color=INK2, lw=1)
    ax.set(xlim=(-2.5, 4), xlabel="P&L per contract held to resolution (¢)", ylabel="episodes")
    ax.set_title("v0 naive arb on recorded books (preliminary)")
    ax.legend()
    fig.tight_layout(); fig.savefig(FIGS / "election_arb_pnl.png", dpi=160); plt.close(fig)


def resolution_rows(pairs: pd.DataFrame, st: pd.DataFrame) -> dict:
    t = st.merge(pairs[["pair_id", "group", "race", "superset"]], on="pair_id")
    s = t[t.group == "sample"]
    done = s[s.k_res.notna() & s.p_res.notna()]
    disagree = done[(done.k_res - done.p_res).abs() > 0.5]
    lag = (done.p_closed_ts - done.k_settle).dt.total_seconds() / 3600
    per_race = done.pivot_table(index="race", values="k_res", aggfunc="sum")
    return {
        "sample": s, "done": done, "disagree": disagree, "open": s[s.k_res.isna() | s.p_res.isna()], "lag": lag,
        "race_sum": per_race, "dead": t[t.group == "dead_listing"], "wrong": t[t.group == "wrong_state"],
        "pm_first": int((done.p_closed_ts < done.k_settle).sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh-status", action="store_true", help="re-fetch market status from both venues")
    args = parser.parse_args()

    pairs = election_pairs()
    status = load_status(pairs, args.refresh_status)
    st = status_table(pairs, status)
    top = load_top(pairs)
    df = add_flags(build_panel(top, pairs, st))
    print(f"{df.pair_id.nunique()} pairs, {df.ts.nunique()} snapshots, {len(df)} pair-snapshots, {df.ts.min()} to {df.ts.max()}")

    # Wrong-state pair, kept apart: what it would have added.
    wrong_pairs = pairs[pairs.group == "wrong_state"].assign(group="sample")
    wrong = add_flags(build_panel(top, wrong_pairs, st))

    gaps = gap_rows(df)
    changes = {
        "liquid exec": paired_change(df, "g_exec", df.liquid),
        "liquid norm": paired_change(df, "norm_gap", df.liquid),
        "contested exec": paired_change(df, "g_exec", df.liquid & df.contested),
        "contested norm": paired_change(df, "norm_gap", df.liquid & df.contested),
        "contested mid": paired_change(df, "abs_mid_gap", df.liquid & df.contested),
        "chamber exec": paired_change(df, "g_exec", df.family == "chamber_control"),
    }
    dtr = dtr_rows(df)

    sample = lead_sample(df)
    night = sample[sample.window == "night"]
    base = sample[sample.window == "baseline"]
    ccf_night, ccf_base = cross_correlation(night), cross_correlation(base)
    ev_night, ev_base = swing_events(night), swing_events(base)
    lead_night, lead_base = lead_summary(ev_night), lead_summary(ev_base)
    calls = call_events(night)
    lead_calls = lead_summary(calls)
    asym = ccf_asymmetry(night)

    spreads = spread_rows(df)
    v0 = v0_error(df)

    ep = find_episodes(df)
    ep_wrong = find_episodes(wrong)
    arb = arb_rows(ep)
    res = resolution_rows(pairs, st)

    style()
    h_liq, h_con = hourly(df[df.liquid]), hourly(df[df.liquid & df.contested])
    make_figures(h_liq, h_con, ccf_night, ev_night, ep)

    results = dict(gaps=gaps, changes=changes, dtr=dtr, ccf_night=ccf_night, ccf_base=ccf_base, lead_night=lead_night, lead_base=lead_base,
                   spreads=spreads, v0=v0, arb=arb, res=res, ep=ep, ep_wrong=ep_wrong, df=df, wrong=wrong, st=st, pairs=pairs, lead_calls=lead_calls, asym=asym)
    write_report(results)


def fmt_ci(v: dict, scale: float = 100) -> str:
    return f"{scale * v['diff']:+.2f} (95% CI {scale * v['lo']:+.2f} to {scale * v['hi']:+.2f})"


def write_report(r: dict) -> None:
    df, ep, res, ch, gaps, dtr, spreads = r["df"], r["ep"], r["res"], r["changes"], r["gaps"], r["dtr"], r["spreads"]
    wrong, ep_wrong = r["wrong"], r["ep_wrong"]
    ln, lc, asym, v0 = r["lead_night"], r["lead_calls"], r["asym"], r["v0"]
    ccf = r["ccf_night"].set_index("lag")["corr"]

    def cell(sample: str, window: str, col: str):
        return gaps[(gaps["sample"] == sample) & (gaps.window == window)][col].iloc[0]

    def spread(sample: str, window: str, col: str):
        return spreads[(spreads["sample"] == sample) & (spreads.window == window)][col].iloc[0]

    done = ep[ep.k_res.notna() & ep.p_res.notna()]
    night_ep = done[done.window == "night"]
    kept = night_ep[night_ep.next_gap >= THRESHOLD]
    base_ep = done[done.window == "baseline"]
    per = lambda g, c: 100 * np.average(g[c], weights=g["size"])
    open_ep = ep[ep.k_res.isna() | ep.p_res.isna()]
    all_with = pd.concat([df, wrong])
    full = df[df.window.isin(["baseline", "night"])]
    both_books = full[["k_bid", "k_ask", "p_bid", "p_ask"]].notna().all(axis=1)
    one_way = np.maximum(full.gap_buy_k.fillna(-1), full.gap_buy_p.fillna(-1)) >= THRESHOLD
    partial_hits, complete_hits = int((one_way & ~both_books).sum()), int((one_way & both_books).sum())
    no_full = [f"`{x.split(chr(126))[0]}`" for x in sorted(set(df.pair_id) - set(df[df.g_exec.notna()].pair_id))]
    night_gaps = df[df.window == "night"].drop_duplicates("ts").ts.sort_values().diff().dt.total_seconds()
    lag = res["lag"]
    wn = wrong[wrong.window == "night"]
    wb = wrong[wrong.window == "baseline"]
    dtr_day = dtr[dtr["time to first close"] == "<1d (all)"].iloc[0]
    dtr_week = dtr[dtr["time to first close"] == "1-7d"].iloc[0]
    dead = res["dead"]
    dead_div = dead[(dead.k_res - dead.p_res).abs() > 0.5]
    open_rows = res["open"][["pair_id", "k_status", "p_res_status", "k_close"]]
    prices = {
        p: json.loads(r_["pm"]["outcomePrices"])[0]
        for p, r_ in json.loads(STATUS_CACHE.read_text()).items() if p in set(open_rows.pair_id)
    }
    last = df.sort_values("ts").groupby("pair_id").tail(1).set_index("pair_id")
    open_table = pd.DataFrame([{
        "pair": row.pair_id, "Kalshi status": row.k_status, "Polymarket resolution status": row.p_res_status,
        "Gamma YES price": prices[row.pair_id],
        "last Kalshi bid/ask": f"{last.k_bid[row.pair_id]:.3f}/{last.k_ask[row.pair_id]:.3f}",
        "last Polymarket bid/ask": f"{last.p_bid[row.pair_id]:.3f}/{last.p_ask[row.pair_id]:.3f}",
    } for row in open_rows.itertuples()])
    fetched = json.loads(STATUS_CACHE.read_text()).get("_fetched_at", "2026-11-05")

    lines = [
        "# Election night 2026: Kalshi vs Polymarket on the recorded books",
        "",
        "Generated by `scripts/election_night.py` from the order-book snapshots (every ~45 s, Oct 28 to Nov 5) and each venue's market status. "
        "All arb figures are **preliminary**: top-level size, fees only.",
        "",
        "## Main findings",
        "",
        f"- **Gaps did not widen on election night; executable gaps narrowed.** On liquid contested pairs the mean executable gap fell from "
        f"{100 * ch['contested exec']['baseline']:.2f}¢ in the baseline to {100 * ch['contested exec']['night']:.2f}¢ on the night, a within-pair change of "
        f"{fmt_ci(ch['contested exec'])}¢. The price-normalized gap was flat: {100 * ch['contested norm']['baseline']:.2f} to {100 * ch['contested norm']['night']:.2f} (×100), change {fmt_ci(ch['contested norm'])}.",
        f"- **The recorded data do not confirm Milestone 1's widening (6.6 to 15.8), which comes only from 2024.** The normalized gap on recorded books is {dtr_week['normalized gap (×100)']:.2f} at 1-7 days and {dtr_day['normalized gap (×100)']:.2f} in the last day. "
        "Milestone 1's <1d election bucket held only 2024 pair-days (Nov 5-7, 2024). With the pull now running through settlement, the same 1-minute midpoints give 3.52 in the last day of 2026 against 15.83 in 2024. That is close to the recorded books, so the data source is not the cause and the widening is specific to 2024. This can't tell whether it was a real lag or empty 2024 books producing phantom midpoints.",
        f"- **No venue consistently moved first, and the answer depends on the move.** Most price discovery lands in the same 45 s snapshot (mid-change correlation {ccf[0]:.2f}). Ordinary moves lean slightly to Kalshi: correlation {ccf[1]:.2f} with Kalshi one snapshot ahead and {ccf[-1]:.2f} with Polymarket ahead (+1..3 minus −1..3 asymmetry {asym['stat']:+.3f}, CI {asym['lo']:+.3f} to {asym['hi']:+.3f}). "
        f"In {ln['events']} swings of ≥5¢ across {ln['races']} races, Kalshi crossed the halfway level first {ln['kalshi_first']} times, Polymarket {ln['pm_first']}, with {ln['tie']} ties (mean {ln['mean']:+.0f} s, CI {ln['lo']:+.0f} to {ln['hi']:+.0f}; positive means Kalshi first). "
        f"On the move to a final 90¢ for the winner, Polymarket was first in {lc['pm_first']} of {lc['events']} races and Kalshi in {lc['kalshi_first']} (median {lc['median']:+.0f} s; the mean's CI, {lc['lo']:+.0f} to {lc['hi']:+.0f} s, spans zero).",
        f"- **The 0.5¢ half-spread holds at the median, but depth collapsed.** The median Polymarket half-spread is {spread('all pairs', 'baseline', 'PM half-spread, median (¢)'):.2f}¢ in both windows; the mean rises from {spread('all pairs', 'baseline', 'PM mean (¢)'):.2f}¢ to {spread('all pairs', 'night', 'PM mean (¢)'):.2f}¢ and the share wider than 0.5¢ from {spread('all pairs', 'baseline', 'PM share > 0.5¢')} to {spread('all pairs', 'night', 'PM share > 0.5¢')}. "
        f"On liquid contested pairs the median top-of-book size fell from {spread('liquid, contested', 'baseline', 'PM top size (shares)'):,} to {spread('liquid, contested', 'night', 'PM top size (shares)'):,} shares on Polymarket and from {spread('liquid, contested', 'baseline', 'Kalshi top size (contracts)'):,} to {spread('liquid, contested', 'night', 'Kalshi top size (contracts)'):,} contracts on Kalshi.",
        f"- **The naive arb loses money after fees (preliminary).** Across {len(done):,} resolved episodes, gross is {per(done, 'gross_per'):.2f}¢ per contract and net of fees {per(done, 'net_per'):.2f}¢. Every episode's gross equals its entry gap, since no sample pair diverged. "
        f"Fees reach about 2.75¢ per contract at 50¢ prices (Kalshi 0.07, Polymarket 0.04), while only {cell('liquid, contested', 'night', '≥3¢')} of contested night-time snapshots show a gap ≥3¢. Night entries come closest ({per(night_ep, 'net_per'):+.2f}¢), but {(night_ep.next_gap < THRESHOLD).mean():.0%} of those gaps were gone one snapshot later (baseline {(base_ep.next_gap < THRESHOLD).mean():.0%}).",
        f"- **The venues agreed on all {len(res['done'])} settled pairs in the sample.** No Polymarket resolution was disputed. Kalshi settled first every time, with Polymarket closing a median {lag.median():.1f} h later (range {lag.min():.1f} to {lag.max():.1f} h). Mississippi Senate (2 pairs) is still open on both.",
        f"- **One matched pair is two different races.** The Kalshi series `SENATELA` is the Kentucky Senate race (rules and title say Kentucky; candidates Booker and Barr), while its Polymarket match is Louisiana. Its gaps are artifacts: {100 * wb.abs_mid_gap.mean():.1f}¢ mean in the baseline and {100 * wn.abs_mid_gap.mean():.1f}¢ on the night, up to {100 * wn.g_exec.max():.1f}¢ executable. It is excluded here. On 2026-11-05 it was removed from `data/pairs.csv` (logged in `data/pair_exclusions.csv`), and the Kalshi market now pairs with Polymarket's Kentucky race.",
        "",
        "## Sample and definitions",
        "",
        f"- **Pairs.** {df.pair_id.nunique()} pairs across {df.race.nunique()} races: Senate and governor pairs with -26 Kalshi tickers, plus the 4 chamber-control pairs. Those have tickers ending in -2026, outside the literal -26 filter, but they are midterm markets and are shown separately in the tables. All are labelled equivalent and oriented the same way; the code handles flipped and subset pairs as `kpgap.backtest` does, but none occur here. All have rubric score 3, so these data can't test H2 within the group.",
        f"- **Left out.** The 10 `KXSENATE*` pairs (see Resolution) and the 2 `SENATELA-26` pairs.",
        f"- **Windows.** Night is Nov 3 18:00 ET to Nov 4 12:00 ET (23:00Z to 17:00Z, EST). Baseline runs from Oct 28 22:05Z, once recorder restarts ended, to the start of the night: {(NIGHT_START - BASE_START).total_seconds() / 86_400:.1f} days rather than a full week, because recording began on Oct 28.",
        f"- **Live quotes only.** A pair counts only before its Kalshi close and Polymarket close, at snapshots with bids and asks on both venues ({both_books.mean():.1%} of pair-snapshots). Quotes are never carried forward. The most chaotic moments are therefore partly missing, because Kalshi closes at the media call and books thin out around it.",
        f"- **Subsamples.** Liquid uses the `scripts/backtest.py` screen (Kalshi ≥ {LIQUID_KALSHI_CONTRACTS:,} contracts, Polymarket ≥ ${LIQUID_PM_USD:,}), applied to current lifetime volume, which includes the night itself. Contested means a median baseline Kalshi mid of {100 * CONTESTED[0]:.0f}-{100 * CONTESTED[1]:.0f}¢. A race's D and R pairs are separate books but not independent, so CIs resample whole races.",
        "- **Gaps.** Executable gap = max(bid_K − ask_P, bid_P − ask_K, 0). Normalized gap = |mid gap| / √(P(1−P)) for P in 5-95¢, as in Milestone 1.",
        "",
        "## 1. Executable and mid-to-mid gaps",
        "",
        gaps.to_markdown(index=False),
        "",
        "Within-pair change, night minus baseline, which removes the effect of pairs dropping out as races are called:",
        "",
        pd.DataFrame([{
            "measure": name, "pairs": ch[key]["pairs"], "races": ch[key]["races"],
            "baseline": round(scale * ch[key]["baseline"], 2), "night": round(scale * ch[key]["night"], 2),
            "change": round(scale * ch[key]["diff"], 2), "95% CI": f"{scale * ch[key]['lo']:+.2f} to {scale * ch[key]['hi']:+.2f}",
            "share of pairs up": f"{ch[key]['share_up']:.0%}",
        } for name, key, scale in [
            ("liquid: exec gap (¢)", "liquid exec", 100), ("liquid: normalized (×100)", "liquid norm", 100),
            ("contested: exec gap (¢)", "contested exec", 100), ("contested: abs. mid gap (¢)", "contested mid", 100),
            ("contested: normalized (×100)", "contested norm", 100), ("chamber: exec gap (¢)", "chamber exec", 100),
        ]]).to_markdown(index=False),
        "",
        "By time to each pair's first close (liquid pairs). Compare the 1-minute baseline as refreshed on 2026-11-05: 2026 pair-days give 6.81 above 30 days, 3.31 at 7-30 days, 3.79 at 1-7 days and 3.52 under 1 day, and 2024 pair-days give 3.98, 5.09, 6.85 and 15.83. Milestone 1's original election row (6.60, 4.05, 6.47, 15.83) ended before the 2026 settlements, so its last bucket was all 2024:",
        "",
        dtr.to_markdown(index=False),
        "",
        "![Gaps](../figures/election_gaps.png)",
        "",
        "## 2. Who moved first",
        "",
        f"One book per race (the Democratic pair), liquid and contested. Grid about 45 s, so ties are common and leads under 45 s can't be seen.",
        "",
        pd.DataFrame([{
            "event type": name, "events": v["events"], "races": v.get("races"), "Kalshi first": v.get("kalshi_first"), "Polymarket first": v.get("pm_first"), "same snapshot": v.get("tie"),
            "mean lead (s, + = Kalshi)": round(v["mean"]) if v["events"] else None, "median (s)": round(v["median"]) if v["events"] else None,
            "95% CI (s)": f"{v['lo']:+.0f} to {v['hi']:+.0f}" if v["events"] else "",
        } for name, v in [("swings ≥5¢ in ~6 min, night", ln), ("swings ≥5¢ in ~6 min, baseline", r["lead_base"]), ("race reaching 90¢ for the winner, night", lc)]]).to_markdown(index=False),
        "",
        r["ccf_night"].assign(minutes=lambda x: (0.75 * x.lag).round(2), corr=lambda x: x["corr"].round(3))[["lag", "minutes", "corr", "n"]].query("abs(lag) <= 4").to_markdown(index=False),
        "",
        "Three limits on this read. The recorder fetches Kalshi, then Polymarket, within each round and stamps both with the round's start time, so the venues are not observed at exactly the same instant. "
        "Polymarket can quote in 0.1¢ ticks where Kalshi uses 1¢ between 10¢ and 90¢, so small Polymarket moves can register sooner; that would favor Polymarket, so it doesn't explain the slight Kalshi lean in the cross-correlation. And the 90¢ events only cover races whose books on both venues survived until then, and their mean is driven by a few long leads.",
        "",
        "![Lead-lag](../figures/election_lead_lag.png)",
        "",
        "## 3. Spreads and top-of-book depth",
        "",
        spreads.to_markdown(index=False),
        "",
        f"Using the flat 0.5¢ instead of real Polymarket quotes barely moves the average gap: mean {100 * v0['baseline']['v0_mean']:.2f}¢ vs {100 * v0['baseline']['real_mean']:.2f}¢ real in the baseline and {100 * v0['night']['v0_mean']:.2f}¢ vs {100 * v0['night']['real_mean']:.2f}¢ on the night. "
        f"It does misclassify some snapshots: {v0['baseline']['v0_false']:.1%} of the v0 ≥1¢ flags in the baseline and {v0['night']['v0_false']:.1%} on the night are below 1¢ on the real book. "
        "Late-night hourly medians in the figure sit below 0.5¢ because the surviving markets are mostly near 0 or 100¢, where both venues quote finer ticks; the lines stop once fewer than 5 pairs remain.",
        "",
        "![Spreads and depth](../figures/election_spreads_depth.png)",
        "",
        "## 4. Naive arb on recorded books (preliminary)",
        "",
        "The v0 rule: enter at the first snapshot of each run with an executable gap ≥1¢, at the size on both top levels, and hold to resolution. Kalshi fee `ceil_to_cent(0.07·C·P(1−P))` (every series is `quadratic`, multiplier 1). Polymarket fee `rate·C·P(1−P)` at the Gamma `feeSchedule` rate, 0.04 on every pair.",
        "",
        r["arb"].to_markdown(index=False),
        "",
        f"Dollar totals overstate capacity, because a run that flickers off and on re-enters against the same resting orders, and a race's D and R pairs are nearly the same trade. Read the per-contract columns. "
        f"Among night entries whose gap was still ≥1¢ one snapshot later ({len(kept)} of {len(night_ep)}), net is {per(kept, 'net_per'):+.2f}¢ per contract and {'-' if kept.net.sum() < 0 else ''}${abs(kept.net.sum()):,.0f} in total. "
        f"Not included: carry and interest (about 0.08¢ per contract per week at 4%, and most positions here settled within days), rebalancing, and fills beyond the top level. Gamma shows only the current fee configuration, so past fee status is assumed unchanged. "
        f"Polymarket's taker rebate is ignored, and the 4 chamber pairs' holding rewards are not counted. {len(open_ep)} episodes on the open Mississippi pairs are excluded (mean entry gap {100 * open_ep.gap.mean():.2f}¢).",
        "",
        "![Arb P&L](../figures/election_arb_pnl.png)",
        "",
        "## 5. Resolution consistency",
        "",
        f"Status as of {fetched[:10]}.",
        "",
        f"- **Settled:** {len(res['done'])} of {len(res['sample'])} sample pairs, with {len(res['disagree'])} disagreements. Each of the {len(res['race_sum'])} settled races paid exactly one of D and R on Kalshi, and none of the Polymarket resolutions was disputed.",
        "- **Rules:** Kalshi pays on the party sworn in or inaugurated, with accelerated determination once media organizations project a winner. Polymarket pays once AP, Fox and NBC all call the race, otherwise on certification. These can differ in principle, but no settled race split, including the chamber pairs with their different majority and Speaker rules. One election with no split doesn't show the risk is absent.",
        f"- **Timing:** Kalshi settled first in all {len(res['done'])}. Unlike `PRES-2024-DJT`, which Kalshi settled at inauguration, no leg here waited on the swearing-in.",
        f"- **Apparent divergences that are not real ({len(dead_div)}):** {', '.join(f'`{x.split(chr(126))[0]}`' for x in dead_div.pair_id)}. All {len(dead)} `KXSENATE*` listings had {'zero' if (dead.k_volume == 0).all() else 'some'} volume and were settled No in December 2025, on both the D and R sides, nearly a year before the vote. That can't follow from their rules (\"sworn in ... for the term beginning in 2027\"), so it looks like Kalshi retiring a duplicate listing. The live `SENATE*` markets agree with Polymarket for Arkansas, Colorado, Idaho and Oklahoma. Louisiana has no live 2026 Kalshi market in `pairs.csv`.",
        "- **`SENATELA-26`:** both venues paid the Republican side, but on different races (Kalshi's event is titled \"Kentucky Senate winner?\"), so this agreement says nothing about the pair.",
        "",
        "### Unresolved",
        "",
        open_table.to_markdown(index=False),
        "",
        "Mississippi is the only open race, with both venues pricing the Democrat near 97¢. Polymarket's `posed` status carries a proposed-price value of 69 (the same value appears as `reproposed_price` on settled markets) and an October 2025 timestamp, so it does not look like a live proposal, and the market is still accepting orders. Neither API says why the race is open, and it's not treated as resolved here.",
        "",
        "## Data notes",
        "",
        f"- Recording ran through the night with a longest gap between rounds of {night_gaps.max():.0f} s.",
        f"- By about 1 AM ET on Nov 4 only about 5 liquid pairs remain, and by about 9 AM ET only Mississippi. Within-pair changes weight each pair equally, which is why they are the main comparison.",
        f"- Pairs with no two-sided book on both venues at any snapshot: {', '.join(no_full) or 'none'}. One-sided snapshots (either venue missing a bid or ask) are left out; one-way gaps ≥1¢ appear in {partial_hits:,} of those, against {complete_hits:,} complete snapshots.",
        f"- `SENATELA-26` was in Milestone 1's pair list as `equivalent` with score 3 until 2026-11-05, so its gaps were in the all-pairs baseline tables, though not the liquid sample. Pooled over all snapshots here, including it would raise the mean executable gap from {100 * df[df.window == 'night'].g_exec.mean():.2f}¢ to {100 * all_with[all_with.window == 'night'].g_exec.mean():.2f}¢ on the night and from {100 * df[df.window == 'baseline'].g_exec.mean():.2f}¢ to {100 * all_with[all_with.window == 'baseline'].g_exec.mean():.2f}¢ in the baseline. It produced {len(ep_wrong)} episodes.",
        "",
    ]
    TABLES.mkdir(parents=True, exist_ok=True)
    (TABLES / "election_night.md").write_text("\n".join(lines))
    print("\n".join(lines[6:15]))
    print(open_table.to_string())
    print(lc, asym, len(kept), per(kept, "net_per"), kept.net.sum())
    print("dead", dead[["pair_id", "k_res", "p_res", "k_volume"]].to_string())


if __name__ == "__main__":
    main()
