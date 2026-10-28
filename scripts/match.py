"""Match Kalshi and Polymarket markets into labelled pairs.

    uv run python scripts/match.py

Writes data/pairs.csv (committed; one row per pair with label, rubric flags and rationale) and
data/recorder_targets.csv (the open markets the live order-book recorder snapshots).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from kpgap.matching import match_all

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    pairs = match_all(markets)
    bad = pairs[~pairs.label.isin(["equivalent", "subset", "mismatched"]) | pairs.rationale.str.len().eq(0)]
    assert bad.empty, f"pairs without label/rationale: {bad.pair_id.tolist()}"
    assert (pairs.rubric_score == pairs[["w_flag", "s_flag", "t_flag", "o_flag"]].sum(axis=1).clip(upper=3)).all()
    pairs.to_csv(ROOT / "data" / "pairs.csv", index=False)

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
