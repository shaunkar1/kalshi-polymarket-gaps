"""Date when Polymarket started charging fees on markets created before Fee Structure V2.

    uv run python scripts/fee_dates.py            # writes data/pm_fee_dates.csv

Gamma reports only a market's current fee schedule. 157 of our Polymarket markets were created
before 2026-03-30 and charge fees today, but the date fees were switched on is not published.
Every fill is on-chain, though, and the exchange's OrderFilled event carries the fee paid. For each
such market this script takes one representative fill per day from our trade data (the one with
the largest size·p(1−p), so a charged fee cannot round to zero), reads its receipt from a
public Polygon RPC, and binary-searches the days for the first fill that paid a fee. It then
binary-searches the fills between the last free day and the first charged day for the switch-on
time. It assumes fees, once on, stay on, and checks the first and last day to confirm the bracket.
"""

from __future__ import annotations

import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "pm_fee_dates.csv"
RPCS = ["https://polygon.drpc.org", "https://polygon.gateway.tenderly.co", "https://polygon-bor-rpc.publicnode.com"]  # the last serves recent blocks only
SEARCH_FROM = pd.Timestamp("2026-01-05", tz="UTC")  # no Polymarket fees in our categories before this
V2_START = pd.Timestamp("2026-03-30", tz="UTC")
CLOB_V2_CUTOVER = pd.Timestamp("2026-04-28 11:00", tz="UTC")  # fees set at match time from here (docs/cost_model.md)
MIN_FEE_BASE = 0.025  # size·p(1−p); at the lowest rate (0.04) the fee is then at least $0.001

# keccak256 of the event signatures on Polymarket's exchanges
ORDER_FILLED_V1 = "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6"  # (bytes32,address,address,uint256,uint256,uint256,uint256,uint256)
ORDER_FILLED_V2 = "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee"  # (bytes32,address,address,uint8,uint256,uint256,uint256,uint256,bytes32,bytes32)


def receipt(tx: str) -> dict:
    start = random.randrange(2)  # spread load over the two archive endpoints
    for attempt in range(8):
        rpc = RPCS[(start + attempt) % len(RPCS)]
        try:
            r = requests.post(rpc, json={"jsonrpc": "2.0", "id": 1, "method": "eth_getTransactionReceipt", "params": [tx]}, timeout=20)
            res = r.json().get("result")
            if res:
                return res
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"no receipt for {tx}")


def fee_paid(tx: str, tokens: set[int]) -> float:
    """Largest fee (in collateral units, 6 dp) on any OrderFilled for this market's tokens in the transaction."""
    fees = [0]
    for log in receipt(tx)["logs"]:
        topic, data = log["topics"][0], log["data"][2:]
        words = [int(data[i:i + 64], 16) for i in range(0, len(data), 64)]
        if topic == ORDER_FILLED_V2 and len(words) >= 5 and words[1] in tokens:
            fees.append(words[4])
        elif topic == ORDER_FILLED_V1 and len(words) >= 5 and (words[0] in tokens or words[1] in tokens):
            fees.append(words[4])
    return max(fees) / 1e6


def chargeable(trades: pd.DataFrame) -> pd.DataFrame:
    """Fills big enough that a 4% fee, rate·C·p(1−p), would be at least $0.001."""
    w = trades["size"] * trades.yes_price * (1 - trades.yes_price)
    return trades[w >= MIN_FEE_BASE].assign(fee_base=w)


def representative(trades: pd.DataFrame) -> pd.DataFrame:
    t = chargeable(trades[trades.ts >= SEARCH_FROM])
    t = t.assign(day=t.ts.dt.floor("D"))
    return t.sort_values("fee_base", ascending=False).drop_duplicates("day").sort_values("ts").reset_index(drop=True)


def first_charged(rows: pd.DataFrame, tokens: set[int], calls: list) -> int | None:
    """Index of the first row whose fill paid a fee, assuming free-then-charged; None if the last row is free."""
    check = lambda i: calls.append(1) or fee_paid(rows.trade_id.iat[i].split(":")[0], tokens) > 0  # id may carry ":token:wallet:size"
    if not check(len(rows) - 1):
        return None
    if check(0):
        return 0
    lo, hi = 0, len(rows) - 1  # lo free, hi charged
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if check(mid) else (mid, hi)
    return hi


def date_market(market_id: str, tokens: set[int], fee_type: str) -> dict:
    trades = pd.read_parquet(ROOT / "data" / "lake" / "trades" / "polymarket" / market_id)
    days = representative(trades)
    out = {"pm_market_id": market_id, "fee_type": fee_type, "days_checked_from": None, "last_free_ts": None, "first_fee_ts": None, "status": "", "receipts": 0}
    if days.empty:
        out["status"] = "no_fills_after_2026-01-05"
        return out
    calls: list = []
    out["days_checked_from"] = days.ts.iat[0]
    i = first_charged(days, tokens, calls)
    if i is None:
        out.update(status="no_fee_seen", last_free_ts=days.ts.iat[-1])
    elif i == 0:
        out.update(status="charged_from_first_fill", first_fee_ts=days.ts.iat[0])
    else:
        lo_ts, hi_ts = days.ts.iat[i - 1], days.ts.iat[i]
        between = chargeable(trades[(trades.ts >= lo_ts) & (trades.ts <= hi_ts)]).sort_values("ts").reset_index(drop=True)
        j = first_charged(between, tokens, calls)
        out.update(status="dated", last_free_ts=between.ts.iat[j - 1] if j else lo_ts, first_fee_ts=between.ts.iat[j] if j is not None else hi_ts)
    out["receipts"] = len(calls)
    return out


def main() -> None:
    cfg = pd.read_csv(ROOT / "data" / "pm_fee_config.csv")
    pairs = pd.read_csv(ROOT / "data" / "pairs.csv")
    legacy = cfg[cfg.fees_enabled & (pd.to_datetime(cfg.created_at, utc=True, format="ISO8601") < V2_START) & cfg.pm_market_id.isin(pairs.pm_market_id)]
    markets = pd.read_parquet(ROOT / "data" / "lake" / "markets.parquet")
    markets = markets[markets.venue == "polymarket"].set_index("market_id")
    jobs = [(m, {int(markets.at[m, "yes_token_id"]), int(markets.at[m, "no_token_id"])}, ft) for m, ft in zip(legacy.pm_market_id, legacy.fee_type)]
    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(lambda j: date_market(*j), jobs))
    out = pd.DataFrame(rows).sort_values("first_fee_ts")
    created = pd.to_datetime(out.pm_market_id.map(legacy.set_index("pm_market_id").created_at), utc=True, format="ISO8601")
    lo, hi = pd.to_datetime(out.last_free_ts, utc=True), pd.to_datetime(out.first_fee_ts, utc=True)
    # Fees apply from the market's creation if its first fill was charged; otherwise from the exchange
    # cutover when it falls inside the free-to-charged bracket, else from the last free fill.
    cutover_inside = (lo < CLOB_V2_CUTOVER) & (CLOB_V2_CUTOVER <= hi)
    out["fee_from"] = lo.where(~cutover_inside, CLOB_V2_CUTOVER)
    out.loc[out.status == "charged_from_first_fill", "fee_from"] = created
    out.to_csv(OUT, index=False)
    print(f"wrote {OUT}: {len(out)} markets, {out.receipts.sum()} receipts")
    print(out.status.value_counts().to_string())
    print(pd.to_datetime(out.first_fee_ts, utc=True).dt.floor("D").value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
