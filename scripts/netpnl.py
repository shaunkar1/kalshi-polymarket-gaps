"""Run the net-P&L engine over every aligned pair (see kpgap.netpnl for the cost model).

    uv run python scripts/microstructure.py   # first: spreads and latency scaling from trades
    uv run python scripts/netpnl.py

Writes:
- data/results/net_episodes.csv: one row per episode with entry prices, every cost component,
  ex-ante net edge, realized net P&L, the same at 1/5/15-minute execution delays, and a depth proxy.
- data/results/h1_minutes.csv: per pair, gap-minutes (g_exec ≥ 1¢) and how many have g_exec ≤ c.
- data/results/h1_ratio_hist.npz: pooled histogram of g_exec / c over gap-minutes.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from kpgap.align import aligned_path
from kpgap.backtest import Params, add_gaps, episodes
from kpgap.netpnl import (
    DELAYS_MIN, KALSHI_MAKER_SERIES, LATENCIES_S, Scenario, costs, derive, divergence_rates, latency_ratio,
    leg_prices, load_rates, load_trades, pm_fee_start, settle_times,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
RATIO_BINS = np.r_[np.arange(0, 10.01, 0.02), np.inf]
PARTICIPATION = 0.10  # share of each venue's traded volume during an episode we assume we could take


def half_spreads(stats: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, float]:
    s = pd.read_csv(RESULTS / "pm_spreads.csv")
    s = s[s.n_fills >= 20]
    by_pair = s.groupby("pair_id").pm_half_spread.median()
    return s.set_index(["pair_id", "month"]).pm_half_spread, by_pair, float(s.pm_half_spread.median())


def volume_between(t: pd.DataFrame | None, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    if t is None or t.empty:
        return np.zeros(len(start))
    ts = t.ts.to_numpy()
    cum = np.r_[0.0, np.cumsum(t["size"].to_numpy())]
    return cum[np.searchsorted(ts, end, side="left")] - cum[np.searchsorted(ts, start, side="left")]


def main() -> None:
    sc = Scenario()
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    markets = markets.astype({"result": "float64"}).set_index(["venue", "market_id"])
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv").set_index("pair_id")
    stats = pd.read_csv(RESULTS / "pair_stats.csv")
    fee_cfg = pd.read_csv(ROOT / "data" / "pm_fee_config.csv").set_index("pm_market_id")
    fee_from = pd.to_datetime(pd.read_csv(ROOT / "data" / "pm_fee_dates.csv").set_index("pm_market_id").fee_from, utc=True, format="ISO8601")
    rates = load_rates()
    pi = divergence_rates(stats)
    hs_month, hs_pair, hs_all = half_spreads(stats)
    params = Params()
    print("P(inconsistent resolution | R):", {k: round(v, 4) for k, v in pi.items()})

    eps, h1_rows = [], []
    hist = {"liquid_equivalent": np.zeros(len(RATIO_BINS) - 1), "liquid_all": np.zeros(len(RATIO_BINS) - 1)}
    for s in stats.itertuples():
        pair = pairs.loc[s.pair_id]
        pair_ns = pd.Series({**pair.to_dict(), "pair_id": s.pair_id})
        path = aligned_path(s.pair_id)
        if not path.exists():
            continue
        df = pd.read_parquet(path)
        month = df.ts.dt.strftime("%Y-%m")
        fallback = hs_pair.get(s.pair_id, hs_all)
        df["pm_h"] = [hs_month.get((s.pair_id, m), fallback) for m in month] if (s.pair_id in hs_pair.index) else fallback
        superset = pair.superset if isinstance(pair.superset, str) else ""
        df = add_gaps(df, params, superset)

        settle_k, settle_p = settle_times(markets, pair_ns)
        cfg = fee_cfg.loc[pair.pm_market_id] if pair.pm_market_id in fee_cfg.index else None
        pm_rate, pm_from = pm_fee_start(cfg, legacy_fees=True, observed=fee_from.get(pair.pm_market_id))
        legacy = pm_from is not None and cfg is not None and pd.to_datetime(cfg.created_at, utc=True) < pd.Timestamp("2026-03-30", tz="UTC")
        hold = bool(cfg.holding_rewards) if cfg is not None and pd.notna(cfg.holding_rewards) else False
        maker_ok = pair.kalshi_market_id.startswith(KALSHI_MAKER_SERIES)
        kw = dict(settle_k=settle_k, settle_p=settle_p, pm_rate=pm_rate, pm_fee_from=pm_from,
                  kalshi_maker_ok=maker_ok, rates=rates, sc=sc, holding_rewards=hold)

        # H1: every gap-minute, with the cost of trading at that minute.
        gm = df[df.g_exec >= params.threshold]
        if len(gm):
            pk, pp = leg_prices(gm.direction.to_numpy(), gm.k_bid.to_numpy(), gm.k_ask.to_numpy(), gm.p_mid.to_numpy(), gm.pm_h.to_numpy())
            c = costs(gm.ts, pk, pp, **kw)
            cost = (c.fee_k + c.fee_p + c.carry_net + c.ramps).to_numpy()
            ratio = gm.g_exec.to_numpy() / cost
            h1_rows.append({"pair_id": s.pair_id, "category": s.category, "label": s.label, "liquid": s.liquid,
                            "rubric_score": s.rubric_score, "gap_minutes": len(gm), "le_cost": int((gm.g_exec.to_numpy() <= cost).sum()),
                            "median_ratio": float(np.median(ratio)), "mean_cost": float(cost.mean())})
            if s.liquid:
                hist["liquid_all"] += np.histogram(ratio, RATIO_BINS)[0]
                if s.label == "equivalent":
                    hist["liquid_equivalent"] += np.histogram(ratio, RATIO_BINS)[0]

        ep = episodes(df, params)
        if ep.empty:
            continue
        rows = df.set_index("ts")
        start = ep.start
        e = pd.DataFrame({"pair_id": s.pair_id, "category": s.category, "family": s.family, "label": s.label,
                          "rubric_score": s.rubric_score, "liquid": s.liquid, "start": start.to_numpy(),
                          "minutes": ep.minutes.to_numpy(), "persistent": ep.persistent.to_numpy(),
                          "direction": ep.direction.to_numpy(), "gap_median": ep.gap_median.to_numpy(),
                          "gap_mid_mean": ep.gap_mid_mean.to_numpy(), "gap_mid_median": ep.gap_mid_median.to_numpy()})
        at = rows.loc[start]
        e["k_bid"], e["k_ask"], e["k_mid"] = at.k_bid.to_numpy(), at.k_ask.to_numpy(), at.k_mid.to_numpy()
        e["p_mid"], e["pm_h"] = at.p_mid.to_numpy(), at.pm_h.to_numpy()
        e["gap_mid_abs"] = at.gap_mid.abs().to_numpy()
        e["g_exec"] = at.g_exec.to_numpy()
        e["k_half_spread"] = (at.k_ask - at.k_bid).to_numpy() / 2
        pk, pp = leg_prices(e.direction.to_numpy(), e.k_bid.to_numpy(), e.k_ask.to_numpy(), e.p_mid.to_numpy(), e.pm_h.to_numpy())
        e["p_k"], e["p_p"] = pk, pp
        c = costs(e.start, pk, pp, **kw)
        e = pd.concat([e, c], axis=1)
        e["pm_rate"], e["pm_legacy"], e["kalshi_maker_ok"], e["holding_rewards"] = pm_rate, legacy, maker_ok, hold
        e["pi_r"] = pi.get(int(s.rubric_score), np.nan)
        e["days_to_settle"] = np.maximum(e.years_k, e.years_p) * 365
        e["settle_gap_days"] = (settle_k - settle_p).total_seconds() / 86_400

        # The same direction entered 1, 5 and 15 minutes late (NaN if that minute is off the grid).
        for d in DELAYS_MIN:
            later = rows.reindex(start + pd.Timedelta(minutes=d))
            g_buy_k, g_buy_p = later.gap_buy_k.to_numpy(), later.gap_buy_p.to_numpy()
            e[f"g_dir_{d}m"] = np.where(e.direction == "buy_kalshi", g_buy_k, g_buy_p)
            pkd, ppd = leg_prices(e.direction.to_numpy(), later.k_bid.to_numpy(), later.k_ask.to_numpy(), later.p_mid.to_numpy(), later.pm_h.to_numpy())
            e[f"p_k_{d}m"], e[f"p_p_{d}m"] = pkd, ppd

        # Outcomes in the Kalshi market's YES terms.
        k_res, p_res = s.kalshi_result, s.pm_result
        if pd.notna(k_res) and pd.notna(p_res):
            e["payoff"] = np.where(e.direction == "buy_kalshi", 1 + (k_res - p_res), 1 + (p_res - k_res))
        else:
            e["payoff"] = np.nan

        # Depth proxy: contracts traded on each venue while the episode lasted.
        tk = load_trades("kalshi", pair.kalshi_market_id, ("ts", "yes_price", "size"))
        tp = load_trades("polymarket", pair.pm_market_id, ("ts", "yes_price", "size"))
        lo = e.start.dt.tz_convert(None).to_numpy().astype("datetime64[us]")
        hi = (ep.end + pd.Timedelta("60s")).dt.tz_convert(None).to_numpy().astype("datetime64[us]")
        e["vol_k"] = volume_between(None if tk is None else tk.assign(ts=tk.ts.dt.tz_convert(None)), lo, hi)
        e["vol_p"] = volume_between(None if tp is None else tp.assign(ts=tp.ts.dt.tz_convert(None)), lo, hi)
        e["capacity"] = PARTICIPATION * np.minimum(e.vol_k, e.vol_p)
        eps.append(e)

    eps = pd.concat(eps, ignore_index=True)

    # Latency: mean one-minute closure of the executable gap at episode starts, per category (liquid pairs).
    e1 = eps[eps.liquid & eps.g_dir_1m.notna()]
    closure = (e1.g_exec - e1.g_dir_1m).groupby(e1.category).mean()
    eps["closure_1m"] = eps.category.map(closure).fillna(float((e1.g_exec - e1.g_dir_1m).mean()))
    for lag in LATENCIES_S:
        eps[f"latency_{lag}s"] = eps.closure_1m * latency_ratio(lag)
    print("one-minute closure at episode start (¢):", (100 * closure).round(3).to_dict())
    print("latency ratios:", {lag: round(latency_ratio(lag), 3) for lag in LATENCIES_S})

    eps = derive(eps, sc)

    eps.to_csv(RESULTS / "net_episodes.csv", index=False)
    pd.DataFrame(h1_rows).to_csv(RESULTS / "h1_minutes.csv", index=False)
    np.savez(RESULTS / "h1_ratio_hist.npz", bins=RATIO_BINS, **hist)
    liq = eps[eps.liquid]
    print(f"{len(eps)} episodes ({len(liq)} liquid). Liquid: mean g_exec {100 * liq.g_exec.mean():.2f}¢, "
          f"mean breakeven {100 * liq.breakeven.mean():.2f}¢, share net_exante > 0 {(liq.net_exante > 0).mean():.1%}, "
          f"mean realized net {100 * liq.net_realized.mean():.2f}¢")


if __name__ == "__main__":
    main()
