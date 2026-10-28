"""Read-only wrapper for Kalshi's public Trade API v2 (no auth needed for market data).

Kalshi splits settled data into a live tier and a historical tier. Markets settled before
`GET /historical/cutoff`'s `market_settled_ts` (and trades filled before `trades_created_ts`)
disappear from the live endpoints and are served only under `/historical/...`.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any

from .http import ApiError, JsonClient

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
CANDLE_INTERVALS = (1, 60, 1440)  # minutes
MAX_CANDLES_PER_REQUEST = 5000  # larger ranges return HTTP 400


def parse_ts(iso: str) -> int:
    """Kalshi ISO-8601 timestamp (e.g. '2026-09-16T17:59:00Z') to unix seconds."""
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


class Kalshi:
    def __init__(self, base_url: str = BASE_URL, min_interval: float = 0.1):
        self.http = JsonClient(base_url, min_interval=min_interval)

    def cutoff(self) -> dict[str, str]:
        return self.http.get("/historical/cutoff")

    def event(self, event_ticker: str, nested_markets: bool = True) -> dict[str, Any]:
        params = {"with_nested_markets": str(nested_markets).lower()}
        return self.http.get(f"/events/{event_ticker}", params)

    def markets(self, historical: bool = False, max_pages: int | None = None, **filters) -> list[dict]:
        path = "/historical/markets" if historical else "/markets"
        return list(self._paginate(path, "markets", {"limit": 1000, **filters}, max_pages))

    def market(self, ticker: str, historical: bool = False) -> dict[str, Any]:
        path = f"/historical/markets/{ticker}" if historical else f"/markets/{ticker}"
        return self.http.get(path)["market"]

    def market_any_tier(self, ticker: str) -> tuple[dict[str, Any], str]:
        """Fetch a market from the live tier, falling back to the historical tier."""
        try:
            return self.market(ticker), "live"
        except ApiError as err:
            if err.status != 404:
                raise
        return self.market(ticker, historical=True), "historical"

    def trades(
        self,
        ticker: str,
        min_ts: int | None = None,
        max_ts: int | None = None,
        historical: bool = False,
        limit: int = 1000,
        max_pages: int | None = None,
    ) -> Iterator[dict]:
        """Trades newest-first. A market spanning the cutoff needs both tiers stitched together."""
        path = "/historical/trades" if historical else "/markets/trades"
        params = {"ticker": ticker, "min_ts": min_ts, "max_ts": max_ts, "limit": limit}
        return self._paginate(path, "trades", params, max_pages)

    def candlesticks(
        self,
        ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int,
        series_ticker: str | None = None,
        historical: bool = False,
    ) -> list[dict]:
        if historical:
            path = f"/historical/markets/{ticker}/candlesticks"
        else:
            if series_ticker is None:
                raise ValueError("live candlesticks need the series ticker")
            path = f"/series/{series_ticker}/markets/{ticker}/candlesticks"
        params = {"start_ts": start_ts, "end_ts": end_ts, "period_interval": period_interval}
        return self.http.get(path, params).get("candlesticks") or []

    def candlesticks_range(
        self,
        ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int,
        series_ticker: str | None = None,
        historical: bool = False,
    ) -> list[dict]:
        """Candlesticks over any range, split into requests under the 5000-candle cap."""
        step = (MAX_CANDLES_PER_REQUEST - 1) * period_interval * 60
        by_end: dict[int, dict] = {}
        for chunk_start in range(start_ts, end_ts, step):
            chunk_end = min(chunk_start + step, end_ts)
            for candle in self.candlesticks(
                ticker, chunk_start, chunk_end, period_interval, series_ticker, historical
            ):
                by_end[candle["end_period_ts"]] = candle  # chunk edges overlap by one candle
        return [by_end[ts] for ts in sorted(by_end)]

    def orderbook(self, ticker: str, depth: int | None = None) -> dict[str, Any]:
        return self.http.get(f"/markets/{ticker}/orderbook", {"depth": depth})

    def _paginate(
        self, path: str, key: str, params: dict[str, Any], max_pages: int | None
    ) -> Iterator[dict]:
        cursor, pages = None, 0
        while True:
            data = self.http.get(path, {**params, "cursor": cursor})
            yield from data.get(key) or []
            cursor, pages = data.get("cursor"), pages + 1
            if not cursor or (max_pages is not None and pages >= max_pages):
                return
