"""Hand audit of a 10% random sample of matched pairs (the Milestone 1 plan's matching check).

    uv run python scripts/pair_audit.py sample OUT_DIR   # draw the sample; write one JSON packet per pair
    uv run python scripts/pair_audit.py report           # summarize data/pair_audit.csv into docs/pair_audit.md

The sample is stratified by category (largest-remainder rounding, seed 473). Each packet holds both
contracts' titles, outcomes, rules and dates, the committed label, YES mapping and rationale. A
reviewer reads the two rule texts and records in data/pair_audit.csv whether the pair is the same
event, whether the YES mapping and label are right, and what is wrong if not. The rubric flags and
scores stay frozen (docs/hypotheses.md); the audit only checks the matching.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data" / "pairs.csv"
AUDIT = ROOT / "data" / "pair_audit.csv"
REPORT = ROOT / "docs" / "pair_audit.md"
SEED = 473
SHARE = 0.10
MARKET_COLS = ["title", "outcome", "rules", "open_ts", "close_ts", "settle_ts", "status", "result", "url"]


def draw(pairs: pd.DataFrame) -> pd.DataFrame:
    n = math.ceil(SHARE * len(pairs))
    quota = pairs.category.value_counts() * n / len(pairs)
    base = np.floor(quota).astype(int)
    extra = (quota - base).sort_values(ascending=False).index[: n - base.sum()]
    base[extra] += 1
    rng = np.random.default_rng(SEED)
    picks = [g.iloc[np.sort(rng.choice(len(g), base[c], replace=False))] for c, g in pairs.groupby("category")]
    return pd.concat(picks).reset_index(drop=True)


def sample(out_dir: Path) -> None:
    pairs = pd.read_csv(PAIRS)
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet").set_index(["venue", "market_id"])
    picked = draw(pairs)
    out_dir.mkdir(parents=True, exist_ok=True)
    for _, p in picked.iterrows():
        side = lambda venue, mid: {c: (None if pd.isna(v := markets.loc[(venue, mid), c]) else str(v)) for c in MARKET_COLS}
        packet = {
            "pair_id": p.pair_id,
            "category": p.category,
            "family": p.family,
            "committed": {k: (None if pd.isna(p[k]) else p[k]) for k in ["label", "superset", "pm_yes_is_kalshi_yes", "rationale"]},
            "kalshi": {"market_id": p.kalshi_market_id, **side("kalshi", p.kalshi_market_id)},
            "polymarket": {"market_id": p.pm_market_id, **side("polymarket", p.pm_market_id)},
        }
        (out_dir / f"{p.pair_id.replace('~', '__')}.json").write_text(json.dumps(packet, indent=1, default=str))
    print(f"{len(picked)} of {len(pairs)} pairs sampled -> {out_dir}")
    print(picked.category.value_counts().to_string())


def report() -> None:
    audit = pd.read_csv(AUDIT)
    pairs = pd.read_csv(PAIRS)
    errors = audit[~audit.verdict.eq("correct")]
    by_cat = audit.groupby("category").agg(audited=("pair_id", "size"), correct=("verdict", lambda v: (v == "correct").sum()))
    lines = [
        "# Pair audit",
        "",
        f"A stratified random sample of {len(audit)} of {len(pairs)} matched pairs ({len(audit) / len(pairs):.0%}, seed {SEED}) was checked by reading both venues' rule texts. "
        "Each pair was checked for the same event and outcome, the YES mapping, and the equivalent/subset/mismatched label. "
        "The rubric flags and scores stay frozen and were not re-scored.",
        "",
        f"**Result: {(audit.verdict == 'correct').sum()} of {len(audit)} pairs are matched correctly.**"
        + (f" With no errors in {len(audit)}, the one-sided 95% upper bound on the matching error rate is {1 - 0.05 ** (1 / len(audit)):.1%}." if errors.empty else ""),
        "",
        "One matching error was found earlier, outside this sample: Kalshi's SENATELA series is the Kentucky race, not Louisiana. "
        "Both pairs were removed on 2026-11-05 and are logged in `data/pair_exclusions.csv`.",
        "",
        "| category | audited | correct |",
        "|---|---|---|",
        *[f"| {c} | {r.audited} | {r.correct} |" for c, r in by_cat.iterrows()],
        "",
    ]
    if len(errors):
        lines += ["## Errors found", "", "| pair | verdict | finding |", "|---|---|---|"]
        lines += [f"| `{r.pair_id}` | {r.verdict} | {r.notes} |" for r in errors.itertuples()]
        lines += [""]
    notes = audit[audit.verdict.eq("correct") & audit.notes.notna() & audit.notes.ne("")]
    if len(notes):
        lines += ["## Correct pairs with notes", "", "| pair | note |", "|---|---|"]
        lines += [f"| `{r.pair_id}` | {r.notes} |" for r in notes.itertuples()]
        lines += [""]
    lines += ["Per-pair verdicts: [`data/pair_audit.csv`](../data/pair_audit.csv). Sampling and report: `scripts/pair_audit.py`.", ""]
    REPORT.write_text("\n".join(lines))
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["sample"]:
        sample(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["report"]:
        report()
    else:
        sys.exit(__doc__)
