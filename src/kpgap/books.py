"""Live order-book snapshots for both venues, normalized to YES bids and asks.

Neither venue serves historical books, so these snapshots are the only depth data the study has.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .kalshi import Kalshi
from .polymarket import Polymarket

KALSHI_BATCH = 100  # /markets/orderbooks accepts at most 100 tickers
PM_BATCH = 50


def _levels(
    venue: str, market_id: str, ts: datetime, side: str, levels: list[tuple[float, float]], depth: int,
    fetched_at: datetime | None = None,
) -> list[dict]:
    return [
        {"venue": venue, "market_id": market_id, "ts": ts, "fetched_at": fetched_at, "side": side, "level": i, "price": p, "size": s}
        for i, (p, s) in enumerate(levels[:depth])
    ]


def kalshi_rows(k: Kalshi, tickers: list[str], ts: datetime, depth: int) -> list[dict]:
    """Kalshi returns YES and NO bids only; a NO bid at x is a YES ask at 1 - x."""
    rows: list[dict] = []
    for i in range(0, len(tickers), KALSHI_BATCH):
        body = k.http.get("/markets/orderbooks", {"tickers": tickers[i : i + KALSHI_BATCH]})
        got = datetime.now(timezone.utc)
        for book in body.get("orderbooks") or []:
            sides = book.get("orderbook_fp") or book.get("orderbook") or {}
            yes = [(float(p), float(s)) for p, s in sides.get("yes_dollars") or []]
            no = [(float(p), float(s)) for p, s in sides.get("no_dollars") or []]
            bids = sorted(yes, key=lambda x: -x[0])
            asks = sorted(((round(1 - p, 4), s) for p, s in no), key=lambda x: x[0])
            rows += _levels("kalshi", book["ticker"], ts, "bid", bids, depth, got)
            rows += _levels("kalshi", book["ticker"], ts, "ask", asks, depth, got)
    return rows


def polymarket_rows(pm: Polymarket, tokens: dict[str, str], ts: datetime, depth: int) -> list[dict]:
    """`tokens` maps YES token id -> condition id (our market_id)."""
    rows: list[dict] = []
    token_ids = list(tokens)
    for i in range(0, len(token_ids), PM_BATCH):
        batch = token_ids[i : i + PM_BATCH]
        books: Any = pm.clob.post("/books", [{"token_id": t} for t in batch])  # GET form rejects ids
        got = datetime.now(timezone.utc)
        for book in books or []:
            market_id = tokens.get(str(book.get("asset_id")))
            if market_id is None:
                continue
            bids = sorted(((float(x["price"]), float(x["size"])) for x in book.get("bids") or []), key=lambda x: -x[0])
            asks = sorted(((float(x["price"]), float(x["size"])) for x in book.get("asks") or []), key=lambda x: x[0])
            rows += _levels("polymarket", market_id, ts, "bid", bids, depth, got)
            rows += _levels("polymarket", market_id, ts, "ask", asks, depth, got)
    return rows
