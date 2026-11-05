"""v0 backtest over every pair with prices on both venues: baseline gap tables and figures.

    uv run python scripts/backtest.py

Writes data/results/{pair_stats,pair_days,episodes}.csv, docs/results/baseline_tables.md and
docs/figures/*.png. Pre-cost only (see kpgap.backtest for definitions).
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from kpgap.align import align_pair, aligned_path
from kpgap.backtest import Params, add_gaps, episodes, gross_pnl, pair_summary, resolution_diverged
from kpgap.pull import STATE

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
TABLES = ROOT / "docs" / "results"
FIGS = ROOT / "docs" / "figures"

CATEGORIES = ["fed", "cpi", "election", "shutdown"]
COLORS = {"fed": "#2a78d6", "cpi": "#eb6834", "election": "#1baf7a", "shutdown": "#eda100"}  # validated, fixed order
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
GAP_BINS = np.arange(0, 0.5025, 0.0025)
DTR_BUCKETS = [(30, np.inf, ">30d"), (7, 30, "7-30d"), (1, 7, "1-7d"), (0, 1, "<1d")]
# Main sample screen, fixed before looking at gaps: thin Polymarket books report the midpoint of a
# very wide spread (e.g. 0.49 on an empty book), which shows up as phantom multi-cent "gaps".
LIQUID_KALSHI_CONTRACTS, LIQUID_PM_USD = 25_000, 100_000


def style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
        "axes.spines.right": False, "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold",
        "axes.titlecolor": INK, "legend.frameon": False, "lines.linewidth": 2,
    })


def pm_half_spread_from_recorder() -> tuple[float, int]:
    """Median observed Polymarket half-spread (best ask - best bid)/2 on recorded books, if any."""
    files = glob.glob(str(ROOT / "data" / "orderbooks" / "polymarket" / "*" / "*.parquet"))
    if not files:
        return Params().pm_half_spread, 0
    cols = ["market_id", "ts", "side", "level", "price"]
    books = pd.concat([b[b.level == 0] for b in (pd.read_parquet(f, columns=cols) for f in files)])
    top = books.pivot_table(index=["market_id", "ts"], columns="side", values="price").dropna()
    top = top[(top.bid > 0.05) & (top.ask < 0.95)]
    return float(((top.ask - top.bid) / 2).median()), len(top)


def daily_rows(df: pd.DataFrame, pair: pd.Series) -> pd.DataFrame:
    p = (df.k_mid + df.p_mid) / 2
    ok = (p > 0.05) & (p < 0.95)
    d = df.assign(
        day=df.ts.dt.floor("D"),
        abs_gap=df.gap_mid.abs(),
        norm_gap=(df.gap_mid.abs() / np.sqrt(p * (1 - p))).where(ok),
        exec_ge_1c=df.g_exec >= 0.01,
        dtr=(df.resolution_ts - df.ts).dt.total_seconds() / 86_400,
    )
    out = d.groupby("day").agg(
        minutes=("ts", "size"), abs_gap=("abs_gap", "mean"), norm_gap=("norm_gap", "mean"),
        exec_ge_1c=("exec_ge_1c", "mean"), days_to_resolution=("dtr", "mean"), price=("k_mid", "mean"),
    ).reset_index()
    out["pair_id"], out["category"], out["rubric_score"] = pair.pair_id, pair.category, pair.rubric_score
    return out


def done_ids(dataset: str, venue: str) -> set[str]:
    path = STATE / f"{dataset}_{venue}.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    return {k for k, v in data.items() if v.get("status") == "done"}


def main() -> None:
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    markets = markets.astype({"result": "float64"}).set_index(["venue", "market_id"])
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    k_done, p_done = done_ids("prices_1m", "kalshi"), done_ids("prices_1m", "polymarket")
    ready = pairs[pairs.kalshi_market_id.isin(k_done) & pairs.pm_market_id.isin(p_done)]
    h, n_books = pm_half_spread_from_recorder()
    params = Params(pm_half_spread=round(h, 4))
    print(f"{len(ready)} of {len(pairs)} pairs have both price series; PM half-spread {params.pm_half_spread} from {n_books} book snapshots")

    stats, days, eps = [], [], []
    hist = {c: np.zeros(len(GAP_BINS) - 1) for c in CATEGORIES}
    for pair in ready.itertuples():
        df = align_pair(pd.Series(pair._asdict()), markets)
        if df is None or df.empty:
            continue
        path = aligned_path(pair.pair_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path)
        superset = pair.superset if isinstance(pair.superset, str) else ""
        k_vol = float(markets.loc[("kalshi", pair.kalshi_market_id), "volume_contracts"] or 0)
        p_vol = float(markets.loc[("polymarket", pair.pm_market_id), "volume_usd"] or 0)
        liquid = k_vol >= LIQUID_KALSHI_CONTRACTS and p_vol >= LIQUID_PM_USD
        df = add_gaps(df, params, superset)
        ep = episodes(df, params)
        k_res = markets.loc[("kalshi", pair.kalshi_market_id), "result"]
        p_res = markets.loc[("polymarket", pair.pm_market_id), "result"]
        k_res = None if pd.isna(k_res) else float(k_res)
        p_res = None if pd.isna(p_res) else float(p_res if pair.pm_yes_is_kalshi_yes else 1 - p_res)
        if len(ep):
            ep["pnl"] = gross_pnl(ep, k_res, p_res, params)
            ep["pair_id"], ep["category"], ep["label"], ep["rubric_score"] = pair.pair_id, pair.category, pair.label, pair.rubric_score
            ep["liquid"] = liquid
            eps.append(ep)
        s = pair_summary(df, ep, params)
        s.update({
            "pair_id": pair.pair_id, "category": pair.category, "family": pair.family, "label": pair.label,
            "rubric_score": pair.rubric_score, "status": pair.status, "kalshi_result": k_res, "pm_result": p_res,
            "superset": superset, "kalshi_volume": k_vol, "pm_volume_usd": p_vol, "liquid": liquid,
            "divergent_resolution": resolution_diverged(k_res, p_res, superset),
            "first_ts": df.ts.iloc[0], "last_ts": df.ts.iloc[-1],
        })
        stats.append(s)
        days.append(daily_rows(df, pd.Series(pair._asdict())).assign(liquid=liquid))
        if liquid and pair.label == "equivalent":  # subset gaps are one-sided, so keep them out of the CDF
            hist[pair.category] += np.histogram(df.gap_mid.abs().clip(upper=0.4999), GAP_BINS)[0]

    RESULTS.mkdir(parents=True, exist_ok=True)
    stats = pd.DataFrame(stats)
    days = pd.concat(days, ignore_index=True)
    eps = pd.concat(eps, ignore_index=True) if eps else pd.DataFrame()
    stats.to_csv(RESULTS / "pair_stats.csv", index=False)
    days.to_csv(RESULTS / "pair_days.csv", index=False)
    eps.to_csv(RESULTS / "episodes.csv", index=False)
    np.savez(RESULTS / "gap_hist.npz", bins=GAP_BINS, **hist)
    write_tables(stats, days, eps, params, n_books)
    style()
    make_figures(stats[stats.liquid], days[days.liquid], eps[eps.liquid] if len(eps) else eps, hist)
    print(f"wrote results for {len(stats)} pairs, {len(eps)} episodes")


def _weighted(g: pd.DataFrame, col: str) -> float:
    return float(np.average(g[col], weights=g.minutes)) if g.minutes.sum() else np.nan


def write_tables(stats: pd.DataFrame, days: pd.DataFrame, eps: pd.DataFrame, params: Params, n_books: int) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)

    all_stats, all_eps = stats, eps
    stats, days = stats[stats.liquid], days[days.liquid]
    eps = eps[eps.liquid] if len(eps) else eps

    def by(group: str, stats: pd.DataFrame = stats, eps: pd.DataFrame = eps) -> pd.DataFrame:
        rows = []
        for key, g in stats.groupby(group):
            e = eps[eps[group] == key] if len(eps) else eps
            closed = e[e.pnl.notna()] if len(e) else e
            rows.append({
                group: key,
                "pairs": len(g),
                "overlap days": round(g.days.sum(), 0),
                "mean abs gap (¢)": round(100 * _weighted(g, "mean_abs_gap_mid"), 2),
                "median pair p90 abs gap (¢)": round(100 * g.p90_abs_gap_mid.median(), 2),
                "min with exec gap ≥1¢": f"{_weighted(g, 'share_exec_ge_1c'):.1%}",
                "≥2¢": f"{_weighted(g, 'share_exec_ge_2c'):.1%}",
                "≥3¢": f"{_weighted(g, 'share_exec_ge_3c'):.1%}",
                "≥5¢": f"{_weighted(g, 'share_exec_ge_5c'):.1%}",
                "episodes": int(g.n_episodes.sum()),
                "persistent (≥60m)": int(g.n_persistent.sum()),
                "median episode (min)": round(e.minutes.median(), 0) if len(e) else np.nan,
                "median episode gap (¢)": round(100 * e.gap_median.median(), 2) if len(e) else np.nan,
                "gross P&L/episode (¢)": round(100 * closed.pnl.mean(), 2) if len(closed) else np.nan,
                "share episodes losing": f"{(closed.pnl < 0).mean():.1%}" if len(closed) else "",
            })
        return pd.DataFrame(rows)

    dtr_rows = []
    for lo, hi, name in DTR_BUCKETS:
        d = days[(days.days_to_resolution >= lo) & (days.days_to_resolution < hi)]
        row = {"days to resolution": name}
        for c in CATEGORIES:
            dc = d[d.category == c]
            row[c] = round(100 * np.average(dc.norm_gap.dropna(), weights=dc.minutes[dc.norm_gap.notna()]), 2) if dc.norm_gap.notna().any() else np.nan
        dtr_rows.append(row)

    div = all_stats[all_stats.divergent_resolution == True]  # noqa: E712
    lines = [
        "# Baseline gap statistics (v0, pre-cost)",
        "",
        "Generated by `scripts/backtest.py`; definitions are in `src/kpgap/backtest.py` and [hypotheses](../hypotheses.md).",
        f"An executable gap uses the Kalshi bid/ask and the Polymarket midpoint ± {params.pm_half_spread * 100:.2f}¢. "
        f"That half-spread is the median from {n_books} live Polymarket book snapshots (or the 0.5¢ default if there are none). "
        f"An episode is a run of consecutive minutes with an executable gap ≥ {params.threshold * 100:.0f}¢. "
        "The gross P&L buys the pair at each episode's first minute and holds to resolution, using each venue's actual result. "
        "Before any fees or carry. Subset pairs are one-sided: only the subset trading above its superset counts.",
        "",
        f"**Main sample: liquid pairs**, with Kalshi volume ≥ {LIQUID_KALSHI_CONTRACTS:,} contracts and Polymarket volume "
        f"≥ ${LIQUID_PM_USD:,}. That is {len(stats)} of {len(all_stats)} pairs with data. Thin Polymarket books report the "
        "midpoint of a very wide spread (e.g. 0.49 on an empty book), which creates phantom gaps. The all-pairs table is "
        "shown for comparison.",
        "",
        "## By category (liquid pairs)",
        "",
        by("category").to_markdown(index=False),
        "",
        "## By category (all pairs with data, including illiquid)",
        "",
        by("category", all_stats, all_eps).to_markdown(index=False),
        "",
        "## By label (liquid pairs)",
        "",
        by("label").to_markdown(index=False),
        "",
        "## By divergence-risk score (rubric, liquid pairs)",
        "",
        by("rubric_score").to_markdown(index=False),
        "",
        "## Normalized gap |gap| / √(P(1−P)) by time to resolution (liquid pairs, ¢-equivalent, minute-weighted)",
        "",
        pd.DataFrame(dtr_rows).to_markdown(index=False),
        "",
        f"## Pairs that resolved inconsistently on the two venues, all pairs ({len(div)})",
        "",
        (div[["pair_id", "category", "label", "rubric_score", "kalshi_result", "pm_result", "n_episodes", "gross_pnl_resolution"]]
         .to_markdown(index=False) if len(div) else "None among pairs with data."),
        "",
    ]
    (TABLES / "baseline_tables.md").write_text("\n".join(lines))


def make_figures(stats: pd.DataFrame, days: pd.DataFrame, eps: pd.DataFrame, hist: dict) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    centers = 100 * GAP_BINS[1:]

    fig, ax = plt.subplots(figsize=(7, 4))
    for c in CATEGORIES:
        if hist[c].sum():
            cdf = np.cumsum(hist[c]) / hist[c].sum()
            ax.plot(centers, 1 - cdf, color=COLORS[c], label=c)
            i = np.searchsorted(centers, 2.25)  # curves are well separated here
            ax.annotate(c, (centers[i], 1 - cdf[i]), xytext=(5, 3), textcoords="offset points", color=INK2, fontsize=9)
    ax.set(xlim=(0, 15), ylim=(0, 1), xlabel="|Polymarket mid − Kalshi mid| (¢)", ylabel="share of pair-minutes above x")
    ax.set_title("How often the venues' midpoints differ by more than x (liquid equivalent pairs)")
    ax.legend(loc="upper right")
    fig.tight_layout(); fig.savefig(FIGS / "fig1_gap_exceedance.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    labels = [b[2] for b in DTR_BUCKETS]
    for c in CATEGORIES:
        vals = []
        for lo, hi, _ in DTR_BUCKETS:
            d = days[(days.category == c) & (days.days_to_resolution >= lo) & (days.days_to_resolution < hi) & days.norm_gap.notna()]
            vals.append(100 * np.average(d.norm_gap, weights=d.minutes) if len(d) else np.nan)
        if not np.all(np.isnan(vals)):
            ax.plot(labels, vals, marker="o", markersize=8, color=COLORS[c], label=c)
    ax.set(xlabel="time to resolution", ylabel="mean |gap| / √(P(1−P))  (×100)")
    ax.set_title("Price-normalized gap by time to resolution")
    ax.legend()
    fig.tight_layout(); fig.savefig(FIGS / "fig2_gap_vs_time_to_resolution.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    monthly = days.assign(month=days.day.dt.tz_localize(None).dt.to_period("M").dt.to_timestamp())
    for c in CATEGORIES:
        d = monthly[(monthly.category == c) & monthly.norm_gap.notna()]
        if d.empty:
            continue
        m = d.groupby("month").apply(lambda g: np.average(g.norm_gap, weights=g.minutes), include_groups=False)
        ax.plot(m.index, 100 * m.values, marker="o", markersize=5, color=COLORS[c], label=c)
    ax.set(ylabel="mean |gap| / √(P(1−P))  (×100)")
    ax.set_title("Price-normalized gap by calendar month")
    ax.legend()
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(FIGS / "fig3_gap_by_month.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    s = stats.dropna(subset=["persistent_gap_tw"])
    rng = np.random.default_rng(0)
    for c in CATEGORIES:
        d = s[s.category == c]
        ax.scatter(d.rubric_score + rng.uniform(-0.18, 0.18, len(d)), 100 * d.persistent_gap_tw, s=22,
                   color=COLORS[c], label=c, edgecolors=SURFACE, linewidths=0.8, alpha=0.85)
    med = s.groupby("rubric_score").persistent_gap_tw.median()
    ax.scatter(med.index, 100 * med.values, marker="_", s=900, color=INK, linewidths=2, label="median", zorder=3)
    ax.set(xticks=[0, 1, 2, 3], xlabel="divergence-risk score R", ylabel="time-weighted gap in persistent episodes (¢)")
    ax.set_title("Persistent executable gaps by divergence-risk score")
    ax.legend(ncol=5, loc="upper left", fontsize=8)
    fig.tight_layout(); fig.savefig(FIGS / "fig4_persistent_gap_by_rubric.png", dpi=160); plt.close(fig)

    if len(eps):
        fig, ax = plt.subplots(figsize=(7, 4))
        bins = np.logspace(0, np.log10(max(2, eps.minutes.max())), 40)
        for c in CATEGORIES:
            e = eps[eps.category == c]
            if len(e):
                ax.hist(e.minutes, bins=bins, histtype="step", linewidth=2, color=COLORS[c], label=c)
        ax.set(xscale="log", xlabel="episode length (minutes, log scale)", ylabel="episodes")
        ax.set_title("How long executable gaps ≥1¢ last")
        ax.legend()
        fig.tight_layout(); fig.savefig(FIGS / "fig5_episode_duration.png", dpi=160); plt.close(fig)


if __name__ == "__main__":
    main()
