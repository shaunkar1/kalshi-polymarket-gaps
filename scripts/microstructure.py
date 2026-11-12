"""Trade-level inputs for the net-P&L engine: Polymarket spreads, latency scaling, depth.

    uv run python scripts/microstructure.py

Writes data/results/{pm_spreads,latency_scaling,spread_validation}.csv.

- **Polymarket effective half-spread.** Polymarket's price history is a 1-minute midpoint, so the
  historical bid/ask is unknown. Each fill is matched to the midpoint of its minute, and
  |fill price - mid| is that fill's effective half-spread. The engine uses the median per pair-month.
  The recorded books (Oct 28 2026 on) give the quoted half-spread for the same markets as a check.
- **Latency scaling.** For lags of 2 s to 15 min, the mean absolute change in same-side trade prices
  (taker buys of YES only, so bid-ask bounce does not count as a move). The engine scales each
  episode's observed one-minute gap closure by ratio(lag) = E|dp(lag)| / E|dp(60 s)|.
"""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd

from kpgap.align import drop_placeholder_mids, load_prices
from kpgap.pull import LAKE, safe

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
LAGS_S = [2, 5, 10, 30, 60, 300, 900]


def load_trades(venue: str, market_id: str) -> pd.DataFrame | None:
    files = sorted(glob.glob(str(LAKE / "trades" / venue / safe(market_id) / "*.parquet")))
    if not files:
        return None
    t = pd.concat([pd.read_parquet(f, columns=["ts", "yes_price", "size", "taker_side"]) for f in files])
    t = t.dropna(subset=["yes_price"]).astype({"yes_price": "float64", "size": "float64"})
    t["ts"] = pd.to_datetime(t.ts, utc=True).astype("datetime64[us, UTC]")
    return t.sort_values("ts").reset_index(drop=True)


def effective_half_spreads(trades: pd.DataFrame, mids: pd.DataFrame) -> pd.DataFrame:
    m = mids[["ts", "mid"]].assign(ts=lambda d: d.ts.astype("datetime64[us, UTC]")).astype({"mid": "float64"})
    t = trades.assign(minute=trades.ts.dt.floor("min"))
    t = pd.merge_asof(t.sort_values("minute"), m.rename(columns={"ts": "minute"}), on="minute",
                      direction="backward", tolerance=pd.Timedelta("2min"))
    t = t[t.mid.between(0.03, 0.97)]
    return t.assign(half_spread=(t.yes_price - t.mid).abs(), month=t.ts.dt.strftime("%Y-%m"))


def abs_moves(trades: pd.DataFrame) -> dict[int, tuple[float, int]]:
    out = {}
    for side in ("buy_yes", "buy_no"):
        s = trades[trades.taker_side == side]
        if len(s) < 50:
            continue
        ts = s.ts.dt.tz_convert(None).to_numpy().astype("datetime64[us]").astype(np.int64)
        px = s.yes_price.to_numpy()
        for lag in LAGS_S:
            j = np.searchsorted(ts, ts + lag * 1_000_000, side="right") - 1
            ok = j > np.arange(len(ts))  # a later trade exists within the lag
            # Only count origins where the series continues past the lag (no end-of-data truncation).
            ok &= ts + lag * 1_000_000 <= ts[-1]
            if ok.any():
                d = np.abs(px[j[ok]] - px[ok]).sum()
                prev = out.get(lag, (0.0, 0))
                out[lag] = (prev[0] + d, prev[1] + int((ts + lag * 1_000_000 <= ts[-1]).sum()))
    return out


def recorded_half_spreads() -> pd.DataFrame:
    files = glob.glob(str(ROOT / "data" / "orderbooks" / "polymarket" / "*" / "*.parquet"))
    cols = ["market_id", "ts", "side", "level", "price"]
    books = pd.concat([b[b.level == 0] for b in (pd.read_parquet(f, columns=cols) for f in files)])
    top = books.pivot_table(index=["market_id", "ts"], columns="side", values="price").dropna().reset_index()
    top = top[(top.bid > 0.03) & (top.ask < 0.97)]
    top["day"] = pd.to_datetime(top.ts, utc=True).dt.strftime("%Y-%m-%d")
    return top.assign(half_spread=(top.ask - top.bid) / 2)


def main() -> None:
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    stats = pd.read_csv(RESULTS / "pair_stats.csv")
    liquid = set(stats.loc[stats.liquid, "pair_id"])

    spread_rows, fills = [], []
    moves = {"kalshi": {}, "polymarket": {}}
    for pair in pairs.itertuples():
        if pair.pair_id not in set(stats.pair_id):
            continue
        pt = load_trades("polymarket", pair.pm_market_id)
        pm = load_prices("polymarket", pair.pm_market_id)
        if pt is not None and pm is not None:
            pm = drop_placeholder_mids(pm.dropna(subset=["mid"]))
            e = effective_half_spreads(pt, pm)
            if len(e):
                g = e.groupby("month").half_spread.agg(["median", "size"]).reset_index()
                spread_rows.append(g.assign(pair_id=pair.pair_id, pm_market_id=pair.pm_market_id, category=pair.category))
                fills.append(e[e.ts >= "2026-10-28"].assign(market_id=pair.pm_market_id, day=lambda d: d.ts.dt.strftime("%Y-%m-%d")))
        if pair.pair_id in liquid:
            for venue, mid in (("kalshi", pair.kalshi_market_id), ("polymarket", pair.pm_market_id)):
                t = pt if venue == "polymarket" else load_trades("kalshi", mid)
                if t is None:
                    continue
                for lag, (s, n) in abs_moves(t).items():
                    prev = moves[venue].get(lag, (0.0, 0))
                    moves[venue][lag] = (prev[0] + s, prev[1] + n)

    spreads = pd.concat(spread_rows, ignore_index=True).rename(columns={"median": "pm_half_spread", "size": "n_fills"})
    spreads.to_csv(RESULTS / "pm_spreads.csv", index=False)

    lat = []
    for venue, d in moves.items():
        base = d[60][0] / d[60][1]
        for lag in LAGS_S:
            s, n = d[lag]
            lat.append({"venue": venue, "lag_s": lag, "mean_abs_move": s / n, "ratio_to_60s": (s / n) / base, "n": n})
    lat = pd.DataFrame(lat)
    lat.to_csv(RESULTS / "latency_scaling.csv", index=False)

    # Check: trade-based effective half-spread vs quoted half-spread on recorded books, same market-day.
    rec = recorded_half_spreads().groupby(["market_id", "day"]).half_spread.median().rename("quoted")
    eff = pd.concat(fills).groupby(["market_id", "day"]).half_spread.median().rename("effective") if fills else pd.Series(dtype=float)
    val = pd.concat([rec, eff], axis=1, join="inner").reset_index()
    val.to_csv(RESULTS / "spread_validation.csv", index=False)

    print(f"PM spreads: {len(spreads)} pair-months; median {spreads.pm_half_spread.median():.4f}")
    print(spreads.groupby("category").pm_half_spread.median())
    print(lat.pivot(index="lag_s", columns="venue", values="ratio_to_60s").round(3))
    if len(val):
        print(f"validation: {len(val)} market-days; median quoted {val.quoted.median():.4f}, effective {val.effective.median():.4f}, "
              f"spearman {val.quoted.corr(val.effective, method='spearman'):.2f}")


if __name__ == "__main__":
    main()
