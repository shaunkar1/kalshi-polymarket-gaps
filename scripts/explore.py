"""Exploratory analyses beyond the pre-registered tests (paper section 7).

    uv run python scripts/explore.py

Reads the aligned 1-minute panels, data/results/{pair_stats,pair_days,net_episodes}.csv and the
recorded order books. Writes docs/results/explore.md, data/results/explore_*.csv and
docs/figures/fig11–fig17. Also redraws Milestone 1's figures 1–5 (figure 1's title was clipped).

1. Hour of week: mean |mid gap| by US Eastern weekday and hour.
2. Lead–lag: correlation of 1-minute mid changes across venues at ±10 minutes, and which venue
   moves when a gap of ≥ 2¢ closes to ≤ 0.5¢ within 30 minutes.
3. Gap half-life: AR(1) on each pair's demeaned 1-minute gap, ln(½)/ln(φ) minutes.
4. Calendar heatmap: weekly normalized gap by market family, 2024–2026.
5. Order-book capacity: walk both recorded books (top 10 levels) to get profit after taker fees
   against trade size, per pair-snapshot.
6. Strategy equity curves from the net-P&L engine's episodes, with and without a bankroll limit.
7. Final 24 hours before resolution, normalized gap in 10-minute steps.

Liquid equivalent pairs throughout, as in the paper's main sample.
"""

from __future__ import annotations

import glob
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from backtest import CATEGORIES, COLORS, GRID, INK, INK2, SURFACE, make_figures, style
from kpgap.align import aligned_path
from kpgap.netpnl import KALSHI_TAKER, Scenario, derive, divergence_rates, pm_fee_start

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
FIGS = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "results" / "explore.md"
ET = "America/New_York"
LAGS = np.arange(-10, 11)
CLOSE_H = 30  # minutes allowed for a gap to close
Q_GRID = np.array([1, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000])
BOOKS_TO = "2026-11-12"  # the paper's book window ends here; later snapshots are the out-of-sample check
BLUES = plt.get_cmap("Blues")
GROUPS = ["fed", "cpi", "election 2024", "election 2026", "shutdown"]
GROUP_COLORS = {"fed": COLORS["fed"], "cpi": COLORS["cpi"], "election 2024": "#0f6e4c", "election 2026": COLORS["election"],
                "shutdown": COLORS["shutdown"]}


def group(pair_id: str, category: str) -> str:
    if category != "election":
        return category
    y = pd.Series([pair_id]).str.extract(r"-(?:20)?(\d\d)-", expand=False).iloc[0]
    return f"election 20{y}" if isinstance(y, str) else "election"


def md(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False)


# ---------------------------------------------------------------- 1, 2, 3, 7: one pass over the panels

def panel_pass(sel: pd.DataFrame) -> dict:
    how = {"gap": np.zeros(168), "spread": np.zeros(168), "n": np.zeros(168)}
    lead, close, hl = [], [], []
    last = {g: [np.zeros(145), np.zeros(145)] for g in GROUPS}
    for s in sel.itertuples():
        path = aligned_path(s.pair_id)
        if not path.exists():
            continue
        df = pd.read_parquet(path, columns=["ts", "k_bid", "k_ask", "k_mid", "p_mid", "resolution_ts"])
        g = (df.p_mid - df.k_mid).to_numpy()
        et = df.ts.dt.tz_convert(ET)
        key = (et.dt.dayofweek * 24 + et.dt.hour).to_numpy()
        how["gap"] += np.bincount(key, np.abs(g), 168)
        how["spread"] += np.bincount(key, (df.k_ask - df.k_bid).to_numpy(), 168)
        how["n"] += np.bincount(key, minlength=168)

        # Full minute grid so that lags and horizons count real minutes.
        idx = ((df.ts - df.ts.iloc[0]).dt.total_seconds() // 60).astype(int).to_numpy()
        K, P = np.full(idx[-1] + 1, np.nan), np.full(idx[-1] + 1, np.nan)
        K[idx], P[idx] = df.k_mid.to_numpy(), df.p_mid.to_numpy()
        dK, dP = np.diff(K), np.diff(P)
        cc = []
        for L in LAGS:  # L > 0: Kalshi's move now, Polymarket's move L minutes later (Kalshi leads)
            a, b = (dK[: len(dK) - L], dP[L:]) if L >= 0 else (dK[-L:], dP[: len(dP) + L])
            m = ~np.isnan(a) & ~np.isnan(b)
            ok = m.sum() >= 500 and a[m].std() > 0 and b[m].std() > 0
            cc.append(np.corrcoef(a[m], b[m])[0, 1] if ok else np.nan)
        lead.append({"pair_id": s.pair_id, "group": group(s.pair_id, s.category), **{f"L{L}": c for L, c in zip(LAGS, cc)}})

        G = P - K
        g0, g1 = G[:-CLOSE_H], G[CLOSE_H:]
        m = ~np.isnan(g0) & ~np.isnan(g1) & (np.abs(g0) >= 0.02) & (np.abs(g1) <= 0.005)
        if m.any():
            sgn = np.sign(g0[m])
            dk, dp = (K[CLOSE_H:] - K[:-CLOSE_H])[m], (P[CLOSE_H:] - P[:-CLOSE_H])[m]
            close.append({"pair_id": s.pair_id, "group": group(s.pair_id, s.category), "events": int(m.sum()),
                          "kalshi": float((sgn * dk).sum()), "polymarket": float((-sgn * dp).sum())})

        x = G - np.nanmean(G)
        a, b = x[:-1], x[1:]
        m = ~np.isnan(a) & ~np.isnan(b)
        phi = float((a[m] * b[m]).sum() / (a[m] ** 2).sum()) if m.sum() > 100 else np.nan
        hl.append({"pair_id": s.pair_id, "group": group(s.pair_id, s.category), "phi": phi,
                   "half_life_min": np.log(0.5) / np.log(phi) if 0 < phi < 1 else np.nan,
                   "kalshi_volume": s.kalshi_volume, "pm_volume_usd": s.pm_volume_usd})

        mins = ((df.resolution_ts - df.ts).dt.total_seconds() / 60).to_numpy()
        pp = ((df.k_mid + df.p_mid) / 2).to_numpy()
        ok = (mins >= 0) & (mins <= 1440) & (pp > 0.05) & (pp < 0.95)
        grp = group(s.pair_id, s.category)
        if ok.any() and grp in last:
            bins = (mins[ok] // 10).astype(int)
            last[grp][0] += np.bincount(bins, np.abs(g[ok]) / np.sqrt(pp[ok] * (1 - pp[ok])), 145)
            last[grp][1] += np.bincount(bins, minlength=145)
    return {"how": how, "lead": pd.DataFrame(lead), "close": pd.DataFrame(close), "hl": pd.DataFrame(hl), "last": last}


# ---------------------------------------------------------------- 5: recorded order books

def ladders(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (market_id, ts): 10-level price and size arrays for bids and asks."""
    w = df.groupby(["market_id", "ts", "side", "level"])[["price", "size"]].first().unstack("level").unstack("side")
    w.columns = w.columns.set_names(["field", "level", "side"])
    return w


def side(frame: pd.DataFrame, field: str, s: str) -> np.ndarray:
    sub = frame[field]
    if s not in sub.columns.get_level_values("side"):
        return np.full((len(frame), 10), np.nan)
    return sub.xs(s, axis=1, level="side").reindex(columns=range(10)).to_numpy(float)


def fill(price: np.ndarray, size: np.ndarray, per_contract: np.ndarray, q: float) -> np.ndarray:
    """Total of `per_contract` over the first q contracts of each ladder (NaN if the book is too thin)."""
    size = np.nan_to_num(size)
    cum = np.cumsum(size, axis=1)
    prev = np.concatenate([np.zeros((len(size), 1)), cum[:, :-1]], axis=1)
    take = np.clip(q - prev, 0, size)
    tot = np.nansum(take * np.nan_to_num(per_contract), axis=1)
    return np.where(cum[:, -1] >= q, tot, np.nan)


def book_pass(pairs: pd.DataFrame, fee_cfg: pd.DataFrame, stride: int = 2, days: tuple[str, str] = ("", BOOKS_TO)) -> pd.DataFrame:
    eq = pairs[pairs.label == "equivalent"]
    k_of = dict(zip(eq.pm_market_id, eq.kalshi_market_id))
    flip = dict(zip(eq.pm_market_id, ~eq.pm_yes_is_kalshi_yes.astype(bool)))
    cat = dict(zip(eq.pm_market_id, eq.category))
    rate = {}
    for pm in eq.pm_market_id:
        cfg = fee_cfg.loc[pm] if pm in fee_cfg.index else None
        r, start = pm_fee_start(cfg, legacy_fees=True)
        rate[pm] = r if start is not None else 0.0  # all recorded snapshots are after 2026-03-30
    out = []
    files = sorted(glob.glob(str(ROOT / "data" / "orderbooks" / "kalshi" / "*" / "*.parquet")))
    files = [f for f in files if days[0] <= Path(f).parent.name <= days[1]]
    for kf in files[::stride]:
        pf = kf.replace("/kalshi/", "/polymarket/")
        if not Path(pf).exists():
            continue
        kb, pb = pd.read_parquet(kf), pd.read_parquet(pf)
        pb = pb[pb.market_id.isin(k_of)]
        kb = kb[kb.market_id.isin(set(k_of.values()))]
        if pb.empty or kb.empty:
            continue
        K, P = ladders(kb), ladders(pb)
        pm_all = P.index.get_level_values(0)
        P.index = pd.MultiIndex.from_arrays([pm_all.map(k_of), P.index.get_level_values(1)], names=["kalshi_id", "ts"])
        pm_row = pd.Series(np.asarray(pm_all), index=P.index)
        keep = ~P.index.duplicated()
        P, pm_row = P[keep], pm_row[keep]
        K.index = K.index.set_names(["kalshi_id", "ts"])
        common = K.index.intersection(P.index)
        if len(common) == 0:
            continue
        K, P, pm_ids = K.loc[common], P.loc[common], pm_row.loc[common].to_numpy()
        k_bid_p, k_bid_s = side(K, "price", "bid"), side(K, "size", "bid")
        k_ask_p, k_ask_s = side(K, "price", "ask"), side(K, "size", "ask")
        p_bid_p, p_bid_s = side(P, "price", "bid"), side(P, "size", "bid")
        p_ask_p, p_ask_s = side(P, "price", "ask"), side(P, "size", "ask")
        fl = np.array([flip[m] for m in pm_ids])
        # Polymarket's book is for its YES token; for flipped pairs, its YES bid is a Kalshi-YES ask at 1 − price.
        pb_p = np.where(fl[:, None], 1 - p_ask_p, p_bid_p)
        pb_s = np.where(fl[:, None], p_ask_s, p_bid_s)
        pa_p = np.where(fl[:, None], 1 - p_bid_p, p_ask_p)
        pa_s = np.where(fl[:, None], p_bid_s, p_ask_s)
        r = np.array([rate[m] for m in pm_ids])[:, None]
        kfee = lambda p: KALSHI_TAKER * p * (1 - p)  # noqa: E731
        rows = {"kalshi_id": common.get_level_values(0), "ts": common.get_level_values(1),
                "category": [cat[m] for m in pm_ids],
                "top_gap": np.maximum(pb_p[:, 0] - k_ask_p[:, 0], k_bid_p[:, 0] - pa_p[:, 0])}
        for q in Q_GRID:
            # A: buy YES on Kalshi (asks), sell YES on Polymarket (its bids). B: the reverse.
            a = (fill(pb_p, pb_s, pb_p, q) - fill(k_ask_p, k_ask_s, k_ask_p, q)
                 - fill(k_ask_p, k_ask_s, kfee(k_ask_p), q) - fill(pb_p, pb_s, r * pb_p * (1 - pb_p), q))
            b = (fill(k_bid_p, k_bid_s, k_bid_p, q) - fill(pa_p, pa_s, pa_p, q)
                 - fill(k_bid_p, k_bid_s, kfee(k_bid_p), q) - fill(pa_p, pa_s, r * pa_p * (1 - pa_p), q))
            rows[f"q{q}"] = np.fmax(a, b)
        out.append(pd.DataFrame(rows))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


# ---------------------------------------------------------------- 6: strategy equity curves

def strategies(eps: pd.DataFrame, bankroll: float = 10_000) -> pd.DataFrame:
    e = eps[eps.liquid & eps.payoff.notna()].sort_values("start").copy()
    e["size"] = np.minimum(100, e.capacity).fillna(0)
    e["release"] = e.start + pd.to_timedelta(e.days_to_settle, unit="D")
    unit_cost = (e.p_k + e.p_p + e.fee_k + e.fee_p).to_numpy()
    sized = np.zeros(len(e))
    free, locked = bankroll, []  # (release time, capital)
    for i, (t, ok, cap, uc) in enumerate(zip(e.start, e.net_exante > 0, e["size"], unit_cost)):
        while locked and locked[0][0] <= t:
            free += locked.pop(0)[1]
        if ok and cap > 0:
            q = min(cap, np.floor(free / uc))
            if q > 0:
                sized[i] = q
                free -= q * uc
                locked.append((e.release.iloc[i], q * uc))
                locked.sort(key=lambda x: x[0])
    e["pnl_all"] = e["size"] * e.net_realized
    e["pnl_filtered"] = np.where(e.net_exante > 0, e["size"] * e.net_realized, 0.0)
    e["pnl_bankroll"] = sized * e.net_realized
    e["capital_used"] = sized * unit_cost
    return e


def next_day(day: str) -> str:
    return (pd.Timestamp(day) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def persistence(books: pd.DataFrame) -> pd.DataFrame:
    """Share of profitable pair-snapshots still profitable at the same size in the pair's next snapshot.

    The recorder fetched the two venues a few seconds apart, so a cross could be an artifact of a price
    moving in between. A cross still there one cycle (about 45 s) later is not a few-second artifact.
    """
    b = books.sort_values(["kalshi_id", "ts"]).reset_index(drop=True)
    g = b.groupby("kalshi_id")
    gap = (g.ts.shift(-1) - b.ts).dt.total_seconds()
    has_next = gap.between(20, 120)
    rows = []
    for (cat, d) in b[has_next].groupby("category"):
        nxt = g[[f"q{q}" for q in Q_GRID]].shift(-1).loc[d.index]
        for q in (1, 100, 1000, 10000):
            now = d[f"q{q}"] > 0
            rows.append({"category": cat, "contracts": q, "profitable_pct": round(100 * now.mean(), 2),
                         "still_profitable_next_pct": round(100 * (now & (nxt[f"q{q}"] > 0)).sum() / max(now.sum(), 1), 1)})
    cols = [f"q{q}" for q in Q_GRID]
    best = b[cols].clip(lower=0).max(axis=1)
    kept = np.minimum(best, g[cols].shift(-1).clip(lower=0).max(axis=1).fillna(0)).where(has_next, 0)
    out = pd.DataFrame(rows)
    out.attrs["dollar_share_persisting"] = float(kept.sum() / best[has_next].sum())
    return out


# ---------------------------------------------------------------- 7: real-time (out-of-sample) filter

def realtime_inputs(e: pd.DataFrame, stats: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Each episode's Polymarket half-spread and resolution-risk haircut, using only data from before the
    episode's month: the pair's latest earlier pair-month spread (else its category's median over earlier
    pair-months), and the haircut re-estimated from pairs whose last overlapping minute came earlier."""
    month = e.start.dt.strftime("%Y-%m")
    spreads = pd.read_csv(RESULTS / "pm_spreads.csv")
    spreads = spreads[spreads.n_fills >= 20].sort_values("month")
    score = e.pair_id.map(stats.set_index("pair_id").rubric_score)
    last = pd.to_datetime(stats.last_ts, utc=True).dt.strftime("%Y-%m")
    h, pi = pd.Series(np.nan, index=e.index), pd.Series(np.nan, index=e.index)
    for m in sorted(month.unique()):
        idx = month == m
        before = spreads[spreads.month < m]
        if not before.empty:
            latest = before.groupby("pair_id").pm_half_spread.last()
            by_cat = before.groupby("category").pm_half_spread.median()
            h[idx] = e.pair_id[idx].map(latest).fillna(e.category[idx].map(by_cat)).fillna(before.pm_half_spread.median())
        closed = stats[(last < m) & stats.kalshi_result.notna() & stats.pm_result.notna()]
        if len(closed) >= 50:
            pooled = (closed.divergent_resolution.astype(bool).sum() + 0.5) / (len(closed) + 1)
            pi[idx] = score[idx].map(divergence_rates(closed)).fillna(pooled)
    return h, pi


def realtime_filter(eps: pd.DataFrame, stats: pd.DataFrame) -> pd.DataFrame:
    """The 'only when expected edge > 0' rule with in-sample inputs versus inputs known at the time."""
    e = eps[eps.liquid & eps.payoff.notna()].copy()
    h, pi = realtime_inputs(e, stats)
    ok = h.notna() & pi.notna()
    e, h, pi = e[ok], h[ok], pi[ok]
    rt = derive(e, Scenario(), pm_h_scale=(h / e.pm_h).where(e.pm_h > 0, 1.0), haircut_scale=(pi / e.pi_r).where(e.pi_r > 0, 1.0))
    rows = []
    for label, decision in [("in-sample inputs", e.net_exante), ("inputs known at the time", rt.net_exante)]:
        s = strategies(e.assign(net_exante=decision))
        for col, rule in [("pnl_filtered", "only when expected edge > 0"), ("pnl_bankroll", "same, with a $10k bankroll")]:
            cum = s[col].cumsum().to_numpy()
            traded = s[col] != 0
            rows.append({"inputs": label, "rule": rule, "trades": int(traded.sum()), "total_$": round(float(cum[-1]), 0),
                         "worst_drawdown_$": round(float((cum - np.maximum.accumulate(cum)).min()), 0)})
    out = pd.DataFrame(rows)
    out.attrs["window"] = (e.start.min(), e.start.max(), len(e), int(len(eps[eps.liquid & eps.payoff.notna()])))
    out.attrs["agree_pct"] = round(100 * float(((e.net_exante > 0) == (rt.net_exante > 0)).mean()), 1)
    return out


# ---------------------------------------------------------------- figures

def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIGS / name, dpi=200)
    plt.close(fig)


def fig_hour_of_week(how: dict) -> pd.DataFrame:
    gap = 100 * how["gap"] / np.maximum(how["n"], 1)
    grid = gap.reshape(7, 24)
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    im = ax.imshow(grid, aspect="auto", cmap=BLUES, vmin=np.percentile(grid, 2), vmax=np.percentile(grid, 98))
    ax.set_yticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
    ax.set_xlabel("hour (US Eastern)")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, pad=0.02)
    cb.set_label("mean |mid gap| (¢)", color=INK2)
    ax.set_title(f"Time of day barely matters: every hour is {grid.min():.2f}–{grid.max():.2f}¢")
    save(fig, "fig11_hour_of_week.png")
    return pd.DataFrame({"weekday": np.repeat(range(7), 24), "hour_et": np.tile(range(24), 7), "mean_abs_gap_c": gap,
                         "kalshi_spread_c": 100 * how["spread"] / np.maximum(how["n"], 1), "minutes": how["n"]})


def fig_lead_lag(lead: pd.DataFrame, close: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.8), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    cols = [f"L{L}" for L in LAGS]
    curves = lead.groupby("group")[cols].mean().reindex([g for g in GROUPS if g in set(lead.group)])
    for g, row in curves.iterrows():
        ax.plot(LAGS, row.to_numpy(), marker="o", markersize=3.5, color=GROUP_COLORS[g], label=g, linewidth=1.8)
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.set_xlabel("lag L (minutes): Kalshi move at t vs Polymarket at t + L")
    ax.set_ylabel("mean correlation across pairs")
    ax.set_title("Price moves line up within a minute")
    ax.legend(fontsize=7.5, loc="center right")
    ax.annotate("← Polymarket moves first", (0.02, 0.95), xycoords="axes fraction", va="top", fontsize=7.5, color=INK2)
    ax.annotate("Kalshi moves first →", (0.98, 0.95), xycoords="axes fraction", ha="right", va="top", fontsize=7.5, color=INK2)

    ax = axes[1]
    c = close.groupby("group")[["kalshi", "polymarket", "events"]].sum().reindex([g for g in GROUPS if g in set(close.group)])
    share_k = c.kalshi / (c.kalshi + c.polymarket)
    y = np.arange(len(c))
    ax.barh(y, 100 * share_k, color="#2a78d6", height=0.6, label="Kalshi moved")
    ax.barh(y, 100 * (1 - share_k), left=100 * share_k, color="#eda100", height=0.6, label="Polymarket moved")
    for i, v in enumerate(share_k):
        ax.annotate(f"{100 * v:.0f}%", (100 * v / 2, i), ha="center", va="center", fontsize=8, color="white")
    ax.set_yticks(y, c.index)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of the closing move (%)")
    ax.set_title("When a 2¢ gap closes")
    ax.grid(axis="y", visible=False)
    ax.legend(fontsize=7.5, loc="lower center", bbox_to_anchor=(0.5, -0.42), ncols=2)
    save(fig, "fig12_lead_lag.png")
    asym = (curves[[f"L{L}" for L in range(1, 6)]].sum(axis=1) - curves[[f"L{-L}" for L in range(1, 6)]].sum(axis=1)).rename("kalshi_leads_minus_pm_leads")
    summary = pd.DataFrame({"pairs": lead.groupby("group").size(), "corr_lag0": curves["L0"], "asymmetry_1to5": asym})
    closing = pd.DataFrame({"closing_events": c.events.astype(int), "kalshi_share": share_k})
    return summary.reset_index(), closing.reset_index()


def fig_half_life(hl: pd.DataFrame) -> pd.DataFrame:
    h = hl.dropna(subset=["half_life_min"])
    groups = [g for g in GROUPS if g in set(h.group)]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.8))
    ax = axes[0]
    rng = np.random.default_rng(1)
    for i, g in enumerate(groups):
        v = h[h.group == g].half_life_min
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(v)), v, s=12, color=GROUP_COLORS[g], alpha=0.75, edgecolor=SURFACE, linewidth=0.5)
        ax.plot([i - 0.28, i + 0.28], [v.median()] * 2, color=INK, linewidth=2)
        ax.annotate(f"{v.median():.0f}", (i + 0.3, v.median()), va="center", fontsize=8, color=INK2)
    ax.set_yscale("log")
    ax.set_xticks(range(len(groups)), [g.replace("election 20", "elec. '") for g in groups], fontsize=8)
    ax.set_ylabel("half-life of the gap (minutes, log)")
    ax.set_title("How long a gap takes to halve")
    ax = axes[1]
    for g in groups:
        d = h[h.group == g]
        ax.scatter(d.pm_volume_usd, d.half_life_min, s=12, color=GROUP_COLORS[g], alpha=0.75, label=g, edgecolor=SURFACE, linewidth=0.5)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Polymarket volume ($, log)")
    rho = h.half_life_min.rank().corr(np.log(h.pm_volume_usd).rank())
    ax.set_title(f"No link to volume (ρ = {rho:.2f})")
    ax.legend(fontsize=7, loc="upper right")
    save(fig, "fig13_half_life.png")
    rho = h.half_life_min.rank().corr(np.log(h.pm_volume_usd).rank())
    t = h.groupby("group").half_life_min.agg(["size", "median", lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)])
    t.columns = ["pairs", "median_min", "p25_min", "p75_min"]
    t.attrs["rho_volume"] = rho
    return t.reset_index()


def fig_calendar(days: pd.DataFrame, pairs: pd.DataFrame) -> None:
    fam = dict(zip(pairs.pair_id, pairs.family))
    d = days[days.liquid & days.norm_gap.notna()].copy()
    d["family"] = d.pair_id.map(fam)
    d["week"] = pd.to_datetime(d.day, utc=True).dt.tz_localize(None).dt.to_period("W").dt.start_time
    order = ["fed_decision", "cpi", "shutdown", "chamber_control", "senate_race", "governor_race", "pres_winner_2024", "pres_state_2024", "popvote_2024"]
    w = d.groupby(["family", "week"]).apply(lambda g: np.average(g.norm_gap, weights=g.minutes), include_groups=False).unstack("week")
    w = w.reindex([f for f in order if f in w.index])
    weeks = pd.date_range(w.columns.min(), w.columns.max(), freq="7D")
    w = w.reindex(columns=weeks)
    fig, ax = plt.subplots(figsize=(7.4, 3.9))
    x = mdates.date2num(weeks)
    vmax = np.nanpercentile(100 * w.to_numpy(), 97)
    im = ax.pcolormesh(np.r_[x, x[-1] + 7], np.arange(len(w) + 1), 100 * w.to_numpy(), cmap=BLUES, vmin=0, vmax=vmax, shading="flat")
    ax.set_yticks(np.arange(len(w)) + 0.5, [f.replace("_", " ") for f in w.index], fontsize=8)
    ax.invert_yaxis()
    ax.xaxis_date()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.grid(False)
    marks = [("2024-10-03", "Kalshi lists elections", "right"), ("2024-11-05", "2024 election", "left"),
             ("2026-03-30", "Polymarket fees", "right"), ("2026-11-03", "2026 midterms", "right")]
    for date, label, ha in marks:
        xv = mdates.date2num(pd.Timestamp(date))
        ax.axvline(xv, color=INK, linewidth=0.8, linestyle=(0, (3, 2)))
        nudge = {"right": -2, "left": 2, "center": 0}[ha]
        ax.annotate(label, (xv, -0.15), xytext=(nudge, 0), textcoords="offset points", ha=ha, va="bottom",
                    fontsize=7, color=INK2, annotation_clip=False)
    cb = fig.colorbar(im, ax=ax, pad=0.02)
    cb.set_label("normalized gap ×100 (weekly)", color=INK2)
    ax.set_title("Where and when the gaps were", pad=26)
    save(fig, "fig14_calendar.png")


def fig_book(b: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.8))
    ax = axes[0]
    rows = []
    for c in CATEGORIES:
        d = b[b.category == c]
        if d.empty:
            continue
        share = [100 * (d[f"q{q}"] > 0).mean() for q in Q_GRID]
        ax.plot(Q_GRID, share, marker="o", markersize=3.5, color=COLORS[c], label=c)
        rows += [{"category": c, "contracts": q, "share_profitable_pct": s, "snapshots": len(d)} for q, s in zip(Q_GRID, share)]
    ax.set_xscale("log")
    ax.set_xlabel("trade size (contracts, log)")
    ax.set_ylabel("pair-snapshots profitable after fees (%)")
    ax.set_title("Profit disappears with size")
    ax.legend(fontsize=7.5)
    ax = axes[1]
    qs = [f"q{q}" for q in Q_GRID]
    best = b[qs].max(axis=1).clip(lower=0).fillna(0)
    t = b.assign(best=best).groupby("ts").best.sum()
    t.index = pd.to_datetime(t.index, utc=True).tz_convert(ET).tz_localize(None)
    ax.fill_between(t.index, t.values, color="#2a78d6", alpha=0.25, linewidth=0)
    ax.plot(t.index, t.values, color="#2a78d6", linewidth=1)
    ev = pd.Timestamp("2026-11-03 19:00")
    ax.axvline(ev, color=INK, linewidth=0.8, linestyle=(0, (3, 2)))
    ax.annotate("polls close", (ev, ax.get_ylim()[1] * 0.92), xytext=(4, 0), textcoords="offset points", fontsize=8, color=INK2)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.set_ylabel("profit on the table after fees ($)")
    ax.set_title("All pairs, each recorder snapshot")
    fig.autofmt_xdate()
    save(fig, "fig15_book_capacity.png")
    peak = b.assign(best=best).sort_values("best", ascending=False).head(10)[["ts", "kalshi_id", "category", "top_gap", "best"]]
    return pd.DataFrame(rows), peak


def fig_strategies(e: pd.DataFrame) -> pd.DataFrame:
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    t = pd.to_datetime(e.start, utc=True).dt.tz_localize(None)
    lines = [("pnl_all", "trade every gap", "#8a8984"), ("pnl_filtered", "only when expected edge > 0", "#2a78d6"),
             ("pnl_bankroll", "same, with a $10k bankroll", "#d6455d")]
    summary = []
    for col, label, color in lines:
        cum = e[col].cumsum().to_numpy()
        ax.plot(t, cum, color=color, label=label, linewidth=1.8)
        ax.annotate(f"${cum[-1]:,.0f}", (t.iloc[-1], cum[-1]), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
        summary.append({"strategy": label, "trades": int((e[col] != 0).sum()), "total_$": round(float(cum[-1]), 0),
                        "worst_drawdown_$": round(float((cum - np.maximum.accumulate(cum)).min()), 0)})
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_ylabel("cumulative realized net P&L ($)")
    ax.set_title("Filtering on expected edge helps, but the totals stay small")
    ax.legend(fontsize=8, loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    save(fig, "fig16_strategies.png")
    return pd.DataFrame(summary)


def fig_final_day(last: dict) -> pd.DataFrame:
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    hours = (np.arange(145) * 10 + 5) / 60
    rows = []
    for g in GROUPS:
        s, n = last[g]
        if n.sum() == 0:
            continue
        v = 100 * s / np.where(n > 0, n, np.nan)
        v = pd.Series(v).rolling(3, center=True, min_periods=1).mean().to_numpy()  # 30-minute smoothing
        ax.plot(hours, np.minimum(v, 40), color=GROUP_COLORS[g], label=g)
        if np.nanmax(v) > 40:
            i = int(np.nanargmax(v))
            ax.annotate(f"{g}: up to {np.nanmax(v):.0f} (off scale)", (hours[i], 40), xytext=(-8, -4), textcoords="offset points",
                        ha="right", va="top", fontsize=7.5, color=INK2)
        rows.append({"group": g, "24h_out": round(float(np.nanmean(v[-18:])), 2), "last_hour": round(float(np.nanmean(v[:6])), 2)})
    ax.invert_xaxis()
    ax.set_ylim(0, 42)
    ax.set_xlabel("hours before resolution")
    ax.set_ylabel("normalized gap ×100")
    ax.set_title("Gaps widen in the final hours, as results arrive")
    ax.legend(fontsize=8)
    save(fig, "fig17_final_day.png")
    return pd.DataFrame(rows)


def main() -> None:
    style()
    plt.rcParams.update({"figure.facecolor": SURFACE})
    stats = pd.read_csv(RESULTS / "pair_stats.csv")
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    days = pd.read_csv(RESULTS / "pair_days.csv")
    fee_cfg = pd.read_csv(ROOT / "data" / "pm_fee_config.csv").set_index("pm_market_id")

    # Redraw Milestone 1's figures 1–5 (figure 1's title no longer runs off the edge).
    eps0 = pd.read_csv(RESULTS / "episodes.csv")
    days_dt = days.assign(day=pd.to_datetime(days.day, utc=True))
    hist = dict(np.load(RESULTS / "gap_hist.npz"))
    make_figures(stats[stats.liquid], days_dt[days_dt.liquid], eps0[eps0.liquid], hist)
    style()

    sel = stats[stats.liquid & (stats.label == "equivalent")]
    p = panel_pass(sel)
    how = fig_hour_of_week(p["how"])
    lead, closing = fig_lead_lag(p["lead"], p["close"])
    hl = fig_half_life(p["hl"])
    fig_calendar(days, pairs)
    final = fig_final_day(p["last"])

    books = book_pass(pairs, fee_cfg)
    books.to_csv(RESULTS / "explore_books.csv", index=False)
    book_share, peak = fig_book(books)
    pers = persistence(books)
    late = book_pass(pairs, fee_cfg, days=(next_day(BOOKS_TO), "9999-12-31"))
    late_share = pd.DataFrame([{"category": c, "contracts": q, "snapshots": len(d), "share_profitable_pct": round(100 * float((d[f"q{q}"] > 0).mean()), 2)}
                               for c, d in late.groupby("category") for q in (1, 100, 1000, 10000)]) if len(late) else pd.DataFrame()

    eps = pd.read_csv(RESULTS / "net_episodes.csv", parse_dates=["start"])
    strat = fig_strategies(strategies(eps))
    rt = realtime_filter(eps, stats)

    for name, df in [("hour_of_week", how), ("lead_lag", lead), ("closing", closing), ("half_life", hl),
                     ("final_day", final), ("book_capacity", book_share), ("strategies", strat),
                     ("book_persistence", pers), ("books_after_window", late_share), ("realtime_filter", rt)]:
        df.to_csv(RESULTS / f"explore_{name}.csv", index=False)

    us_day = how[(how.weekday < 5) & how.hour_et.between(9, 16)]
    night = how[how.hour_et.between(0, 5)]
    weekend = how[how.weekday >= 5]
    wavg = lambda d, c: float(np.average(d[c], weights=d.minutes))  # noqa: E731
    lines = [
        "# Exploratory analyses (not pre-registered)",
        "",
        "Generated by `scripts/explore.py`. Liquid equivalent pairs. These go beyond the pre-registered tests in "
        "[final_tables.md](final_tables.md) and should be read as descriptive.",
        "",
        "## Hour of week",
        "",
        f"Mean |mid gap|: {wavg(us_day, 'mean_abs_gap_c'):.2f}¢ in US trading hours (weekdays 09:00–16:59 ET), "
        f"{wavg(night, 'mean_abs_gap_c'):.2f}¢ overnight (00:00–05:59 ET), {wavg(weekend, 'mean_abs_gap_c'):.2f}¢ at weekends. "
        f"Kalshi's own bid–ask spread over the same windows: {wavg(us_day, 'kalshi_spread_c'):.2f}¢, "
        f"{wavg(night, 'kalshi_spread_c'):.2f}¢, {wavg(weekend, 'kalshi_spread_c'):.2f}¢.",
        "",
        "## Lead–lag and who closes gaps",
        "",
        "Correlation of 1-minute mid changes; asymmetry = sum of correlations at lags +1..+5 (Kalshi leads) minus lags −1..−5 "
        "(Polymarket leads).",
        "",
        md(lead.round(3)),
        "",
        "When a gap of at least 2¢ closes to 0.5¢ or less within 30 minutes, the share of the closing move made by Kalshi's price:",
        "",
        md(closing.round(3)),
        "",
        "## Gap half-life",
        "",
        f"AR(1) on each pair's demeaned 1-minute gap. Spearman correlation of half-life with log Polymarket volume: "
        f"{hl.attrs.get('rho_volume', np.nan):.2f}.",
        "",
        md(hl.round(1)),
        "",
        "## Final 24 hours",
        "",
        md(final),
        "",
        f"## Order-book capacity (recorded books, 2026-10-28 to {BOOKS_TO})",
        "",
        f"{len(books):,} pair-snapshots of equivalent pairs (every second recorder file). Profit after both venues' taker fees, "
        "walking up to 10 levels of each book; lock-up and resolution risk not charged. Share of snapshots with positive profit "
        "at each size:",
        "",
        md(book_share.pivot(index="contracts", columns="category", values="share_profitable_pct").round(2).reset_index()),
        "",
        "Largest single opportunities (profit at the best size, $):",
        "",
        md(peak.round(3)),
        "",
        f"**Do the crosses survive the fetch offset?** The two venues' books were fetched a few seconds apart. Of the snapshots "
        f"profitable at a given size, this share is still profitable at that size in the pair's next snapshot, about 45 s later. "
        f"Measured in dollars at the best size, {100 * pers.attrs['dollar_share_persisting']:.0f}% of the profit persists.",
        "",
        md(pers),
        "",
        f"**After the window.** The same pass over snapshots after {BOOKS_TO}, once the elections had closed "
        f"(every second file, {len(late):,} pair-snapshots of the equivalent pairs still open):",
        "",
        md(late_share) if len(late_share) else "No snapshots after the window.",
        "",
        "## Strategy equity curves",
        "",
        "Each episode trades min(100, 10% of the smaller venue's episode volume) contracts and holds to settlement. The bankroll "
        "version also requires the cash for both legs, which stays locked until the later venue settles. The filter uses the "
        "engine's expected net edge, whose resolution-risk haircut is estimated in-sample.",
        "",
        md(strat),
        "",
        "## Real-time filter (out of sample)",
        "",
        f"The filter above uses inputs estimated on the whole sample. Here each episode's Polymarket half-spread and resolution-risk "
        f"haircut use only data from before the episode's month: the pair's latest earlier spread estimate, and the haircut from pairs "
        f"that had already closed (at least 50). That covers {rt.attrs['window'][2]:,} of {rt.attrs['window'][3]:,} closed liquid episodes, "
        f"from {rt.attrs['window'][0]:%Y-%m-%d}. The two versions make the same trade decision on {rt.attrs['agree_pct']}% of them. "
        "Realized P&L uses the full-sample spread estimate in both rows.",
        "",
        md(rt),
        "",
    ]
    OUT.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
