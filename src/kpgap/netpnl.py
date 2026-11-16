"""Net-P&L engine: the docs/cost_model.md specification, applied per episode and per gap-minute.

All amounts are $ per contract pair (one YES on one venue plus one NO on the other, paying $1).

    quoted gap  = spread crossing + executable gap
    exec gap    = fees + lock-up (carry net of offsets) + ramps + latency + resolution risk + residual

- **Spread crossing.** Kalshi bid/ask come from the 1-minute candles. Polymarket's history has only a
  midpoint, so its half-spread is the median effective half-spread of that pair's fills in that
  month (scripts/microstructure.py), which matches the recorded books' quoted spreads.
- **Fees.** Kalshi taker `ceil_cent(0.07·C·P(1−P))` per order of C contracts (maker variant 0.0175 on
  maker-fee series from 2025-07-08). Polymarket F_PM2 `rate·p(1−p)` with each market's current
  Gamma `feeSchedule`; zero before 2026-01-05, and for markets created before 2026-03-30 the date
  fees were switched on is unknown, so the base case starts them on 2026-03-30 and a sensitivity
  case never charges them (cost_model.md §7.3).
- **Lock-up.** Each leg's cash outlay `K` earns nothing until its venue settles:
  `carry = K_K·d_K·(r − APY_K) + K_P·d_P·(r − hold)`, d in years, r = 3-month T-bill on the entry
  date, APY_K = Kalshi's interest on positions from 2024-10-10, hold = Polymarket's 4% holding reward
  where enabled. Settlement times are each venue's own (Kalshi `settle_ts`; Polymarket resolution
  plus one hour to redeem).
- **Ramps.** Rebalancing half the payout across venues: 0.5·(2.0 + 2.5) bps. Gas 0 (relayer wallet).
- **Latency.** The executable gap at an episode's start closes by `closure_1m` on average over the
  next minute (measured per category). A delay of δ seconds costs `closure_1m · ratio(δ)`, where
  `ratio` is the trade-based price-move ratio E|Δp(δ)|/E|Δp(60 s)|.
- **Resolution risk.** If the venues resolve inconsistently, both legs lose, so the expected value
  of the trade is `g − π_R`, where π_R is the probability of an inconsistent resolution for rubric
  score R (estimated from closed pairs, monotone in R; see `divergence_rates`).
"""

from __future__ import annotations

import glob
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .pull import LAKE, ROOT, safe

KALSHI_TAKER = 0.07
KALSHI_MAKER = 0.0175
KALSHI_MAKER_START = pd.Timestamp("2025-07-08", tz="UTC")
KALSHI_MAKER_SERIES = ("KXFEDDECISION", "KXFED-", "KXCPI")
PM_FEES_START = pd.Timestamp("2026-01-05", tz="UTC")
PM_V2_START = pd.Timestamp("2026-03-30", tz="UTC")
PM_HOLD_START, PM_HOLD_RATE = pd.Timestamp("2025-09-24", tz="UTC"), 0.04
# Kalshi APY on cash and positions; change dates are bracketed by Wayback snapshots (cost_model.md §5).
KALSHI_APY = [("2024-10-10", 0.0405), ("2025-04-13", 0.0375), ("2025-08-16", 0.0400),
              ("2025-11-03", 0.0350), ("2025-12-19", 0.0325), ("2026-10-28", 0.0350)]
RAMPS = 0.5 * (2.0 + 2.5) / 1e4
PM_REDEEM = pd.Timedelta("1h")
KALSHI_SETTLE_FALLBACK, PM_SETTLE_FALLBACK = pd.Timedelta("1h"), pd.Timedelta("4h")
LATENCIES_S = (2, 5, 10)
DELAYS_MIN = (1, 5, 15)


@dataclass(frozen=True)
class Scenario:
    contracts: int = 100  # order size; Kalshi rounds each order's fee up to the cent
    latency_s: int = 5
    pm_legacy_fees: bool = True  # charge pre-2026-03-30 markets from their observed fee switch-on
    kalshi_maker: bool = False


def kalshi_fee(price: np.ndarray, contracts: int, coef: float | np.ndarray = KALSHI_TAKER) -> np.ndarray:
    """Per-contract Kalshi fee for one order of `contracts` at `price` (symmetric in P)."""
    raw = coef * contracts * price * (1 - price)
    return np.ceil(np.round(raw * 100, 9)) / 100 / contracts


def pm_fee(price: np.ndarray, rate: float | np.ndarray, contracts: int = 100) -> np.ndarray:
    """Per-share Polymarket F_PM2 fee for one order: rate·C·p·(1−p) rounded to 5 dp, divided by C."""
    return np.round(rate * contracts * price * (1 - price), 5) / contracts


def kalshi_apy(ts: pd.Series) -> np.ndarray:
    starts = pd.to_datetime([d for d, _ in KALSHI_APY], utc=True).as_unit("us")
    rates = np.array([0.0] + [r for _, r in KALSHI_APY])
    return rates[np.searchsorted(starts.to_numpy(), ts.to_numpy(), side="right")]


def load_rates() -> pd.Series:
    """FRED DTB3 (3-month T-bill, percent) as a daily decimal series, forward-filled."""
    r = pd.read_csv(ROOT / "data" / "dtb3.csv", na_values=".")
    r["day"] = pd.to_datetime(r.observation_date, utc=True)
    s = r.set_index("day").DTB3.astype(float).div(100)
    full = pd.date_range(s.index.min(), pd.Timestamp.now(tz="UTC").floor("D"), freq="D")
    return s.reindex(full).ffill()


def load_trades(venue: str, market_id: str, cols: tuple[str, ...] = ("ts", "yes_price", "size", "taker_side")) -> pd.DataFrame | None:
    files = sorted(glob.glob(str(LAKE / "trades" / venue / safe(market_id) / "*.parquet")))
    if not files:
        return None
    t = pd.concat([pd.read_parquet(f, columns=list(cols)) for f in files])
    t = t.dropna(subset=["yes_price"]).astype({"yes_price": "float64", "size": "float64"})
    t["ts"] = pd.to_datetime(t.ts, utc=True).astype("datetime64[us, UTC]")
    return t.sort_values("ts").reset_index(drop=True)


def divergence_rates(stats: pd.DataFrame) -> dict[int, float]:
    """P(inconsistent resolution | R) from closed pairs: the Jeffreys Beta(½, ½) posterior mean per
    group, with adjacent scores pooled until the rates are non-decreasing in R (pool-adjacent-violators)."""
    c = stats[stats.kalshi_result.notna() & stats.pm_result.notna()]
    g = c.groupby("rubric_score").divergent_resolution.agg(k=lambda s: int((s == True).sum()), n="size")  # noqa: E712

    def rate(b: list) -> float:
        return (g.loc[b, "k"].sum() + 0.5) / (g.loc[b, "n"].sum() + 1)

    blocks = [[r] for r in g.index]
    while (bad := next((i for i in range(len(blocks) - 1) if rate(blocks[i]) > rate(blocks[i + 1])), None)) is not None:
        blocks[bad : bad + 2] = [blocks[bad] + blocks[bad + 1]]
    return {int(r): rate(b) for b in blocks for r in b}


def leg_prices(direction: np.ndarray, k_bid, k_ask, p_mid, h) -> tuple[np.ndarray, np.ndarray]:
    """Prices paid per leg: Kalshi YES at the ask or Kalshi NO at 1 − bid; Polymarket the other side."""
    buy_k = direction == "buy_kalshi"
    p_k = np.where(buy_k, k_ask, 1 - k_bid)
    p_p = np.where(buy_k, 1 - (p_mid - h), p_mid + h)
    return p_k, p_p


def costs(
    ts: pd.Series, p_k: np.ndarray, p_p: np.ndarray, settle_k: pd.Timestamp, settle_p: pd.Timestamp,
    pm_rate: float, pm_fee_from: pd.Timestamp | None, kalshi_maker_ok: bool, rates: pd.Series, sc: Scenario,
    holding_rewards: bool = False,
) -> pd.DataFrame:
    """Per-contract cost components at entry time(s) `ts` (vectorized)."""
    ts = pd.Series(pd.to_datetime(ts, utc=True)).reset_index(drop=True)
    coef = np.full(len(ts), KALSHI_TAKER)
    if sc.kalshi_maker and kalshi_maker_ok:
        coef = np.where(ts >= KALSHI_MAKER_START, KALSHI_MAKER, coef)
    fee_k = kalshi_fee(np.asarray(p_k, float), sc.contracts, coef)
    pm_on = (pm_fee_from is not None) & (ts >= max(pm_fee_from, PM_FEES_START)) if pm_fee_from is not None else np.zeros(len(ts), bool)
    fee_p = np.where(pm_on, pm_fee(np.asarray(p_p, float), pm_rate, sc.contracts), 0.0)
    r = rates.reindex(ts.dt.floor("D")).ffill().bfill().to_numpy()
    yr = 365 * 86_400
    d_k = np.clip((settle_k - ts).dt.total_seconds().to_numpy(), 0, None) / yr
    d_p = np.clip((settle_p + PM_REDEEM - ts).dt.total_seconds().to_numpy(), 3600, None) / yr
    kk, kp = p_k + fee_k, p_p + fee_p
    apy = kalshi_apy(ts)
    hold = np.where(holding_rewards & (ts >= PM_HOLD_START).to_numpy(), PM_HOLD_RATE, 0.0)
    carry_gross = r * (kk * d_k + kp * d_p)
    offsets = apy * kk * d_k + hold * kp * d_p
    return pd.DataFrame({
        "fee_k": fee_k, "fee_p": fee_p, "pm_fee_on": pm_on, "r": r, "years_k": d_k, "years_p": d_p,
        "kd_k": kk * d_k, "kd_p": kp * d_p, "apy_k": apy, "hold_p": hold,
        "carry_gross": carry_gross, "offsets": offsets, "carry_net": carry_gross - offsets, "ramps": RAMPS,
    })


def pm_fee_start(cfg: pd.Series | None, legacy_fees: bool, observed: pd.Timestamp | None = None) -> tuple[float, pd.Timestamp | None]:
    """(rate, first date fees apply) for one Polymarket market from its Gamma fee config.

    Markets created before 2026-03-30 that charge fees today are charged from `observed`, the
    switch-on time read from on-chain fills (data/pm_fee_dates.csv), or from 2026-03-30 without it.
    """
    if cfg is None or not bool(cfg.get("fees_enabled")) or not (cfg.get("fee_rate") or 0) > 0:
        return 0.0, None
    created = pd.to_datetime(cfg.get("created_at"), utc=True, errors="coerce")
    if pd.notna(created) and created >= PM_V2_START:
        return float(cfg.fee_rate), created
    if not legacy_fees:
        return 0.0, None
    return float(cfg.fee_rate), observed if observed is not None and pd.notna(observed) else PM_V2_START


def settle_times(markets: pd.DataFrame, pair) -> tuple[pd.Timestamp, pd.Timestamp]:
    k = markets.loc[("kalshi", pair.kalshi_market_id)]
    p = markets.loc[("polymarket", pair.pm_market_id)]
    sk = k.settle_ts if pd.notna(k.settle_ts) else k.close_ts + KALSHI_SETTLE_FALLBACK
    sp = p.settle_ts if pd.notna(p.settle_ts) else p.close_ts + PM_SETTLE_FALLBACK
    return pd.Timestamp(sk).tz_convert("UTC"), pd.Timestamp(sp).tz_convert("UTC")


def latency_ratio(lag_s: float) -> float:
    """Average over both venues of E|Δp(lag)| / E|Δp(60 s)|, interpolated in log-lag."""
    lat = pd.read_csv(ROOT / "data" / "results" / "latency_scaling.csv")
    m = lat.groupby("lag_s").ratio_to_60s.mean()
    if lag_s <= 0:
        return 0.0
    return float(np.interp(math.log(lag_s), np.log(m.index.to_numpy(float)), m.to_numpy()))


def derive(eps: pd.DataFrame, sc: Scenario, pm_h_scale: float = 1.0, r_shift: float = 0.0, haircut_scale: float = 1.0) -> pd.DataFrame:
    """Recompute every cost-dependent column of an episode table under a scenario.

    The stored components (leg prices, per-leg capital-years, rates, spreads) don't depend on the
    scenario, so sensitivity cases don't need another pass over the raw data.
    """
    e = eps.copy()
    start = pd.to_datetime(e.start, utc=True)
    dh = (pm_h_scale - 1) * e.pm_h
    p_p = e.p_p + dh
    coef = np.where(sc.kalshi_maker & e.kalshi_maker_ok.astype(bool) & (start >= KALSHI_MAKER_START), KALSHI_MAKER, KALSHI_TAKER)
    e["fee_k"] = kalshi_fee(e.p_k.to_numpy(), sc.contracts, coef)
    pm_on = e.pm_fee_on.astype(bool) & (sc.pm_legacy_fees | ~e.pm_legacy.astype(bool))
    e["fee_p"] = np.where(pm_on, pm_fee(p_p.to_numpy(), e.pm_rate.to_numpy(), sc.contracts), 0.0)
    e["carry_net"] = (e.r + r_shift) * (e.kd_k + e.kd_p) - e.apy_k * e.kd_k - e.hold_p * e.kd_p
    e["latency"] = e[f"latency_{sc.latency_s}s"] if sc.latency_s else 0.0
    e["risk"] = haircut_scale * e.pi_r
    e["g_exec"] = e.g_exec - dh
    cost = e.fee_k + e.fee_p + e.carry_net + e.ramps
    e["cost_h1"] = cost
    e["breakeven"] = cost + e.latency + e.risk
    e["net_exante"] = e.g_exec - e.breakeven
    e["gross_realized"] = e.payoff - e.p_k - p_p
    e["net_realized"] = e.gross_realized - cost - e.latency
    for d in DELAYS_MIN:
        p_k_d, p_p_d = e[f"p_k_{d}m"], e[f"p_p_{d}m"] + dh
        fees_d = kalshi_fee(p_k_d.fillna(0.5).to_numpy(), sc.contracts, coef) + np.where(pm_on, pm_fee(p_p_d.fillna(0.5).to_numpy(), e.pm_rate.to_numpy(), sc.contracts), 0.0)
        cost_d = fees_d + e.carry_net + e.ramps
        e[f"net_exante_{d}m"] = e[f"g_dir_{d}m"] - dh - cost_d - e.risk
        e[f"net_realized_{d}m"] = e.payoff - p_k_d - p_p_d - cost_d
    return e
