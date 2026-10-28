"""Divergence case studies: price paths on both venues plus gap and naive-arbitrage statistics.

    uv run python scripts/case_studies.py

Writes docs/figures/case_<id>.png and docs/results/case_stats.md (narrative is in
docs/case_studies.md). Missing price series are pulled on the fly.
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from kpgap import pull, schema
from kpgap.align import align_pair
from kpgap.backtest import Params, add_gaps, episodes, gross_pnl
from kpgap.kalshi import Kalshi
from kpgap.polymarket import Polymarket

sys.path.insert(0, str(Path(__file__).parent))
from backtest import FIGS, INK, INK2, SURFACE, TABLES, style  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VENUE_COLORS = {"Kalshi": "#2a78d6", "Polymarket": "#eb6834"}  # categorical slots 1-2

# (case id, title, Kalshi ticker, Polymarket condition id or None to take it from data/pairs.csv, same side)
CASES = [
    ("shutdown_2026_02_14", "Shutdown 'on Feb 14, 2026' (Kalshi) vs. 'new shutdown by Feb 14' (Polymarket)",
     "KXGOVTSHUTDOWN-26FEB14", None, True),
    ("shutdown_2024", "Shutdown in 2024 (Kalshi) vs. lapse-inclusive shutdown by Dec 31, 2024 (Polymarket)",
     "SHUTDOWNBY-24", None, True),
    ("shutdown_2024_03_23", "Shutdown 'on Mar 23, 2024' (Kalshi) vs. 'shutdown/lapse on Mar 23' (Polymarket)",
     "GOVSHUT-24MAR23", "lapse", True),
    ("cpi_2025_10", "October 2025 CPI MoM: Kalshi 'above 0.2%' vs. Polymarket '0.3%' (no CPI was published)",
     "KXCPI-25OCT-T0.2", "0.3% in October", True),
    ("pres_2024", "2024 presidential election: Kalshi 'Trump or another Republican inaugurated' vs. Polymarket 'Trump wins'",
     "PRES-2024-DJT", None, True),
    ("fomc_2026_09_duplicate", "Sept 2026 FOMC 'no change': Kalshi vs. Polymarket's duplicate event 432066",
     "KXFEDDECISION-26SEP-H0", "0x5c0eb0be1b96f688bbd700259c9fd4a96ebb66454d3db63e57457539a5351d01", True),
]


def resolve_pair(markets: pd.DataFrame, pairs: pd.DataFrame, kalshi_id: str, pm_hint: str | None, same: bool) -> pd.Series:
    cand = pairs[pairs.kalshi_market_id == kalshi_id]
    if pm_hint and pm_hint.startswith("0x"):
        return pd.Series({"pair_id": f"{kalshi_id}~{pm_hint[:10]}", "kalshi_market_id": kalshi_id, "pm_market_id": pm_hint,
                          "pm_yes_is_kalshi_yes": same, "category": "", "label": "ad hoc", "rubric_score": 0,
                          "superset": ""})
    if pm_hint:
        cand = cand[cand.pm_title.str.contains(pm_hint, regex=False)]
    return cand.iloc[0]


def ensure_prices(markets: pd.DataFrame, venue: str, market_id: str) -> None:
    path = pull.LAKE / "prices_1m" / venue / f"{pull.safe(market_id)}.parquet"
    if path.exists():
        return
    m = markets.loc[(venue, market_id)].copy()
    m["market_id"] = market_id
    df = pull.pull_kalshi_prices(Kalshi(), m) if venue == "kalshi" else pull.pull_pm_prices(Polymarket(), m)
    schema.write(df, path, schema.PRICES_1M)


def main() -> None:
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    markets = markets.astype({"result": "float64"}).set_index(["venue", "market_id"])
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    params = Params()
    style()
    rows = []
    for case_id, title, kalshi_id, pm_hint, same in CASES:
        pair = resolve_pair(markets, pairs, kalshi_id, pm_hint, same)
        for venue, mid in (("kalshi", pair.kalshi_market_id), ("polymarket", pair.pm_market_id)):
            ensure_prices(markets, venue, mid)
        df = align_pair(pair, markets, max_age=pd.Timedelta("6h"))
        if df is None or df.empty:
            print(f"{case_id}: no overlapping data")
            continue
        df = add_gaps(df, params, pair.superset if isinstance(pair.superset, str) else "")
        ep = episodes(df, params)
        k_res = markets.loc[("kalshi", pair.kalshi_market_id), "result"]
        p_res = markets.loc[("polymarket", pair.pm_market_id), "result"]
        p_res = p_res if pair.pm_yes_is_kalshi_yes else 1 - p_res
        if len(ep):
            ep["pnl"] = gross_pnl(ep, float(k_res), float(p_res), params)
        widest = df.loc[df.gap_mid.abs().idxmax()]
        rows.append({
            "case": case_id,
            "pair": f"{pair.kalshi_market_id} / {markets.loc[('polymarket', pair.pm_market_id), 'title']}",
            "overlap days": round(len(df) / 1440, 1),
            "mean |gap| (¢)": round(100 * df.gap_mid.abs().mean(), 1),
            "max |gap| (¢)": round(100 * df.gap_mid.abs().max(), 1),
            "widest at": widest.ts.strftime("%Y-%m-%d %H:%M"),
            "share min exec ≥1¢": f"{(df.g_exec >= 0.01).mean():.0%}",
            "Kalshi result": "YES" if k_res == 1 else "NO",
            "Polymarket result (Kalshi-YES terms)": "YES" if p_res == 1 else "NO",
            "episodes": len(ep),
            "naive arb gross P&L (¢, 1 unit/episode)": round(100 * ep.pnl.sum(), 1) if len(ep) else 0,
            "losing episodes": int((ep.pnl < 0).sum()) if len(ep) else 0,
        })
        fig, ax = plt.subplots(figsize=(8, 3.8))
        ax.plot(df.ts, df.k_mid, color=VENUE_COLORS["Kalshi"], linewidth=1.6, label="Kalshi mid")
        ax.plot(df.ts, df.p_mid, color=VENUE_COLORS["Polymarket"], linewidth=1.6, label="Polymarket mid")
        ax.fill_between(df.ts, df.k_mid, df.p_mid, color=INK2, alpha=0.12, linewidth=0)
        ax.text(0.99, 0.03, f"Resolved: Kalshi {'YES' if k_res == 1 else 'NO'} · Polymarket {'YES' if p_res == 1 else 'NO'}",
                transform=ax.transAxes, ha="right", va="bottom", color=INK, fontsize=9,
                bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 2})
        ax.set(ylim=(-0.02, 1.02), ylabel="YES price (Kalshi market's terms)")
        ax.set_title(textwrap.fill(title, 85), fontsize=10)
        ax.legend(loc="upper left", fontsize=8)
        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(FIGS / f"case_{case_id}.png", dpi=160)
        plt.close(fig)
        print(f"{case_id}: {rows[-1]}")
    TABLES.mkdir(parents=True, exist_ok=True)
    (TABLES / "case_stats.md").write_text(
        "# Case study statistics\n\nGenerated by `scripts/case_studies.py` (alignment staleness cap 6h, pre-cost).\n\n"
        + pd.DataFrame(rows).to_markdown(index=False) + "\n"
    )


if __name__ == "__main__":
    main()
