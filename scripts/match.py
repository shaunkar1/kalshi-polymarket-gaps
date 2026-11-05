"""Match Kalshi and Polymarket markets into labelled pairs.

    uv run python scripts/match.py

Writes data/pairs.csv (committed; one row per pair with label, rubric flags and rationale) and
data/recorder_targets.csv (the open markets the live order-book recorder snapshots).

Committed pairs keep their label, flags and rationale: docs/hypotheses.md freezes them before gap
statistics, so a re-run only updates `status` and appends newly matched pairs. Removing a pair takes
a logged reason in data/pair_exclusions.csv.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from kpgap.matching import match_all

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data" / "pairs.csv"
EXCLUSIONS = ROOT / "data" / "pair_exclusions.csv"


def merge_committed(fresh: pd.DataFrame, markets: pd.DataFrame) -> pd.DataFrame:
    committed = pd.read_csv(PAIRS) if PAIRS.exists() else fresh.iloc[0:0]
    new = fresh[~fresh.pair_id.isin(committed.pair_id)]
    pairs = pd.concat([committed, new], ignore_index=True)
    if EXCLUSIONS.exists():
        pairs = pairs[~pairs.pair_id.isin(pd.read_csv(EXCLUSIONS).pair_id)]
    is_open = markets[markets.status == "open"].set_index(["venue", "market_id"]).index
    both_open = [("kalshi", k) in is_open and ("polymarket", p) in is_open for k, p in zip(pairs.kalshi_market_id, pairs.pm_market_id)]
    pairs["status"] = ["open" if o else "closed" for o in both_open]
    print(f"{len(committed)} committed pairs, {len(new)} new")
    return pairs.sort_values(["category", "family", "kalshi_market_id"]).reset_index(drop=True)


def main() -> None:
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    pairs = merge_committed(match_all(markets), markets)
    bad = pairs[~pairs.label.isin(["equivalent", "subset", "mismatched"]) | pairs.rationale.str.len().eq(0)]
    assert bad.empty, f"pairs without label/rationale: {bad.pair_id.tolist()}"
    assert (pairs.rubric_score == pairs[["w_flag", "s_flag", "t_flag", "o_flag"]].sum(axis=1).clip(upper=3)).all()
    pairs.to_csv(PAIRS, index=False)

    open_pairs = pairs[pairs.status == "open"]
    ids = markets.set_index(["venue", "market_id"])
    targets = [{"venue": "kalshi", "market_id": k, "yes_token_id": ""} for k in open_pairs.kalshi_market_id.unique()]
    targets += [
        {"venue": "polymarket", "market_id": p, "yes_token_id": ids.loc[("polymarket", p), "yes_token_id"]}
        for p in open_pairs.pm_market_id.unique()
    ]
    pd.DataFrame(targets).to_csv(ROOT / "data" / "recorder_targets.csv", index=False)

    print(pairs.groupby(["category", "label"]).size().unstack(fill_value=0).to_string())
    print(f"{len(pairs)} pairs ({len(open_pairs)} open); {len(targets)} recorder targets")


if __name__ == "__main__":
    main()
