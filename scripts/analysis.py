"""Milestone 2 results: formal H1–H3 tests, net P&L, sensitivity, break-even gaps, gap decomposition.

    uv run python scripts/netpnl.py     # first
    uv run python scripts/analysis.py

Reads data/results/{net_episodes,h1_minutes,pair_stats,pair_days}.csv and h1_ratio_hist.npz.
Writes docs/results/final_tables.md, data/results/sensitivity.csv and docs/figures/fig6–fig10.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats as st

from backtest import CATEGORIES, COLORS, GRID, INK, INK2, style
from kpgap.netpnl import RAMPS, Scenario, derive, kalshi_fee, latency_ratio, pm_fee

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
OUT = ROOT / "docs" / "results" / "final_tables.md"
FIGS = ROOT / "docs" / "figures"
RNG = np.random.default_rng(11)
DRAWS = 2000
CONTRACTS = Scenario().contracts
# Component colors for the decomposition: one sequential-free categorical set, fixed order.
PARTS = [("spread", "spread crossing", "#8a8984"), ("fees", "fees", "#2a78d6"), ("carry_net", "lock-up", "#eda100"),
         ("latency", "latency (5 s)", "#7c5cd6"), ("risk", "resolution risk", "#d6455d")]


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def cents(x: float, d: int = 2) -> str:
    return f"{100 * x:.{d}f}"


def md(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False)


def pair_boot(df: pd.DataFrame, stat, draws: int = DRAWS) -> tuple[float, float]:
    groups = [g for _, g in df.groupby("pair_id")]
    vals = [stat(pd.concat([groups[i] for i in RNG.integers(0, len(groups), len(groups))])) for _ in range(draws)]
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


# ---------------------------------------------------------------- H1

def h1(eps: pd.DataFrame) -> list[str]:
    m = pd.read_csv(RESULTS / "h1_minutes.csv")
    hist = np.load(RESULTS / "h1_ratio_hist.npz")
    bins = hist["bins"]

    def share(d: pd.DataFrame) -> float:
        return d.le_cost.sum() / d.gap_minutes.sum()

    def hist_median(h: np.ndarray) -> float:
        c = np.cumsum(h) / h.sum()
        i = int(np.searchsorted(c, 0.5))
        return float(bins[i]) if i < len(bins) - 1 else np.inf

    def boot_counts(d: pd.DataFrame) -> tuple[float, float]:
        k, n = d.le_cost.to_numpy(), d.gap_minutes.to_numpy()
        idx = RNG.integers(0, len(d), (DRAWS, len(d)))
        v = k[idx].sum(1) / n[idx].sum(1)
        return tuple(np.percentile(v, [2.5, 97.5]))

    samples = [("liquid, equivalent (main)", m[m.liquid & (m.label == "equivalent")]),
               ("liquid, all labels", m[m.liquid]), ("all pairs", m)]
    rows = []
    for name, d in samples:
        lo, hi = boot_counts(d)
        rows.append({"sample": name, "pairs": len(d), "gap-minutes": int(d.gap_minutes.sum()),
                     "share with g_exec ≤ c": pct(share(d)), "95% CI": f"[{pct(lo)}, {pct(hi)}]",
                     "verdict": "supported" if lo > 0.5 else ("rejected" if hi < 0.5 else "inconclusive")})
    main = m[m.liquid & (m.label == "equivalent")]
    cat_rows = [{"category": c, "pairs": len(g), "gap-minutes": int(g.gap_minutes.sum()), "share ≤ c": pct(share(g)),
                 "mean c (¢)": cents(np.average(g.mean_cost, weights=g.gap_minutes))} for c, g in main.groupby("category")]

    le = eps[eps.liquid & (eps.label == "equivalent")]
    ep_share = (le.gap_median <= le.cost_h1).mean()
    med_ratio = hist_median(hist["liquid_equivalent"])

    # Falsification check: does net profit survive execution delay?
    delay_rows = []
    for name, col_x, col_r in [("at the signal minute", "net_exante", "net_realized")] + [
        (f"{d} min later", f"net_exante_{d}m", f"net_realized_{d}m") for d in (1, 5, 15)
    ]:
        d = le[le[col_x].notna()] if col_x != "net_exante" else le
        delay_rows.append({"entry": name, "episodes": len(d), "expected net (¢)": cents(d[col_x].mean(), 3),
                           "share expected net > 0": pct((d[col_x] > 0).mean()),
                           "realized net (¢), closed pairs": cents(d[col_r].mean(), 3)})
    return [
        "## H1: most gross gaps fall below all-in costs",
        "",
        "Pre-registered measure: the share of gap-minutes (executable gap ≥ 1¢) where the executable gap is no larger "
        "than the all-in cost `c` of trading at that minute. `c` is Kalshi's taker fee for a 100-contract order, "
        "Polymarket's fee for that market and date, and lock-up net of interest offsets, plus ramps. Latency and resolution "
        "risk are not in `c`; they enter the decomposition below. "
        "The 95% CI comes from a bootstrap over pairs with 2,000 draws.",
        "",
        md(pd.DataFrame(rows)),
        "",
        f"Secondary checks: the median of `g_exec / c` over gap-minutes is **{med_ratio:.2f}** (pre-registered: below 1), and "
        f"**{pct(ep_share)}** of episodes have a median gap at or below their entry cost.",
        "",
        "By category (main sample):",
        "",
        md(pd.DataFrame(cat_rows)),
        "",
        "Falsification check: expected and realized net profit per contract when the same trade is entered late "
        "(liquid equivalent pairs). Expected net includes the resolution-risk haircut in every row; the signal-minute row also "
        "charges the 5-second latency penalty, while the delayed rows use the prices actually observed at that minute.",
        "",
        md(pd.DataFrame(delay_rows)),
        "",
    ]


# ---------------------------------------------------------------- H2

def cluster_ols(formula: str, data: pd.DataFrame, weights: np.ndarray | None = None):
    model = smf.wls(formula, data, weights=weights) if weights is not None else smf.ols(formula, data)
    return model.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(data.pair_id)[0]})


def h2(eps: pd.DataFrame, stats: pd.DataFrame) -> list[str]:
    p = eps[eps.liquid & eps.persistent].copy()
    pair = p.groupby("pair_id").apply(lambda g: np.average(g.gap_mid_mean, weights=g.minutes), include_groups=False).rename("pgap")
    pair = pair.to_frame().join(stats.set_index("pair_id")[["rubric_score", "category", "label"]])
    rho, pval = st.spearmanr(pair.rubric_score, pair.pgap, alternative="greater")
    by_r = pair.groupby("rubric_score").pgap.agg(["size", "median", "mean"])
    ratio = by_r.loc[by_r.index >= 2, "mean"].mean() / by_r.loc[0, "mean"] if 0 in by_r.index else np.nan

    vol = stats.set_index("pair_id")[["kalshi_volume", "pm_volume_usd"]]
    p = p.join(vol, on="pair_id")
    p["log_dtr"] = np.log1p(p.days_to_settle.clip(lower=0))
    p["pq"] = p.k_mid * (1 - p.k_mid)
    p["log_vk"], p["log_vp"] = np.log1p(p.kalshi_volume), np.log1p(p.pm_volume_usd)
    p["gap_c"] = 100 * p.gap_mid_median
    fit = cluster_ols("gap_c ~ rubric_score + log_dtr + pq + log_vk + log_vp + C(category)", p)
    b, se = fit.params["rubric_score"], fit.bse["rubric_score"]
    p_one = st.norm.sf(b / se)
    fit_lab = cluster_ols("gap_c ~ rubric_score + C(label) + log_dtr + pq + log_vk + log_vp + C(category)", p)
    strong = pval < 0.05 and b > 0 and p_one < 0.05
    verdict = ("supported" if strong and ratio >= 1.5 else "supported on significance, below the 1.5× size threshold" if strong
               else "weakly supported (correlation only)" if pval < 0.05
               else "not supported under the pre-registered rule (only the episode regression is significant)" if p_one < 0.05 and b > 0
               else "not supported")
    within = []
    for c, g in pair.groupby("category"):
        if g.rubric_score.nunique() > 1:
            r_, p_ = st.spearmanr(g.rubric_score, g.pgap, alternative="greater")
            within.append({"category": c, "pairs": len(g), "Spearman ρ": f"{r_:.2f}", "one-sided p": f"{p_:.3f}"})
    return [
        "## H2: persistent gaps are larger where resolution can diverge",
        "",
        f"Pair level ({len(pair)} liquid pairs with persistent episodes): Spearman ρ between R and the time-weighted mean "
        f"|mid gap| over persistent episodes is **{rho:.2f}** (one-sided p = {pval:.3f}). The mean persistent gap at R ≥ 2 "
        f"is **{ratio:.2f}×** that at R = 0 (pre-registered threshold 1.5×).",
        "",
        md(pd.DataFrame({"R": by_r.index, "pairs": by_r["size"].to_numpy(), "median (¢)": (100 * by_r["median"]).round(2).to_numpy(),
                         "mean (¢)": (100 * by_r["mean"]).round(2).to_numpy()})),
        "",
        f"Episode level ({len(p):,} persistent episodes, standard errors clustered by pair): the median |mid gap| in cents on R, "
        "with log days to settlement, P(1−P), log volume on each venue and category fixed effects.",
        "",
        md(pd.DataFrame([{"specification": "pre-registered", "coef. on R (¢ per point)": f"{b:.3f}", "s.e.": f"{se:.3f}",
                          "one-sided p": f"{p_one:.3f}", "N": int(fit.nobs), "pairs": p.pair_id.nunique()},
                         {"specification": "plus label dummies", "coef. on R (¢ per point)": f"{fit_lab.params['rubric_score']:.3f}",
                          "s.e.": f"{fit_lab.bse['rubric_score']:.3f}", "one-sided p": f"{st.norm.sf(fit_lab.params['rubric_score'] / fit_lab.bse['rubric_score']):.3f}",
                          "N": int(fit_lab.nobs), "pairs": p.pair_id.nunique()}])),
        "",
        f"Verdict: **H2 {verdict}.**",
        "",
        "Within-category correlations (R varies mostly across categories, so these are the cleaner contrasts):",
        "",
        md(pd.DataFrame(within)) if within else "none",
        "",
    ]


# ---------------------------------------------------------------- H3

def h3() -> list[str]:
    d = pd.read_csv(RESULTS / "pair_days.csv")
    d = d[d.liquid & d.norm_gap.notna() & (d.minutes > 0)].copy()
    d["day"] = pd.to_datetime(d.day, utc=True)
    d["month"] = (d.day.dt.year - 2024) * 12 + d.day.dt.month - 1
    d["dtr"] = pd.cut(d.days_to_resolution, [-np.inf, 1, 7, 30, np.inf], labels=["lt1", "d1_7", "d7_30", "gt30"])
    d["y"] = 100 * d.norm_gap
    d["cycle"] = d.pair_id.str.extract(r"-(?:20)?(\d\d)-", expand=False)

    def trend(g: pd.DataFrame, cat_fe: bool) -> tuple[float, float, int]:
        f = "y ~ month + C(dtr)" + (" + C(category)" if cat_fe else "")
        fit = cluster_ols(f, g, weights=g.minutes.to_numpy(float))
        return fit.params["month"], fit.bse["month"], g.pair_id.nunique()

    def near(g: pd.DataFrame) -> tuple[float, float, int]:
        fit = cluster_ols("y ~ C(dtr, Treatment('gt30')) + C(pair_id)", g, weights=g.minutes.to_numpy(float))
        k = "C(dtr, Treatment('gt30'))[T.lt1]"
        return (-fit.params[k], fit.bse[k], g.pair_id.nunique()) if k in fit.params else (np.nan, np.nan, g.pair_id.nunique())

    rows = []
    samples = [("all", d, True)] + [(c, g, False) for c, g in d.groupby("category")] + [
        (f"election, 20{y}", d[(d.category == "election") & (d.cycle == y)], False) for y in ("24", "26")]
    for name, g, fe in samples:
        if g.month.nunique() < 3:
            continue
        b, se, n = trend(g, fe)
        nb, nse, _ = near(g) if g.dtr.nunique() > 1 else (np.nan, np.nan, n)
        rows.append({"sample": name, "pairs": n, "calendar slope (×100/month)": f"{b:+.3f}", "one-sided p (slope < 0)": f"{st.norm.cdf(b / se):.3f}",
                     ">30d minus <1d (×100)": "" if np.isnan(nb) else f"{nb:+.2f}",
                     "one-sided p (shrinks)": "" if np.isnan(nb) else f"{st.norm.sf(nb / nse):.3f}"})
    r = pd.DataFrame(rows)
    a = r.iloc[0]
    slope_ok = float(a["one-sided p (slope < 0)"]) < 0.05 and a["calendar slope (×100/month)"].startswith("-")
    near_ok = float(a["one-sided p (shrinks)"]) < 0.05 and not a[">30d minus <1d (×100)"].startswith("-")
    verdict = "supported" if slope_ok and near_ok else "partly supported" if slope_ok or near_ok else "not supported"
    return [
        "## H3: gaps shrink over calendar time and near resolution",
        "",
        "Dependent variable: the pair-day mean of the normalized gap |mid gap|/√(P(1−P)), ×100, weighted by minutes, liquid pairs. "
        "Calendar trend: WLS on months since 2024-01 with time-to-resolution bucket dummies (and category dummies in the pooled row). "
        "Near-resolution effect: pair fixed effects and bucket dummies; the column reports the >30-day bucket minus the <1-day bucket "
        "(positive means gaps shrink toward resolution). Standard errors are clustered by pair.",
        "",
        md(r),
        "",
        f"Verdict (pooled row, both criteria pre-registered): **H3 {verdict}.** "
        f"Calendar slope criterion {'met' if slope_ok else 'not met'}; near-resolution criterion {'met' if near_ok else 'not met'}.",
        "",
    ]


# ---------------------------------------------------------------- regulatory and market-structure dates

EVENTS = [("2026-03-30", "Polymarket Fee Structure V2 (taker fees on new markets)"),
          ("2026-04-08", "Polymarket US lists Fed and CPI markets"),
          ("2026-04-28", "Polymarket CLOB V2 / pUSD cutover")]


def events() -> list[str]:
    """Level shift in the normalized gap around each date: pair-days within ±21 days, pair fixed effects,
    days-to-resolution bucket dummies, standard errors clustered by pair."""
    d = pd.read_csv(RESULTS / "pair_days.csv")
    d = d[d.liquid & d.norm_gap.notna() & (d.minutes > 0)].copy()
    d["day"] = pd.to_datetime(d.day, utc=True)
    d["dtr"] = pd.cut(d.days_to_resolution, [-np.inf, 1, 7, 30, np.inf], labels=["lt1", "d1_7", "d7_30", "gt30"])
    d["y"] = 100 * d.norm_gap
    rows = []
    for date, label in EVENTS:
        t = pd.Timestamp(date, tz="UTC")
        for name, sub in [("Fed and CPI", d[d.category.isin(["fed", "cpi"])]), ("all categories", d)]:
            w = sub[(sub.day >= t - pd.Timedelta(days=21)) & (sub.day < t + pd.Timedelta(days=21))].copy()
            w["post"] = (w.day >= t).astype(float)
            both = w.groupby("pair_id").post.agg(["min", "max"])
            w = w[w.pair_id.isin(both[(both["min"] == 0) & (both["max"] == 1)].index)]
            if w.pair_id.nunique() < 5:
                continue
            fit = cluster_ols("y ~ post + C(dtr) + C(pair_id)", w, weights=w.minutes.to_numpy(float))
            b, se = fit.params["post"], fit.bse["post"]
            rows.append({"date": date, "event": label, "sample": name, "pairs": w.pair_id.nunique(),
                         "shift in normalized gap (×100)": f"{b:+.2f}", "s.e.": f"{se:.2f}", "two-sided p": f"{2 * st.norm.sf(abs(b / se)):.3f}"})
    return [
        "## Gap shifts around market-structure dates",
        "",
        "For each date, pair-days of liquid pairs within 21 days either side, for pairs observed on both sides. "
        "The normalized gap (×100) is regressed on a post-date dummy with pair fixed effects and days-to-resolution "
        "bucket dummies, standard errors clustered by pair. The first two dates are nine days apart, so their windows overlap. "
        "Dates are from [regulatory_timeline.md](../regulatory_timeline.md).",
        "",
        md(pd.DataFrame(rows)) if rows else "No date had enough pairs on both sides.",
        "",
    ]


# ---------------------------------------------------------------- net P&L, decomposition, break-even

def net_tables(e: pd.DataFrame) -> list[str]:
    liq = e[e.liquid]
    e_closed = liq[liq.payoff.notna()]

    def row(name: str, g: pd.DataFrame) -> dict:
        c = g[g.payoff.notna()]
        size = np.minimum(CONTRACTS, g.capacity)
        return {"group": name, "episodes": len(g), "pairs": g.pair_id.nunique(),
                "exec gap (¢)": cents(g.g_exec.mean()), "fees (¢)": cents((g.fee_k + g.fee_p).mean()),
                "lock-up (¢)": cents(g.carry_net.mean()), "latency (¢)": cents(g.latency.mean(), 3), "risk (¢)": cents(g.risk.mean()),
                "break-even (¢)": cents(g.breakeven.mean()), "expected net (¢)": cents(g.net_exante.mean()),
                "share expected net > 0": pct((g.net_exante > 0).mean()),
                "realized gross (¢)": cents(c.gross_realized.mean()), "realized net (¢)": cents(c.net_realized.mean()),
                "share realized net > 0": pct((c.net_realized > 0).mean()),
                "realized net, depth-capped ($)": f"{(size[g.payoff.notna()] * c.net_realized).sum():,.0f}"}

    rows = [row(c, g) for c, g in liq.groupby("category")]
    rows += [row(f"{lab}", g) for lab, g in liq.groupby("label")]
    rows += [row("persistent only", liq[liq.persistent]), row("all liquid", liq)]
    period = liq.assign(period=np.where(pd.to_datetime(liq.start, utc=True) < pd.Timestamp("2026-03-30", tz="UTC"), "before 2026-03-30", "from 2026-03-30"))
    rows += [row(p, g) for p, g in period.groupby("period")]
    rows += [row(f"equivalent, {p}", g) for p, g in period[period.label == "equivalent"].groupby("period")]
    lo = derive(liq[liq.label == "equivalent"], Scenario(pm_legacy_fees=False))
    lo = lo[pd.to_datetime(lo.start, utc=True) >= pd.Timestamp("2026-03-30", tz="UTC")]
    rows += [row("equivalent, from 2026-03-30, older Polymarket markets never charged", lo)]
    el = liq[liq.category == "election"]
    cyc = el.pair_id.str.extract(r"-(?:20)?(\d\d)-", expand=False)
    rows += [row(f"election 20{y}", el[cyc == y]) for y in ("24", "26")]

    # Who wins on realized P&L: pairs with inconsistent resolutions vs the rest.
    stats = pd.read_csv(RESULTS / "pair_stats.csv").set_index("pair_id")
    div = e_closed.pair_id.map(stats.divergent_resolution) == True  # noqa: E712
    div_rows = [{"pairs": "resolved consistently", "episodes": int((~div).sum()), "realized net (¢)": cents(e_closed[~div].net_realized.mean()),
                 "total, 1 contract per episode ($)": f"{e_closed[~div].net_realized.sum():,.0f}"},
                {"pairs": "resolved inconsistently", "episodes": int(div.sum()), "realized net (¢)": cents(e_closed[div].net_realized.mean()),
                 "total, 1 contract per episode ($)": f"{e_closed[div].net_realized.sum():,.0f}"}]
    return [
        "## Net P&L per contract (liquid pairs)",
        "",
        "Each episode buys the pair once, at its first minute, in that minute's better direction, and holds to settlement. "
        "Costs are per contract for a 100-contract order: Kalshi taker fee, Polymarket fee by period, lock-up (T-bill rate on "
        "each leg's cash until that venue settles, net of Kalshi interest and Polymarket holding rewards), ramps, a 5-second "
        "latency penalty and the resolution-risk haircut π_R. *Expected net* = executable gap − break-even. *Realized net* uses "
        "each venue's actual outcome instead of the haircut, so it is reported for closed pairs only. The depth cap trades "
        "min(100, 10% of the smaller venue's volume during the episode) contracts.",
        "",
        md(pd.DataFrame(rows)),
        "",
        "Realized net P&L by whether the pair resolved consistently:",
        "",
        md(pd.DataFrame(div_rows)),
        "",
    ]


def decomposition(e: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    liq = e[e.liquid].copy()
    liq["spread"] = liq.k_half_spread + liq.pm_h
    liq["fees"] = liq.fee_k + liq.fee_p
    liq["residual"] = liq.gap_mid_abs - liq.spread - liq.fees - liq.carry_net - liq.ramps - liq.latency - liq.risk
    rows = []
    groups = [(c, g) for c, g in liq.groupby("category")] + [("all liquid", liq), ("persistent", liq[liq.persistent])]
    for name, g in groups:
        tot = g.gap_mid_abs.mean()
        r = {"group": name, "episodes": len(g), "quoted gap (¢)": cents(tot)}
        for col, label, _ in PARTS:
            r[f"{label} (¢)"] = cents(g[col].mean(), 3 if col == "latency" else 2)
        r["ramps (¢)"] = cents(RAMPS, 3)
        r["unexplained (¢)"] = cents(g.residual.mean())
        r["share with unexplained > 0"] = pct((g.residual > 0).mean())
        rows.append(r)
    dec = pd.DataFrame(rows)
    return [
        "## Gap decomposition at episode entry (liquid pairs)",
        "",
        "The quoted gap |mid_K − mid_P| at each episode's first minute splits into the cost of crossing both spreads, fees, lock-up, "
        "latency, resolution risk and ramps; what is left is *unexplained*. A positive unexplained part is the share of the gap a "
        "trader could keep in expectation. Means over episodes.",
        "",
        md(dec),
        "",
    ], liq


def breakeven(e: pd.DataFrame) -> list[str]:
    liq = e[e.liquid].copy()
    liq["dtr"] = pd.cut(liq.days_to_settle, [-np.inf, 1, 7, 30, np.inf], labels=["<1d", "1–7d", "7–30d", ">30d"])
    t = liq.groupby(["category", "dtr"], observed=True).agg(episodes=("breakeven", "size"), median_breakeven=("breakeven", "median"),
                                                           median_gap=("g_exec", "median"))
    t = t.reset_index()
    t["median break-even (¢)"] = (100 * t.median_breakeven).round(2)
    t["median exec gap (¢)"] = (100 * t.median_gap).round(2)
    return [
        "## Break-even gap",
        "",
        "The executable gap at which the expected net edge is zero: fees + lock-up + ramps + 5-second latency + π_R. "
        "Medians over liquid episodes by category and days to settlement.",
        "",
        md(t[["category", "dtr", "episodes", "median break-even (¢)", "median exec gap (¢)"]].rename(columns={"dtr": "days to settlement"})),
        "",
    ]


# ---------------------------------------------------------------- sensitivity

def sensitivity(raw: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    base = Scenario()
    cases = [
        ("base case", base, {}),
        ("no latency", Scenario(latency_s=0), {}),
        ("2 s latency", Scenario(latency_s=2), {}),
        ("10 s latency", Scenario(latency_s=10), {}),
        ("Polymarket legacy markets never charged", Scenario(pm_legacy_fees=False), {}),
        ("Kalshi leg as maker (maker-fee series)", Scenario(kalshi_maker=True), {}),
        ("10-contract orders", Scenario(contracts=10), {}),
        ("1,000-contract orders", Scenario(contracts=1000), {}),
        ("Polymarket at the midpoint (no spread)", base, {"pm_h_scale": 0.0}),
        ("Polymarket spread ×2", base, {"pm_h_scale": 2.0}),
        ("no risk haircut", base, {"haircut_scale": 0.0}),
        ("risk haircut ×2", base, {"haircut_scale": 2.0}),
        ("risk-free rate +2 pp", base, {"r_shift": 0.02}),
        ("no lock-up cost", base, {"no_carry": True}),
    ]
    rows = []
    liq = raw[raw.liquid]
    for name, sc, kw in cases:
        kw = dict(kw)
        if kw.pop("no_carry", False):
            e = derive(liq.assign(r=0.0, apy_k=0.0, hold_p=0.0), sc, **kw)
        else:
            e = derive(liq, sc, **kw)
        c = e[e.payoff.notna()]
        size = np.minimum(sc.contracts, e.capacity)
        rows.append({"case": name, "mean break-even (¢)": round(100 * e.breakeven.mean(), 2),
                     "share expected net > 0": round(100 * (e.net_exante > 0).mean(), 1),
                     "mean expected net (¢)": round(100 * e.net_exante.mean(), 2),
                     "mean realized net (¢)": round(100 * c.net_realized.mean(), 2),
                     "realized net, depth-capped ($)": round(float((size[e.payoff.notna()] * c.net_realized).sum()), 0)})
    s = pd.DataFrame(rows)
    s.to_csv(RESULTS / "sensitivity.csv", index=False)
    return [
        "## Sensitivity (liquid pairs)",
        "",
        "Each row changes one assumption from the base case and recomputes every episode. Shares are percent of episodes.",
        "",
        md(s),
        "",
    ], s


# ---------------------------------------------------------------- figures

def figures(e: pd.DataFrame, dec_liq: pd.DataFrame, sens: pd.DataFrame) -> None:
    style()
    liq = e[e.liquid]

    # fig6: share of episodes still profitable after each cost layer.
    layers = [("gross", lambda g: g.g_exec), ("− fees", lambda g: g.g_exec - g.fee_k - g.fee_p),
              ("− lock-up", lambda g: g.g_exec - g.fee_k - g.fee_p - g.carry_net - g.ramps),
              ("− latency", lambda g: g.g_exec - g.fee_k - g.fee_p - g.carry_net - g.ramps - g.latency),
              ("− resolution risk", lambda g: g.net_exante)]
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    x = np.arange(len(layers))
    ends = {}
    for c in CATEGORIES:
        g = liq[liq.category == c]
        y = [100 * (f(g) > 0).mean() for _, f in layers]
        ax.plot(x, y, marker="o", markersize=5, color=COLORS[c], label=c)
        ends[c] = y[-1]
    placed = []  # end labels, nudged apart so they don't collide
    for c, v in sorted(ends.items(), key=lambda kv: kv[1]):
        pos = max(v, placed[-1] + 4.5) if placed else v
        placed.append(pos)
        ax.annotate(f"{c} {v:.0f}%", (x[-1], v), xytext=(x[-1] + 0.12, pos), textcoords="data", va="center", color=INK2, fontsize=8.5)
    ax.set_xlim(-0.2, len(layers) - 0.3)
    ax.set_xticks(x, [n for n, _ in layers])
    ax.set_ylim(0, 105)
    ax.set_ylabel("episodes with positive expected edge (%)")
    ax.set_title("Most gaps disappear once costs are charged")
    ax.legend(loc="lower left", ncols=4)
    fig.tight_layout()
    fig.savefig(FIGS / "fig6_cost_layers.png", dpi=200)
    plt.close(fig)

    # fig7: decomposition of the quoted gap at entry, by category.
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    cats = CATEGORIES
    bottom = np.zeros(len(cats))
    for col, label, color in PARTS:
        v = np.array([100 * dec_liq[dec_liq.category == c][col].mean() for c in cats])
        ax.bar(cats, v, bottom=bottom, color=color, label=label, width=0.55, edgecolor="white", linewidth=1)
        bottom += v
    gap = np.array([100 * dec_liq[dec_liq.category == c].gap_mid_abs.mean() for c in cats])
    ax.scatter(cats, gap, marker="D", s=46, color=INK, zorder=5, label="mean quoted gap")
    for i, (gv, cv) in enumerate(zip(gap, bottom)):
        ax.annotate(f"gap {gv:.1f}¢\ncosts {cv:.1f}¢", (i, max(gv, cv)), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8.5, color=INK2)
    ax.set_ylabel("¢ per contract")
    ax.set_ylim(0, max(bottom.max(), gap.max()) * 1.3)
    ax.set_title("What the quoted gap pays for, at episode entry")
    ax.legend(loc="upper left", ncols=3, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIGS / "fig7_gap_decomposition.png", dpi=200)
    plt.close(fig)

    # fig8: break-even gap vs price, by fee regime and holding period (analytic, R = 0 haircut excluded).
    P = np.linspace(0.02, 0.98, 97)
    r, apy = 0.04, 0.035
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    specs = [("Kalshi fee only, 1 day", 0.0, 1, "#8a8984"), ("Kalshi fee only, 90 days", 0.0, 90, "#2a78d6"),
             ("+ Polymarket 5% fee, 1 day", 0.05, 1, "#eda100"), ("+ Polymarket 5% fee, 90 days", 0.05, 90, "#d6455d")]
    for name, rate, days, color in specs:
        fk = kalshi_fee(P, CONTRACTS)
        fp = pm_fee(1 - P, rate)
        carry = (P + fk) * (days / 365) * (r - apy) + (1 - P + fp) * (days / 365) * r
        ax.plot(100 * P, 100 * (fk + fp + carry + RAMPS), color=color, label=name)
    ax.set_xlabel("price of the Kalshi leg (¢)")
    ax.set_ylabel("break-even gap before latency and risk (¢)")
    ax.set_title("Fees peak at 50¢; lock-up grows with time to settlement")
    ax.set_ylim(0, 4.4)
    ax.legend(loc="upper center", fontsize=8.5, ncols=2)
    fig.tight_layout()
    fig.savefig(FIGS / "fig8_breakeven.png", dpi=200)
    plt.close(fig)

    # fig9: expected net edge vs execution delay.
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    delays = [("0", None), ("2 s", 2), ("5 s", 5), ("10 s", 10), ("1 min", "1m"), ("5 min", "5m"), ("15 min", "15m")]
    for c in CATEGORIES:
        g = liq[liq.category == c]
        base = g.g_exec - g.fee_k - g.fee_p - g.carry_net - g.ramps - g.risk
        y = []
        for _, d in delays:
            if d is None:
                y.append(100 * base.mean())
            elif isinstance(d, int):
                y.append(100 * (base - g.closure_1m * latency_ratio(d)).mean())
            else:
                y.append(100 * g[f"net_exante_{d}"].mean())
        ax.plot(range(len(delays)), y, marker="o", markersize=5, color=COLORS[c], label=c)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_xticks(range(len(delays)), [n for n, _ in delays])
    ax.set_xlabel("execution delay after the gap appears")
    ax.set_ylabel("mean expected net edge (¢ per contract)")
    ax.set_title("The average episode loses money at any delay")
    ax.legend(loc="lower left", ncols=4)
    fig.tight_layout()
    fig.savefig(FIGS / "fig9_delay.png", dpi=200)
    plt.close(fig)

    # fig10: sensitivity of the share of profitable episodes.
    s = sens.set_index("case")["share expected net > 0"]
    b = s.loc["base case"]
    s = s.drop("base case").sort_values()
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    colors = ["#2a78d6" if v >= b else "#d6455d" for v in s]
    ax.barh(s.index, s - b, left=b, color=colors, height=0.6)
    ax.axvline(b, color=INK, linewidth=1)
    for i, v in enumerate(s):
        ax.annotate(f"{v:.1f}%", (v, i), xytext=(4 if v >= b else -4, 0), textcoords="offset points",
                    ha="left" if v >= b else "right", va="center", fontsize=8.5, color=INK2)
    ax.set_xlabel(f"episodes with positive expected edge (%); base case {b:.1f}%")
    ax.set_title("No single assumption makes most gaps profitable")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8.5)
    ax.set_xlim(0, max(s.max(), b) * 1.25)
    fig.tight_layout()
    fig.savefig(FIGS / "fig10_sensitivity.png", dpi=200)
    plt.close(fig)


def main() -> None:
    raw = pd.read_csv(RESULTS / "net_episodes.csv", parse_dates=["start"])
    stats = pd.read_csv(RESULTS / "pair_stats.csv")
    e = derive(raw, Scenario())
    lines = [
        "# Milestone 2 results: net P&L and formal hypothesis tests",
        "",
        "Generated by `scripts/analysis.py` from the net-P&L engine (`src/kpgap/netpnl.py`, `scripts/netpnl.py`). "
        "Main sample: liquid pairs (≥ 25k Kalshi contracts and ≥ $100k Polymarket volume), as in Milestone 1.",
        "",
        f"Resolution-risk haircut π_R (Jeffreys posterior, pooled to be monotone in R): "
        + ", ".join(f"R={int(r)}: {pct(v, 2)}" for r, v in e.groupby('rubric_score').pi_r.first().items())
        + f". One-minute closure of the executable gap at episode start (¢): "
        + ", ".join(f"{c} {100 * v:.2f}" for c, v in e.groupby('category').closure_1m.first().items())
        + f"; latency ratio for 2/5/10 s: {latency_ratio(2):.2f} / {latency_ratio(5):.2f} / {latency_ratio(10):.2f}.",
        "",
    ]
    lines += h1(e)
    lines += h2(e, stats)
    lines += h3()
    lines += events()
    lines += net_tables(e)
    dec_lines, dec_liq = decomposition(e)
    lines += dec_lines
    lines += breakeven(e)
    sens_lines, sens = sensitivity(raw)
    lines += sens_lines
    OUT.write_text("\n".join(lines))
    figures(e, dec_liq, sens)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
