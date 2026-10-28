"""Read-only wrappers for Polymarket's public APIs.

- Gamma (`gamma-api.polymarket.com`): event and market metadata.
- CLOB (`clob.polymarket.com`): live order books and the legacy `/prices-history` route.
- Data API v2 (`data-api.polymarket.com/v2`): trades, price history, token lookup, resolutions.
  Data API v1 routes were retired on 2026-10-24; price history moved here from the CLOB.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

from .http import JsonClient

GAMMA_URL = "https://gamma-api.polymarket.com"
CLOB_URL = "https://clob.polymarket.com"
DATA_URL = "https://data-api.polymarket.com"


def parse_gamma_ts(value: str) -> int:
    """Gamma timestamps come as '2026-09-16T00:00:00Z' or '2026-09-16 21:40:27+00'."""
    value = value.replace("Z", "+00:00").replace(" ", "T")
    if value.endswith("+00"):
        value += ":00"
    return int(datetime.fromisoformat(value).timestamp())


def outcome_token_ids(market: dict[str, Any]) -> list[str]:
    """Outcome asset ids for a Gamma market, ordered like `outcomes` (Yes first for binaries).

    CTF (v1) markets carry `clobTokenIds` as a JSON-encoded string; Protocol V2 markets carry
    `positionIds` as a real array.
    """
    if market.get("version") == "v2" and market.get("positionIds"):
        return [str(x) for x in market["positionIds"]]
    raw = market.get("clobTokenIds") or "[]"
    return [str(x) for x in (json.loads(raw) if isinstance(raw, str) else raw)]


def outcome_prices(market: dict[str, Any]) -> list[float]:
    raw = market.get("outcomePrices") or "[]"
    return [float(x) for x in (json.loads(raw) if isinstance(raw, str) else raw)]


class Polymarket:
    def __init__(self, min_interval: float = 0.1):
        self.gamma = JsonClient(GAMMA_URL, min_interval=min_interval)
        self.clob = JsonClient(CLOB_URL, min_interval=min_interval)
        self.data = JsonClient(DATA_URL, min_interval=min_interval)

    # --- Gamma ---------------------------------------------------------------

    def event(self, event_id: int | str) -> dict[str, Any]:
        return self.gamma.get(f"/events/{event_id}")

    def event_by_slug(self, slug: str) -> dict[str, Any]:
        return self.gamma.get(f"/events/slug/{slug}")

    def markets(self, **params) -> list[dict]:
        """Gamma `/markets`. Note `closed` defaults to false since 2026-04-09."""
        return self.gamma.get("/markets", params)

    def search(self, q: str, **params) -> dict[str, Any]:
        return self.gamma.get("/public-search", {"q": q, **params})

    # --- CLOB ----------------------------------------------------------------

    def book(self, token_id: str) -> dict[str, Any]:
        """Current order book only; there is no historical book parameter."""
        return self.clob.get("/book", {"token_id": token_id})

    def clob_prices_history(
        self,
        token_id: str,
        interval: str | None = None,
        fidelity: int | None = None,
        start_ts: int | None = None,
        end_ts: int | None = None,
    ) -> list[dict]:
        """Legacy CLOB route; points are {"t": unix_s, "p": price}. `fidelity` is in minutes."""
        params = {
            "market": token_id,
            "interval": interval,
            "fidelity": fidelity,
            "startTs": start_ts,
            "endTs": end_ts,
        }
        return self.clob.get("/prices-history", params).get("history") or []

    def clob_prices_history_range(
        self, token_id: str, start_ts: int, end_ts: int, fidelity: int = 1, window_days: int = 14
    ) -> list[dict]:
        """Fine-grained history for any range via explicit windows.

        `interval=max` returns nothing below 720-minute fidelity for resolved markets, but
        explicit `startTs`/`endTs` windows of up to ~15 days still return 1-minute points.
        """
        step = window_days * 86_400
        by_ts: dict[int, dict] = {}
        for window_start in range(start_ts, end_ts, step):
            window_end = min(window_start + step, end_ts)
            for point in self.clob_prices_history(
                token_id, fidelity=fidelity, start_ts=window_start, end_ts=window_end
            ):
                by_ts[point["t"]] = point
        return [by_ts[ts] for ts in sorted(by_ts)]

    # --- Data API v2 ---------------------------------------------------------

    def prices_history(
        self,
        token_id: str,
        interval: str | None = None,
        start: int | None = None,
        end: int | None = None,
        as_of: int | None = None,
        bucket_seconds: int | None = None,
        max_pages: int | None = None,
    ) -> list[dict]:
        """Points are {"timestamp", "price", "resolution_seconds"}, oldest first.

        Pass exactly one of `interval`, `start` (+ optional `end`, span <= 15 days) or `as_of`.
        """
        params = {
            "token_id": token_id,
            "interval": interval,
            "start": start,
            "end": end,
            "as_of": as_of,
            "bucket_seconds": bucket_seconds,
        }
        return list(self._paginate_v2("/v2/prices-history", params, max_pages))

    def trades(
        self,
        condition_id: str,
        taker_only: bool = True,
        limit: int = 1000,
        max_pages: int | None = None,
    ) -> Iterator[dict]:
        """Market trade feed, newest first. `taker_only` serves each fill once."""
        params = {
            "condition": condition_id,
            "taker_only": str(taker_only).lower(),
            "limit": limit,
        }
        return self._paginate_v2("/v2/trades", params, max_pages)

    def tokens(self, condition_id: str) -> list[dict]:
        return self.data.get("/v2/tokens", {"condition": condition_id}).get("data") or []

    def resolutions(self, condition_id: str) -> list[dict]:
        return self.data.get("/v2/resolutions", {"condition": condition_id}).get("data") or []

    def _paginate_v2(
        self, path: str, params: dict[str, Any], max_pages: int | None
    ) -> Iterator[dict]:
        cursor, pages = None, 0
        while True:
            body = self.data.get(path, {**params, "cursor": cursor})
            yield from body.get("data") or []
            cursor = (body.get("pagination") or {}).get("next_cursor")
            pages += 1
            if not cursor or (max_pages is not None and pages >= max_pages):
                return
