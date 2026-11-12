"""Fetch the external inputs of the cost model.

    uv run python scripts/fetch_cost_inputs.py

- data/pm_fee_config.csv: each paired Polymarket market's current Gamma fee settings
  (`feesEnabled`, `feeType`, `feeSchedule.rate/exponent/takerOnly`), creation date and
  `holdingRewardsEnabled`. Gamma shows only the current configuration (cost_model.md §7.3).
- data/dtb3.csv: FRED DTB3, the 3-month T-bill rate (percent), from 2023-12.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
GAMMA = "https://gamma-api.polymarket.com/markets"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3&cosd=2023-12-01"


def main() -> None:
    ids = sorted(set(pd.read_csv(ROOT / "data" / "pairs.csv").pm_market_id))
    rows, s = [], requests.Session()
    for i in range(0, len(ids), 20):
        chunk = ids[i : i + 20]
        for closed in ("true", "false"):
            r = s.get(GAMMA, params=[("condition_ids", c) for c in chunk] + [("closed", closed), ("limit", 100)], timeout=30)
            r.raise_for_status()
            for m in r.json():
                fs = m.get("feeSchedule") or {}
                rows.append({"pm_market_id": m.get("conditionId"), "created_at": m.get("createdAt"),
                             "deployed_at": m.get("deployedTimestamp") or m.get("acceptingOrdersTimestamp"),
                             "fees_enabled": m.get("feesEnabled"), "fee_type": m.get("feeType"), "fee_rate": fs.get("rate"),
                             "fee_exponent": fs.get("exponent"), "taker_only": fs.get("takerOnly"),
                             "holding_rewards": m.get("holdingRewardsEnabled")})
        time.sleep(0.15)
    cfg = pd.DataFrame(rows).drop_duplicates("pm_market_id")
    cfg.to_csv(ROOT / "data" / "pm_fee_config.csv", index=False)
    print(f"{len(cfg)} of {len(ids)} Polymarket markets; fee types: {cfg.fee_type.value_counts(dropna=False).to_dict()}")

    r = requests.get(FRED, timeout=30)
    r.raise_for_status()
    (ROOT / "data" / "dtb3.csv").write_text(r.text)
    print(f"DTB3 through {r.text.strip().splitlines()[-1]}")


if __name__ == "__main__":
    main()
