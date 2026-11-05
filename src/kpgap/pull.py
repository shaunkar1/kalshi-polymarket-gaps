"""Resumable bulk pulls of 1-minute prices and trades into the parquet lake.

Progress is checkpointed per market in data/state/<dataset>_<venue>.json, so an interrupted run
picks up where it stopped. Closed markets are final once pulled after their close; open markets are
refreshed when their last pull is older than `refresh_hours`.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from . import schema
from .http import ApiError
from .kalshi import Kalshi, parse_ts
from .polymarket import Polymarket

ROOT = Path(__file__).resolve().parents[2]
LAKE = ROOT / "data" / "lake"
STATE = ROOT / "data" / "state"


def safe(market_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", market_id)


class Checkpoint:
    def __init__(self, dataset: str, venue: str):
        self.path = STATE / f"{dataset}_{venue}.json"
        self.data: dict[str, dict] = json.loads(self.path.read_text()) if self.path.exists() else {}
        self._lock = threading.Lock()

    def get(self, market_id: str) -> dict:
        return self.data.get(market_id, {})

    def set(self, market_id: str, **fields: Any) -> None:
        with self._lock:
            self.data[market_id] = {**self.data.get(market_id, {}), **fields}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data))
            tmp.replace(self.path)

    def needs_pull(self, market_id: str, is_open: bool, refresh_hours: float, close_ts: Any = None) -> bool:
        entry = self.get(market_id)
        if entry.get("status") != "done":
            return True
        pulled = datetime.fromisoformat(entry["pulled_at"])
        if not is_open:  # a market that closed after its last pull still needs the final stretch
            return close_ts is not None and close_ts > pulled
        return datetime.now(timezone.utc) - pulled > timedelta(hours=refresh_hours)


def _f(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)


def _ohlc_close(candle: dict, group: str) -> float | None:
    ohlc = candle.get(group) or {}
    return _f(ohlc.get("close_dollars", ohlc.get("close")))


def kalshi_candle_rows(market_id: str, candles: list[dict]) -> list[dict]:
    rows = []
    for c in candles:
        bid, ask = _ohlc_close(c, "yes_bid"), _ohlc_close(c, "yes_ask")
        quoted = bid is not None and ask is not None and 0 < bid <= ask < 1
        rows.append({
            "venue": "kalshi",
            "market_id": market_id,
            "ts": datetime.fromtimestamp(c["end_period_ts"], timezone.utc),
            "yes_bid": bid if bid else None,
            "yes_ask": ask if ask is not None and ask < 1 else None,
            "mid": (bid + ask) / 2 if quoted else None,
            "last": _ohlc_close(c, "price"),
            "volume": _f(c.get("volume_fp", c.get("volume"))),
            "open_interest": _f(c.get("open_interest_fp", c.get("open_interest"))),
            "source": "kalshi_candles",
        })
    return rows


def kalshi_active_span(k: Kalshi, m: pd.Series, start: int, end: int, historical: bool) -> tuple[int, int] | None:
    """Trim the 1-minute pull to days with trades or quotes, found from daily candles (one cheap call)."""
    daily = k.candlesticks_range(m.market_id, start, end, 1440, series_ticker=m.series_id, historical=historical)
    active = [
        c["end_period_ts"] for c in daily
        if (_f(c.get("volume_fp", c.get("volume"))) or 0) > 0 or (_ohlc_close(c, "yes_bid") or 0) > 0
    ]
    if not active:
        return None
    return max(start, active[0] - 2 * 86_400), min(end, active[-1] + 86_400)


def pull_kalshi_prices(k: Kalshi, m: pd.Series) -> pd.DataFrame:
    start = int(m.open_ts.timestamp())
    end = int(min(m.close_ts, pd.Timestamp.now(tz="UTC")).timestamp())
    tiers = [m.source_tier == "historical", m.source_tier != "historical"]
    for historical in tiers:
        try:
            span = kalshi_active_span(k, m, start, end, historical)
            if span is None:
                return schema.frame([], schema.PRICES_1M)
            candles = k.candlesticks_range(m.market_id, *span, 1, series_ticker=m.series_id, historical=historical)
            return schema.frame(kalshi_candle_rows(m.market_id, candles), schema.PRICES_1M)
        except ApiError as err:
            if err.status != 404:
                raise
    raise ApiError(404, m.market_id, "market not found in either tier")


def pull_pm_prices(pm: Polymarket, m: pd.Series) -> pd.DataFrame:
    start = int(m.open_ts.timestamp())
    end = int(min(m.close_ts, pd.Timestamp.now(tz="UTC")).timestamp())
    points = pm.clob_prices_history_range(m.yes_token_id, start, end, fidelity=1)
    rows = [{
        "venue": "polymarket",
        "market_id": m.market_id,
        "ts": datetime.fromtimestamp(p["t"], timezone.utc),
        "mid": float(p["p"]),
        "source": "pm_clob_prices_history",
    } for p in points]
    return schema.frame(rows, schema.PRICES_1M)


def _client(venue: str, workers: int) -> Kalshi | Polymarket:
    """Per-worker client; spacing scales with worker count to keep the total request rate fixed
    (~12/s on Kalshi, ~20/s on Polymarket, both well under the published limits)."""
    return Kalshi(min_interval=workers / 12) if venue == "kalshi" else Polymarket(min_interval=workers / 20)


def _run_parallel(todo: list, work: Callable[[Any, Any], None], venue: str, workers: int) -> None:
    local = threading.local()

    def task(m: Any) -> None:
        if not hasattr(local, "client"):
            local.client = _client(venue, workers)
        work(local.client, m)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(task, todo))


def run_prices(venue: str, markets: pd.DataFrame, refresh_hours: float = 12, workers: int = 6, log: Callable = print) -> None:
    ckpt = Checkpoint("prices_1m", venue)
    fetch = pull_kalshi_prices if venue == "kalshi" else pull_pm_prices
    todo = [m for m in markets.itertuples() if ckpt.needs_pull(m.market_id, m.status == "open", refresh_hours, m.close_ts)]
    log(f"{venue} prices: {len(todo)} of {len(markets)} markets to pull with {workers} workers")
    counter = iter(range(1, len(todo) + 1))

    def work(client: Any, m: Any) -> None:
        started = time.monotonic()
        try:
            df = fetch(client, pd.Series(m._asdict()))
        except Exception as err:  # record and move on; the next run retries it
            ckpt.set(m.market_id, status="error", error=f"{type(err).__name__}: {str(err)[:200]}")
            log(f"  {m.market_id} ERROR {type(err).__name__}: {str(err)[:120]}")
            return
        schema.write(df, LAKE / "prices_1m" / venue / f"{safe(m.market_id)}.parquet", schema.PRICES_1M)
        ckpt.set(m.market_id, status="done", rows=len(df), pulled_at=datetime.now(timezone.utc).isoformat())
        i = next(counter)
        if i % 25 == 0 or time.monotonic() - started > 60:
            log(f"  [{i}/{len(todo)}] {m.market_id}: {len(df)} rows ({time.monotonic() - started:.0f}s)")

    _run_parallel(todo, work, venue, workers)


# --- trades ------------------------------------------------------------------


def kalshi_trade_rows(market_id: str, trades: list[dict], source: str) -> list[dict]:
    return [{
        "venue": "kalshi",
        "market_id": market_id,
        "trade_id": t["trade_id"],
        "ts": datetime.fromtimestamp(parse_ts(t["created_time"]), timezone.utc),
        "yes_price": _f(t.get("yes_price_dollars")),
        "size": _f(t.get("count_fp", t.get("count"))),
        "taker_side": {"yes": "buy_yes", "no": "sell_yes"}.get(t.get("taker_side"), "unknown"),
        "source": source,
    } for t in trades]


def pm_trade_rows(market_id: str, yes_token: str, trades: list[dict]) -> list[dict]:
    rows = []
    for t in trades:
        is_yes = str(t.get("token_id")) == yes_token
        price = _f(t.get("price"))
        buy = t.get("side") == "BUY"
        rows.append({
            "venue": "polymarket",
            "market_id": market_id,
            "trade_id": f"{t.get('transaction_hash')}:{t.get('token_id')}:{t.get('proxy_wallet')}:{t.get('size')}",
            "ts": datetime.fromtimestamp(int(t["timestamp"]), timezone.utc),
            "yes_price": price if is_yes else (None if price is None else round(1 - price, 6)),
            "size": _f(t.get("size")),
            "taker_side": "buy_yes" if buy == is_yes else "sell_yes",
            "source": "pm_data_v2",
        })
    return rows


def run_trades(venue: str, markets: pd.DataFrame, max_pages: int, refresh_hours: float = 24, workers: int = 2,
               log: Callable = print) -> None:
    """Pages newest-first; each block of pages becomes one part file, and the cursor is checkpointed."""
    ckpt = Checkpoint("trades", venue)
    todo = [m for m in markets.itertuples() if ckpt.needs_pull(m.market_id, m.status == "open", refresh_hours, m.close_ts)]
    log(f"{venue} trades: {len(todo)} of {len(markets)} markets to pull with {workers} workers")
    counter = iter(range(1, len(todo) + 1))

    def work(client: Any, m: Any) -> None:
        out_dir = LAKE / "trades" / venue / safe(m.market_id)
        try:
            n = _pull_trades_market(venue, client, m, ckpt, out_dir, max_pages)
            log(f"  [{next(counter)}/{len(todo)}] {m.market_id}: {n} trades")
        except Exception as err:
            ckpt.set(m.market_id, status="error", error=f"{type(err).__name__}: {str(err)[:200]}")
            log(f"  {m.market_id} ERROR {type(err).__name__}: {str(err)[:120]}")

    _run_parallel(todo, work, venue, workers)


def _pull_trades_market(venue: str, client: Any, m: Any, ckpt: Checkpoint, out_dir: Path, max_pages: int) -> int:
    entry = ckpt.get(m.market_id)
    if entry.get("status") == "done":  # refreshing an open market: start over
        entry = {}
        for f in out_dir.glob("part-*.parquet"):
            f.unlink()
    streams = ["live", "historical"] if venue == "kalshi" else ["v2"]
    stream_i, cursor, part, pages = entry.get("stream_i", 0), entry.get("cursor"), entry.get("part", 0), entry.get("pages", 0)
    total = entry.get("rows", 0)
    while stream_i < len(streams) and pages < max_pages:
        rows, block = [], 0
        while block < 20 and pages < max_pages:
            if venue == "kalshi":
                path = "/historical/trades" if streams[stream_i] == "historical" else "/markets/trades"
                body = client.http.get(path, {"ticker": m.market_id, "limit": 1000, "cursor": cursor})
                rows += kalshi_trade_rows(m.market_id, body.get("trades") or [], f"kalshi_{streams[stream_i][:4]}")
                cursor = body.get("cursor") or None
            else:
                body = client.data.get("/v2/trades", {"condition": m.market_id, "limit": 1000, "taker_only": "true", "cursor": cursor})
                rows += pm_trade_rows(m.market_id, m.yes_token_id, body.get("data") or [])
                cursor = (body.get("pagination") or {}).get("next_cursor")
            pages, block = pages + 1, block + 1
            if not cursor:
                break
        if rows:
            df = schema.frame(rows, schema.TRADES)
            schema.write(df, out_dir / f"part-{part:05d}.parquet", schema.TRADES)
            part, total = part + 1, total + len(df)
        if not cursor:
            stream_i, cursor = stream_i + 1, None
        ckpt.set(m.market_id, status="partial", stream_i=stream_i, cursor=cursor, part=part, pages=pages, rows=total)
    complete = stream_i >= len(streams)
    ckpt.set(m.market_id, status="done", truncated=not complete, rows=total,
             pulled_at=datetime.now(timezone.utc).isoformat())
    return total
