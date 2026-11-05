"""First-pass (pre-cost-model) evidence on H1-H3 from the v0 backtest outputs.

    uv run python scripts/hypothesis_preview.py

Reads data/results/{pair_stats,pair_days}.csv and writes docs/results/hypothesis_preview.md.
These are previews, not the tests in docs/hypotheses.md. H1 needs the implemented cost model;
here a flat 3¢ stands in for all-in cost (the break-even in docs/cost_model.md's worked example).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
OUT = ROOT / "docs" / "results" / "hypothesis_preview.md"
RNG = np.random.default_rng(7)
DRAWS = 2000
BREAK_EVEN = 0.03


def pair_bootstrap(df: pd.DataFrame, stat, by: str = "pair_id") -> tuple[float, float, float]:
    groups = {k: g for k, g in df.groupby(by)}
    keys = list(groups)
    point = stat(df)
    draws = [stat(pd.concat([groups[k] for k in RNG.choice(keys, len(keys))])) for _ in range(DRAWS)]
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return point, lo, hi


def h1(stats: pd.DataFrame) -> list[str]:
    eq = stats[stats.liquid & (stats.label == "equivalent")].copy()
    eq["m1"] = eq.minutes * eq.share_exec_ge_1c
    eq["m3"] = eq.minutes * eq.share_exec_ge_3c

    def below(d: pd.DataFrame) -> float:
        return 1 - d.m3.sum() / d.m1.sum()

    pt, lo, hi = pair_bootstrap(eq, below)
    rows = []
    for c, g in eq.groupby("category"):
        rows.append(f"| {c} | {len(g)} | {below(g):.0%} |")
    return [
        "## H1 preview: share of gap-minutes below a 3¢ cost benchmark",
        "",
        f"Among liquid equivalent pairs, **{pt:.0%}** of minutes with an executable gap ≥1¢ have a gap below 3¢. "
        f"The 95% pair-bootstrap CI is [{lo:.0%}, {hi:.0%}] over {len(eq)} pairs. "
        "That points toward H1, but the 3¢ benchmark is a stand-in. The real test prices each minute with the cost model "
        "(Kalshi's fee peaks at P=0.5, Polymarket's fees started 2026-01-05, and carry depends on time to settlement).",
        "",
        "| category | pairs | gap-minutes below 3¢ |",
        "|---|---|---|",
        *rows,
        "",
    ]


def h2(stats: pd.DataFrame) -> list[str]:
    s = stats[stats.liquid & stats.persistent_gap_tw.notna()]
    rho = s.rubric_score.rank().corr(s.persistent_gap_tw.rank())
    pt, lo, hi = pair_bootstrap(s, lambda d: d.rubric_score.rank().corr(d.persistent_gap_tw.rank()))
    by_r = s.groupby("rubric_score").persistent_gap_tw.agg(["size", "median", "mean"])
    within = []
    for c, g in s.groupby("category"):
        if g.rubric_score.nunique() > 1:
            within.append(f"{c}: ρ = {g.rubric_score.rank().corr(g.persistent_gap_tw.rank()):.2f} (n={len(g)})")
    ratio = by_r.loc[by_r.index >= 2, "mean"].mean() / by_r.loc[0, "mean"] if 0 in by_r.index else np.nan
    return [
        "## H2 preview: persistent gap size vs. divergence-risk score",
        "",
        f"Spearman ρ between R and the pair's time-weighted persistent gap is **{rho:.2f}**, with a 95% pair-bootstrap "
        f"CI of [{lo:.2f}, {hi:.2f}] over {len(s)} liquid pairs that have persistent episodes. "
        f"The mean persistent gap at R≥2 is {ratio:.2f}× that at R=0, against a pre-registered 'meaningful' threshold of 1.5×.",
        "",
        "| R | pairs | median (¢) | mean (¢) |",
        "|---|---|---|---|",
        *[f"| {r} | {int(x['size'])} | {100 * x['median']:.2f} | {100 * x['mean']:.2f} |" for r, x in by_r.iterrows()],
        "",
        "Within-category correlations: " + ("; ".join(within) if within else "none (R is constant within each category)") + ".",
        "R varies mostly *across* categories: Fed 0–1, CPI 1–2, elections 2–3. Category fixed effects therefore absorb "
        "most of R's variation, so the H2 regression will rest on the within-category contrasts (subset vs. equivalent "
        "CPI and Fed pairs; state vs. Senate/control election pairs).",
        "",
    ]


def h3(days: pd.DataFrame) -> list[str]:
    d = days[days.liquid & days.norm_gap.notna()].copy()
    d["day"] = pd.to_datetime(d.day, utc=True)
    d["month"] = (d.day.dt.year - 2024) * 12 + d.day.dt.month - 1

    # Within a pair, calendar time and time-to-resolution move together, so pair fixed effects
    # cannot separate them. The calendar trend is identified across pairs instead: WLS of the
    # normalized gap on month, with time-to-resolution bucket and category dummies.
    d["dtr_bucket"] = pd.cut(d.days_to_resolution, [-np.inf, 1, 7, 30, np.inf], labels=["<1", "1-7", "7-30", ">30"])

    def slope(df: pd.DataFrame) -> float:
        dummies = pd.get_dummies(df[["dtr_bucket", "category"]].astype(str), drop_first=True, dtype=float)
        X = np.column_stack([np.ones(len(df)), df.month.to_numpy(float), dummies.to_numpy()])
        w = np.sqrt(df.minutes.to_numpy(float))
        coef, *_ = np.linalg.lstsq(X * w[:, None], df.norm_gap.to_numpy() * w, rcond=None)
        return float(coef[1])

    rows = []
    for c, g in [("all", d)] + list(d.groupby("category")):
        if g.month.nunique() < 3:
            continue
        pt, lo, hi = pair_bootstrap(g, slope)
        rows.append(f"| {c} | {g.pair_id.nunique()} | {100 * pt:+.3f} | [{100 * lo:+.3f}, {100 * hi:+.3f}] |")

    def bucket_gap(df: pd.DataFrame, lo: float, hi: float) -> float:
        b = df[(df.days_to_resolution >= lo) & (df.days_to_resolution < hi)]
        return float(np.average(b.norm_gap, weights=b.minutes)) if len(b) else np.nan

    near = []
    election_year = d.pair_id.str.extract(r"-(?:20)?(\d\d)-", expand=False)
    groups = list(d.groupby("category")) + [
        (f"election, 20{y} only", d[(d.category == "election") & (election_year == y)]) for y in ("24", "26")
    ]
    for c, g in groups:
        far, close = bucket_gap(g, 30, np.inf), bucket_gap(g, 0, 1)
        near.append(f"| {c} | {100 * far:.2f} | {100 * close:.2f} | {'shrinks' if close < far else 'grows'} |")
    e24, e26 = groups[-2][1], groups[-1][1]
    return [
        "## H3 preview: trends in the price-normalized gap",
        "",
        "Calendar trend: WLS slope of the daily normalized gap on calendar month, controlling for time-to-resolution "
        "bucket and category, with pair-clustered bootstrap CIs (×100 per month). Pair fixed effects are not used, "
        "because within a pair, calendar time and time-to-resolution are collinear.",
        "",
        "| sample | pairs | slope | 95% pair-bootstrap CI |",
        "|---|---|---|---|",
        *rows,
        "",
        "Normalized gap far from vs. close to resolution (×100):",
        "",
        "| category | >30 days | <1 day | direction |",
        "|---|---|---|---|",
        *near,
        "",
        "Scheduled-data markets (Fed, CPI) tighten as resolution approaches. Elections split by cycle on the same 1-minute "
        f"midpoints: gaps widened into the final day in 2024 ({100 * bucket_gap(e24, 30, np.inf):.1f} to {100 * bucket_gap(e24, 0, 1):.1f}, "
        f"with only {int((e24.days_to_resolution >= 30).sum())} pair-days in the far bucket) and narrowed in 2026 "
        f"({100 * bucket_gap(e26, 30, np.inf):.1f} to {100 * bucket_gap(e26, 0, 1):.1f}), so the pooled election row's rise comes "
        "from 2024 alone. The recorded 2026 order books agree ([election night](election_night.md)). Shutdown gaps still "
        "widen, on 9 pairs. The near-resolution part of H3 therefore holds for scheduled events and the 2026 elections and "
        "fails for the 2024 elections and shutdowns, so it should be tested separately by event type and by cycle.",
        "",
    ]


def main() -> None:
    stats = pd.read_csv(RESULTS / "pair_stats.csv")
    days = pd.read_csv(RESULTS / "pair_days.csv")
    lines = [
        "# Hypothesis previews (v0, pre-cost)",
        "",
        "Generated by `scripts/hypothesis_preview.py` from the v0 backtest. These are previews, not the pre-registered "
        "tests in [hypotheses.md](../hypotheses.md): no per-trade costs yet, and Polymarket bid/ask is approximated.",
        "",
        *h1(stats),
        *h2(stats),
        *h3(days),
    ]
    OUT.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
