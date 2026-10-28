"""Polymarket on-chain fills via ClickHouse's public CryptoHouse (read-only `crypto` user, no password).

`polymarket.orders_filled` mirrors CTF Exchange `OrderFilled` events. It is a fallback for
trade history the Data API cannot page back to. When audited (2026-10-28) the table ended at
2026-01-05, so it does not cover markets traded after Polymarket's Protocol V2 cutover.
The old public Goldsky orderbook subgraph is deprecated and returns an error.
"""

from __future__ import annotations

from typing import Any

import requests

from .http import USER_AGENT, ApiError

URL = "https://crypto-clickhouse.clickhouse.com/"


def query(sql: str, timeout: float = 120.0) -> list[dict[str, Any]]:
    resp = requests.post(
        URL,
        auth=("crypto", ""),
        data=f"{sql} FORMAT JSON",
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    if not resp.ok:
        raise ApiError(resp.status_code, URL, resp.text)
    return resp.json()["data"]


def fills_summary(token_id: str) -> dict[str, int]:
    """Fill count and first/last fill time (unix s) for one outcome token, either side of the trade."""
    if not token_id.isdigit():
        raise ValueError(f"token id must be decimal digits, got {token_id!r}")
    sql = (
        "SELECT count() AS n, toUnixTimestamp(min(timestamp)) AS first_ts, "
        "toUnixTimestamp(max(timestamp)) AS last_ts FROM polymarket.orders_filled "
        f"WHERE (maker_asset_id = '{token_id}' OR taker_asset_id = '{token_id}') AND is_deleted = 0"
    )
    row = query(sql)[0]
    return {key: int(value) for key, value in row.items()}


def table_range() -> dict[str, int]:
    row = query(
        "SELECT count() AS n, toUnixTimestamp(min(timestamp)) AS first_ts, "
        "toUnixTimestamp(max(timestamp)) AS last_ts FROM polymarket.orders_filled"
    )[0]
    return {key: int(value) for key, value in row.items()}
