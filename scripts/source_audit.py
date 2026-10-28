"""Source audit: test-pull matched Kalshi/Polymarket pairs and record what each endpoint returns.

    uv run python scripts/source_audit.py [--max-trade-pages N]

Writes data/audit/results.json (machine-readable) and data/audit/results.md (one table per
pair). docs/data_sources.md summarises these results.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from kpgap import cryptohouse
from kpgap.http import ApiError
from kpgap.kalshi import CANDLE_INTERVALS, Kalshi, parse_ts
from kpgap.polymarket import Polymarket, outcome_prices, outcome_token_ids, parse_gamma_ts

OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "audit"
DAY = 86_400


@dataclass(frozen=True)
class Pair:
    key: str
    label: str
    kalshi_series: str
    kalshi_event: str
    kalshi_ticker: str
    pm_event_slug: str
    pm_question: str  # substring that picks the matched market out of the Polymarket event
    pm_duplicate_event_ids: tuple[int, ...] = ()


PAIRS = [
    Pair(
        key="fomc_2026_09",
        label="Sept 2026 FOMC decision, 'hike 25bp' leg",
        kalshi_series="KXFEDDECISION",
        kalshi_event="KXFEDDECISION-26SEP",
        kalshi_ticker="KXFEDDECISION-26SEP-H25",
        pm_event_slug="fed-decision-in-september-762",
        pm_question="increase interest rates by 25 bps",
        pm_duplicate_event_ids=(432066,),
    ),
    Pair(
        key="pres_2024",
        label="2024 presidential election, Trump wins",
        kalshi_series="PRES",
        kalshi_event="PRES-2024",
        kalshi_ticker="PRES-2024-DJT",
        pm_event_slug="presidential-election-winner-2024",
        pm_question="Donald Trump win",
    ),
    Pair(
        key="shutdown_2025_10",
        label="US government shutdown on/by Oct 1, 2025",
        kalshi_series="KXGOVSHUT",
        kalshi_event="KXGOVSHUT-25OCT01",
        kalshi_ticker="KXGOVSHUT-25OCT01",
        pm_event_slug="us-government-shutdown-by-october-1",
        pm_question="shutdown",
    ),
]

# Open markets used to confirm that live order books and fine-grained live history work.
LIVE_KALSHI_TICKER = "KXFEDDECISION-26DEC-H0"
LIVE_PM_SEARCH = ("fed decision in december", "no change")


@dataclass
class Probe:
    pair: str
    venue: str
    endpoint: str
    variant: str = ""
    ok: bool = False
    status: int | None = None
    n: int | None = None
    first_ts: int | None = None
    last_ts: int | None = None
    median_step_s: float | None = None
    note: str = ""
    seconds: float = 0.0


class Recorder:
    def __init__(self) -> None:
        self.probes: list[Probe] = []

    def run(self, pair: str, venue: str, endpoint: str, variant: str, fn: Callable[[Probe], Any]) -> Any:
        """Call fn(probe); fn fills in counts/timestamps. API errors are recorded, not raised."""
        probe = Probe(pair, venue, endpoint, variant)
        started = time.monotonic()
        result = None
        try:
            result = fn(probe)
            probe.status = 200
            probe.ok = probe.n is None or probe.n > 0
        except ApiError as err:
            probe.status, probe.note = err.status, err.body[:240]
        except Exception as err:  # network errors, schema surprises
            probe.note = f"{type(err).__name__}: {err}"[:240]
        probe.seconds = round(time.monotonic() - started, 2)
        self.probes.append(probe)
        print(
            f"[{pair}] {venue:10} {endpoint} ({variant}) -> "
            f"{'OK' if probe.ok else 'EMPTY/FAIL'} status={probe.status} n={probe.n} "
            f"{fmt(probe.first_ts)}..{fmt(probe.last_ts)} {probe.note[:90]}",
            flush=True,
        )
        return result


def fmt(ts: int | None) -> str:
    if ts is None:
        return "-"
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def summarize(probe: Probe, timestamps: list[int]) -> None:
    ts = sorted(timestamps)
    probe.n = len(ts)
    if ts:
        probe.first_ts, probe.last_ts = ts[0], ts[-1]
    if len(ts) > 1:
        probe.median_step_s = statistics.median(b - a for a, b in zip(ts, ts[1:]))


def count(probe: Probe, rows: list) -> list:
    probe.n = len(rows)
    return rows


# --- Kalshi ------------------------------------------------------------------


def candle_value(candle: dict, group: str) -> str | None:
    """Close of a candle's OHLC group. Live candles use `close_dollars`, historical ones `close`."""
    ohlc = candle.get(group) or {}
    return ohlc.get("close_dollars", ohlc.get("close"))


def kalshi_earliest_trade(k: Kalshi, ticker: str, lo: int, hi: int, historical: bool) -> int | None:
    """Earliest trade time via binary search on `max_ts` (trades come newest-first)."""

    def any_at_or_before(ts: int) -> bool:
        page = k.trades(ticker, max_ts=ts, historical=historical, limit=1, max_pages=1)
        return next(page, None) is not None

    if not any_at_or_before(hi):
        return None
    while hi - lo > 3600:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if any_at_or_before(mid) else (mid, hi)
    window = k.trades(ticker, min_ts=lo, max_ts=hi, historical=historical, max_pages=10)
    return min(parse_ts(t["created_time"]) for t in window)


def audit_kalshi(rec: Recorder, k: Kalshi, pair: Pair, max_trade_pages: int) -> dict[str, Any]:
    def probe(endpoint: str, variant: str, fn: Callable[[Probe], Any]) -> Any:
        return rec.run(pair.key, "kalshi", endpoint, variant, fn)

    def event(p: Probe) -> dict:
        body = k.event(pair.kalshi_event)
        nested = (body.get("event") or {}).get("markets") or body.get("markets") or []
        p.n = len(nested)
        return body

    probe("GET /events/{event_ticker}", "with_nested_markets=true", event)
    for historical in (False, True):
        prefix = "/historical" if historical else ""
        probe(
            f"GET {prefix}/markets",
            f"event_ticker={pair.kalshi_event}",
            lambda p, h=historical: count(p, k.markets(historical=h, event_ticker=pair.kalshi_event)),
        )
        probe(
            f"GET {prefix}/markets/{{ticker}}",
            pair.kalshi_ticker,
            lambda p, h=historical: k.market(pair.kalshi_ticker, historical=h),
        )

    market, tier = k.market_any_tier(pair.kalshi_ticker)
    open_ts, close_ts = parse_ts(market["open_time"]), parse_ts(market["close_time"])
    meta = {
        "ticker": pair.kalshi_ticker,
        "tier": tier,
        "title": market.get("title"),
        "open_ts": open_ts,
        "close_ts": close_ts,
        "settlement_ts": parse_ts(market["settlement_ts"]) if market.get("settlement_ts") else None,
        "result": market.get("result"),
        "volume": market.get("volume_fp", market.get("volume")),
    }

    trade_ranges: dict[str, tuple[int | None, int | None]] = {}
    for historical in (False, True):
        endpoint = "GET /historical/trades" if historical else "GET /markets/trades"

        def trades(p: Probe, h: bool = historical) -> None:
            rows = k.trades(pair.kalshi_ticker, historical=h, max_pages=max_trade_pages)
            summarize(p, [parse_ts(t["created_time"]) for t in rows])
            if p.n and p.n >= max_trade_pages * 1000:
                p.first_ts = kalshi_earliest_trade(k, pair.kalshi_ticker, open_ts - DAY, int(time.time()), h)
                p.note = (
                    f"paging stopped at {max_trade_pages} pages (newest {p.n} trades); "
                    "first_ts found by binary search on max_ts; median gap is for the paged trades"
                )
            trade_ranges[endpoint] = (p.first_ts, p.last_ts)

        probe(endpoint, f"ticker, limit=1000, up to {max_trade_pages} pages", trades)
    meta["trade_ranges"] = trade_ranges

    span_days = (close_ts - open_ts) / DAY
    for historical in (False, True):
        endpoint = (
            "GET /historical/markets/{ticker}/candlesticks"
            if historical
            else "GET /series/{series}/markets/{ticker}/candlesticks"
        )
        for interval in CANDLE_INTERVALS:
            windows = [(f"full life ({span_days:.0f}d)", open_ts, close_ts)]
            if interval == 1:
                windows.append(("last 3 days", close_ts - 3 * DAY, close_ts))
            for window_name, start, end in windows:

                def candles(p: Probe, h=historical, iv=interval, s=start, e=end) -> None:
                    rows = k.candlesticks(
                        pair.kalshi_ticker, s, e, iv, series_ticker=pair.kalshi_series, historical=h
                    )
                    summarize(p, [c["end_period_ts"] for c in rows])
                    traded = sum(candle_value(c, "price") is not None for c in rows)
                    quoted = sum(candle_value(c, "yes_bid") is not None for c in rows)
                    expected = int((e - s) / (iv * 60))
                    p.note = (
                        f"{traded} candles with trades, {quoted} with yes_bid/yes_ask OHLC; "
                        f"window holds ~{expected} periods"
                    )

                probe(endpoint, f"period_interval={interval}, {window_name}", candles)

        probe(
            endpoint,
            "period_interval=1, full life chunked into <=5000-candle requests",
            lambda p, h=historical: summarize(
                p,
                [
                    c["end_period_ts"]
                    for c in k.candlesticks_range(
                        pair.kalshi_ticker, open_ts, close_ts, 1, series_ticker=pair.kalshi_series, historical=h
                    )
                ],
            ),
        )

    probe("GET /markets/{ticker}/orderbook", "settled market", lambda p: kalshi_book(p, k, pair.kalshi_ticker))
    return meta


def kalshi_book(p: Probe, k: Kalshi, ticker: str) -> None:
    body = k.orderbook(ticker)
    sides = body.get("orderbook_fp") or body.get("orderbook") or {}
    p.n = sum(len(levels or []) for levels in sides.values())
    p.note = "bids only (asks implied as 1 - opposite bid); " + ", ".join(
        f"{side}: {len(levels or [])} levels" for side, levels in sides.items()
    )


# --- Polymarket --------------------------------------------------------------


def audit_polymarket(rec: Recorder, pm: Polymarket, pair: Pair, max_trade_pages: int) -> dict[str, Any]:
    def probe(endpoint: str, variant: str, fn: Callable[[Probe], Any]) -> Any:
        return rec.run(pair.key, "polymarket", endpoint, variant, fn)

    def load_event(p: Probe) -> dict:
        body = pm.event_by_slug(pair.pm_event_slug)
        count(p, body.get("markets") or [])
        return body

    event = probe("GET gamma /events/slug/{slug}", pair.pm_event_slug, load_event)
    if not event:
        return {}
    market = next(m for m in event["markets"] if pair.pm_question.lower() in m["question"].lower())
    yes_token = outcome_token_ids(market)[0]
    condition = market["conditionId"]
    start_ts = parse_gamma_ts(market.get("startDate") or market["createdAt"])
    close_ts = parse_gamma_ts(market.get("closedTime") or market["endDate"])
    meta = {
        "question": market["question"],
        "slug": market["slug"],
        "event_id": event["id"],
        "condition_id": condition,
        "yes_token": yes_token,
        "version": market.get("version"),
        "neg_risk": market.get("negRisk"),
        "start_ts": start_ts,
        "end_date_ts": parse_gamma_ts(market["endDate"]),
        "closed_ts": close_ts,
        "outcome_prices": outcome_prices(market),
        "volume": market.get("volumeNum"),
    }

    probe("GET gamma /markets", "slug=<market>, default filters", lambda p: count(p, pm.markets(slug=market["slug"])))
    probe(
        "GET gamma /markets",
        "slug=<market>, closed=true",
        lambda p: count(p, pm.markets(slug=market["slug"], closed="true")),
    )
    probe(
        "GET gamma /markets/keyset",
        "slug=<market>, closed=true",
        lambda p: count(p, pm.gamma.get("/markets/keyset", {"slug": market["slug"], "closed": "true"}).get("markets") or []),
    )

    for duplicate_id in pair.pm_duplicate_event_ids:

        def duplicate(p: Probe, event_id: int = duplicate_id) -> None:
            dup = pm.event(event_id)
            winners = [m["question"] for m in dup["markets"] if outcome_prices(m)[:1] == [1.0]]
            volume = dup.get("volume") or 0
            p.n = len(dup["markets"])
            p.note = f"same title as main event; volume ${volume:,.0f}; Gamma 'Yes'=1 on: {winners}"

        probe("GET gamma /events/{id}", f"duplicate event {duplicate_id}", duplicate)

    for fidelity in (1, 5, 30, 60, 180, 360, 720, 1440):
        probe(
            "GET clob /prices-history",
            f"interval=max, fidelity={fidelity}m",
            lambda p, f=fidelity: summarize(p, [x["t"] for x in pm.clob_prices_history(yes_token, interval="max", fidelity=f)]),
        )
    def clob_window(p: Probe, start: int, end: int, fidelity: int) -> None:
        points = pm.clob_prices_history(yes_token, fidelity=fidelity, start_ts=start, end_ts=end)
        summarize(p, [x["t"] for x in points])
        p.note = f"{len({x['p'] for x in points})} distinct prices"

    for days, fidelity in ((7, 1), (15, 1), (16, 1), (21, 1), (7, 60)):
        probe(
            "GET clob /prices-history",
            f"startTs/endTs = last {days}d before close, fidelity={fidelity}m",
            lambda p, d=days, f=fidelity: clob_window(p, close_ts - d * DAY, close_ts, f),
        )
    probe(
        "GET clob /prices-history",
        "startTs/endTs = first 7d after start, fidelity=1m",
        lambda p: clob_window(p, start_ts, start_ts + 7 * DAY, 1),
    )
    probe(
        "GET clob /prices-history",
        "fidelity=1m, full life chunked into 14d windows",
        lambda p: summarize(p, [x["t"] for x in pm.clob_prices_history_range(yes_token, start_ts, close_ts)]),
    )

    def v2_history(p: Probe, **params) -> None:
        points = pm.prices_history(yes_token, **params)
        summarize(p, [x["timestamp"] for x in points])
        p.note = f"resolution_seconds={sorted({x.get('resolution_seconds') for x in points})}"

    probe("GET data /v2/prices-history", "interval=max, bucket omitted", lambda p: v2_history(p, interval="max"))
    for bucket in (600, 1800, 3600, 10800, 43200, 86400):
        probe(
            "GET data /v2/prices-history",
            f"interval=max, bucket_seconds={bucket}",
            lambda p, b=bucket: v2_history(p, interval="max", bucket_seconds=b),
        )
    window_start = close_ts - 14 * DAY
    for bucket in (None, 60, 300, 1800, 10800):
        probe(
            "GET data /v2/prices-history",
            f"start/end = last 14d before close, bucket_seconds={bucket or 'omitted'}",
            lambda p, b=bucket: v2_history(p, start=window_start, end=close_ts, bucket_seconds=b),
        )
    probe("GET data /v2/prices-history", "as_of=close", lambda p: v2_history(p, as_of=close_ts))

    probe("GET clob /book", "resolved Yes token", lambda p: pm.book(yes_token))

    def trades(p: Probe) -> None:
        rows = list(pm.trades(condition, max_pages=max_trade_pages))
        summarize(p, [r["timestamp"] for r in rows])
        reached_start = p.first_ts is not None and p.first_ts - start_ts < 2 * DAY
        exhausted = len(rows) < max_trade_pages * 1000
        p.note = (
            f"{'cursor exhausted' if exhausted else f'stopped at {max_trade_pages} pages'}; "
            f"oldest trade {'is' if reached_start else 'is NOT'} within 2d of market start"
        )

    probe("GET data /v2/trades", f"condition, taker_only, up to {max_trade_pages} pages", trades)
    probe(
        "GET data /trades (v1)",
        "market=<condition>, limit=5",
        lambda p: count(p, pm.data.get("/trades", {"market": condition, "limit": 5})),
    )
    probe("GET data /v2/tokens", "condition", lambda p: count(p, pm.tokens(condition)))

    def resolutions(p: Probe) -> None:
        rows = count(p, pm.resolutions(condition))
        if rows:
            r = rows[0]
            p.note = f"status={r.get('status')} price={r.get('price')} disputed={r.get('was_disputed')}"

    probe("GET data /v2/resolutions", "condition", resolutions)

    def onchain(p: Probe) -> None:
        summary = cryptohouse.fills_summary(yes_token)
        p.n, p.first_ts, p.last_ts = summary["n"], summary["first_ts"] or None, summary["last_ts"] or None

    probe("SQL cryptohouse polymarket.orders_filled", "fills touching Yes token", onchain)
    return meta


# --- live references -----------------------------------------------------------


def audit_live(rec: Recorder, k: Kalshi, pm: Polymarket) -> None:
    def probe(venue: str, endpoint: str, variant: str, fn: Callable[[Probe], Any]) -> Any:
        return rec.run("live_reference", venue, endpoint, variant, fn)

    probe(
        "kalshi",
        "GET /markets/{ticker}/orderbook",
        LIVE_KALSHI_TICKER,
        lambda p: kalshi_book(p, k, LIVE_KALSHI_TICKER),
    )
    now = int(time.time())
    probe(
        "kalshi",
        "GET /series/{series}/markets/{ticker}/candlesticks",
        f"{LIVE_KALSHI_TICKER}, period_interval=1, last 1d",
        lambda p: summarize(
            p, [c["end_period_ts"] for c in k.candlesticks(LIVE_KALSHI_TICKER, now - DAY, now, 1, series_ticker="KXFEDDECISION")]
        ),
    )

    query, outcome = LIVE_PM_SEARCH
    found = pm.search(query, events_status="active", limit_per_type=10)
    events = sorted(found.get("events") or [], key=lambda e: float(e.get("volume") or 0), reverse=True)
    market = next(
        (m for e in events for m in e.get("markets") or [] if outcome in m["question"].lower() and not m.get("closed")),
        None,
    )
    if market is None:
        print(f"[live_reference] no open Polymarket market for {LIVE_PM_SEARCH}")
        return
    token = outcome_token_ids(market)[0]

    def pm_book(p: Probe) -> None:
        body = pm.book(token)
        p.n = len(body.get("bids") or []) + len(body.get("asks") or [])
        p.note = f"{market['slug']}: {len(body.get('bids') or [])} bid / {len(body.get('asks') or [])} ask levels; timestamp={body.get('timestamp')}"

    probe("polymarket", "GET clob /book", "open Dec 2026 'no change' token", pm_book)
    probe(
        "polymarket",
        "GET clob /prices-history",
        "open market, interval=1d, fidelity=1m",
        lambda p: summarize(p, [x["t"] for x in pm.clob_prices_history(token, interval="1d", fidelity=1)]),
    )
    probe(
        "polymarket",
        "GET data /v2/prices-history",
        "open market, interval=1d, bucket_seconds=60",
        lambda p: summarize(p, [x["timestamp"] for x in pm.prices_history(token, interval="1d", bucket_seconds=60)]),
    )


# --- output ------------------------------------------------------------------


def write_markdown(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Source audit raw results",
        "",
        f"Generated {report['generated_at']} by `scripts/source_audit.py`. Times are UTC.",
        f"Kalshi historical cutoff at run time: `{json.dumps(report['kalshi_cutoff'])}`.",
        f"CryptoHouse `polymarket.orders_filled` range: {fmt(report['cryptohouse_range'].get('first_ts'))} "
        f"to {fmt(report['cryptohouse_range'].get('last_ts'))} ({report['cryptohouse_range'].get('n')} rows).",
        "",
    ]
    for key, meta in report["pairs"].items():
        lines += [f"## {key}: {meta['label']}", ""]
        k, p = meta.get("kalshi") or {}, meta.get("polymarket") or {}
        if k:
            lines.append(
                f"- Kalshi `{k['ticker']}` ({k['tier']} tier): open {fmt(k['open_ts'])}, close {fmt(k['close_ts'])}, "
                f"result `{k['result']}`, volume {k['volume']}"
            )
        if p:
            lines.append(
                f"- Polymarket `{p['slug']}` ({p['version']}, negRisk={p['neg_risk']}): start {fmt(p['start_ts'])}, "
                f"closed {fmt(p['closed_ts'])}, outcomePrices {p['outcome_prices']}, volume {p['volume']}"
            )
        lines.append("")
        lines += _probe_table([pr for pr in report["probes"] if pr["pair"] == key])
    lines += ["## live_reference", ""] + _probe_table([pr for pr in report["probes"] if pr["pair"] == "live_reference"])
    path.write_text("\n".join(lines) + "\n")


def _probe_table(probes: list[dict]) -> list[str]:
    rows = [
        "| venue | endpoint | variant | ok | status | n | first | last | median step (s) | note |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for pr in probes:
        note = pr["note"].replace("|", "/").replace("\n", " ")
        rows.append(
            f"| {pr['venue']} | `{pr['endpoint']}` | {pr['variant']} | {'yes' if pr['ok'] else 'no'} | "
            f"{pr['status']} | {pr['n']} | {fmt(pr['first_ts'])} | {fmt(pr['last_ts'])} | "
            f"{pr['median_step_s'] if pr['median_step_s'] is not None else '-'} | {note} |"
        )
    return rows + [""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--max-trade-pages", type=int, default=100, help="trade pages (1000 rows each) per endpoint")
    args = parser.parse_args()

    rec, k, pm = Recorder(), Kalshi(), Polymarket()
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "kalshi_cutoff": k.cutoff(),
        "cryptohouse_range": cryptohouse.table_range(),
        "pairs": {},
    }
    for pair in PAIRS:
        report["pairs"][pair.key] = {
            "label": pair.label,
            "kalshi": audit_kalshi(rec, k, pair, args.max_trade_pages),
            "polymarket": audit_polymarket(rec, pm, pair, args.max_trade_pages),
        }
    audit_live(rec, k, pm)
    report["probes"] = [asdict(p) for p in rec.probes]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    write_markdown(OUT_DIR / "results.md", report)
    print(f"wrote {OUT_DIR / 'results.json'} and results.md ({len(rec.probes)} probes)")


if __name__ == "__main__":
    main()
