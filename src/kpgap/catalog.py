"""Market catalog: every Kalshi and Polymarket market in the study's four categories.

Scope rules (kept deliberately explicit so they can be cited in the write-up):
- fed: Kalshi Economics series tagged Fed / Interest rates; Polymarket tags fed-rates, fed, fomc,
  interest-rates. Markets closing on or after 2024-01-01.
- cpi: Kalshi US CPI series (headline, core, components; no PCE, Truflation or foreign CPI);
  Polymarket tags cpi, inflation, us-inflation filtered to US CPI titles. Closing >= 2024-01-01.
- shutdown: series / events whose title mentions a government shutdown. Closing >= 2024-01-01.
- election: US general elections of 2024 and the 2026 midterms only: president, popular vote,
  House/Senate control and races, governors. Primaries, combos, margins, turnout, exit polls,
  AP-call timing, "will X run" and international elections are excluded. Kalshi events must
  carry a -24/-2024/-26/-2026 suffix (Kalshi closes 2026 race markets in late 2027);
  Polymarket markets must close in 2024-01-01..2025-03-01 or 2026-01-01..2028-01-01.
Polymarket discovery uses tags plus keyword search, since some events (e.g. shutdowns) are untagged.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from .kalshi import Kalshi, parse_ts
from .polymarket import Polymarket, outcome_prices, outcome_token_ids, parse_gamma_ts

START_2024 = datetime(2024, 1, 1, tzinfo=timezone.utc)
ELECTION_WINDOWS = [
    (datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2025, 3, 1, tzinfo=timezone.utc)),
    (datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2028, 1, 1, tzinfo=timezone.utc)),
]
KALSHI_ELECTION_EVENT = re.compile(r"-(20)?(24|26)$")

FOREIGN = re.compile(
    r"argentin|brazil|canad|china|chinese|euro|germany|france|french|ital|japan|uk\b|u\.k\.|-uk-|united kingdom|"
    r"britain|russia|turkey|iran|south africa|colombia|mexic|india|australia|korea|israel|"
    r"nigeria|chile|peru|bolivia|bulgaria|czech|poland|romania|hungar|venezuela|ecuador|"
    r"philippin|taiwan|thailand|portugal|spain|netherlands|dutch|ireland|scotland|wales|"
    r"singapore|swiss|sweden|norway|denmark|finland|new zealand|cameroon|cape verde|costa rica|"
    r"honduras|guatemala|el salvador|uruguay|paraguay|ukrain|georgia \(country\)|kenya|ghana|"
    r"bank of england|\becb\b|\bboj\b|\bboe\b",
    re.I,
)
ELECTION_EXCLUDE = re.compile(
    r"primary|primaries|combo|margin|turnout|exit poll|ap call|closest|closer|announce|\brun\b|"
    r"nominee|nomination|debate|seat count|how many|sweep|outperform|matchup|dissent|cabinet|"
    r"speaker|leader|caucus|mayor|state senate|state house|lieutenant|attorney general|"
    r"secretary of state|ballot|referendum|proposition|recount|concede|inaugurat|impeach",
    re.I,
)
ELECTION_INCLUDE = re.compile(
    r"president|popular vote|electoral|house|senate|congress|governor|midterm|balance of power",
    re.I,
)
KALSHI_US_ELECTION_TICKER = re.compile(
    r"^(KX)?("
    r"PRES|PRESPARTY|PRESPARTYFULL|PRESPARTY(STATE-)?[A-Z]{2}\d?|POPVOTE|ECPOPVOTE"
    r"|CONTROLH|CONTROLS|HOUSE|SENATE|POWER"
    r"|SENATE[A-Z]{2}|HOUSE[A-Z]{2}(\d+|AL)|HOUSEPARTY-[A-Z]{2}\d+|HOUSERACE"
    r"|GOVPARTY-?[A-Z]{2}|GOV[A-Z]{2}"
    r")$"
)


def _in_windows(ts: datetime | None, windows: list[tuple[datetime, datetime]]) -> bool:
    return ts is not None and any(lo <= ts < hi for lo, hi in windows)


def _dt(ts: int | None) -> datetime | None:
    return datetime.fromtimestamp(ts, timezone.utc) if ts else None


# --- Kalshi ------------------------------------------------------------------


def kalshi_series_category(series: dict[str, Any]) -> str | None:
    ticker, title = series["ticker"], series.get("title") or ""
    tags = set(series.get("tags") or [])
    category = series.get("category")
    if "combo" in title.lower() or any("Combo" in t for t in tags):
        return None
    if category == "Politics" and re.search(r"shut ?downs?", title, re.I):
        if not re.search(r"\bai\b|kill switch|central bank", title, re.I):
            return "shutdown"
    if category == "Economics" and tags & {"Fed", "Interest rates"} and not FOREIGN.search(title + " " + " ".join(tags)):
        if re.search(r"fed|fomc|rate|dot plot", title, re.I) and not re.search(
            r"atlanta|tweets|treasury|dollar|fedwatch", title, re.I
        ):
            return "fed"
    if category == "Economics" and "Inflation" in tags and re.search(r"\bcpi\b|inflation", title, re.I):
        if not FOREIGN.search(title + " " + " ".join(tags)) and not re.search(
            r"truflation|pce|ppi|wage|chicago|argentin", title + ticker, re.I
        ):
            return "cpi"
    if category in ("Elections", "Politics") and KALSHI_US_ELECTION_TICKER.match(ticker):
        if tags & {"International elections", "International", "Foreign Elections", "Primaries"}:
            return None
        if not FOREIGN.search(title):
            return "election"
    return None


def _kalshi_status(status: str | None) -> str:
    if status in ("settled", "finalized"):
        return "settled"
    if status in ("active", "initialized", "unopened", "open"):
        return "open"
    return "closed"


def kalshi_rows(k: Kalshi, series: dict[str, Any], category: str, pulled_at: datetime) -> Iterator[dict]:
    seen: set[str] = set()
    for historical in (False, True):
        for m in k.markets(historical=historical, series_ticker=series["ticker"]):
            if m["ticker"] in seen:
                continue
            seen.add(m["ticker"])
            close = _dt(parse_ts(m["close_time"])) if m.get("close_time") else None
            if category == "election":
                if not KALSHI_ELECTION_EVENT.search(m.get("event_ticker") or ""):
                    continue
            elif close is None or close < START_2024:
                continue
            result = {"yes": 1.0, "no": 0.0}.get(m.get("result") or "")
            yield {
                "venue": "kalshi",
                "market_id": m["ticker"],
                "event_id": m.get("event_ticker"),
                "series_id": series["ticker"],
                "category": category,
                "title": m.get("title"),
                "outcome": m.get("yes_sub_title") or m.get("subtitle"),
                "rules": "\n\n".join(x for x in (m.get("rules_primary"), m.get("rules_secondary")) if x),
                "yes_token_id": None,
                "no_token_id": None,
                "open_ts": _dt(parse_ts(m["open_time"])) if m.get("open_time") else None,
                "close_ts": close,
                "settle_ts": _dt(parse_ts(m["settlement_ts"])) if m.get("settlement_ts") else None,
                "status": _kalshi_status(m.get("status")),
                "result": result,
                "volume_contracts": float(m.get("volume_fp") or m.get("volume") or 0),
                "volume_usd": None,
                "tick_size": 0.01,
                "neg_risk": None,
                "source_tier": "historical" if historical else "live",
                "url": f"https://kalshi.com/markets/{series['ticker'].lower()}",
                "pulled_at": pulled_at,
            }


# --- Polymarket --------------------------------------------------------------

PM_TAGS = {
    "fed": ["fed-rates", "fed", "fomc", "interest-rates"],
    "cpi": ["cpi", "inflation", "us-inflation"],
    "shutdown": ["government-shutdown", "shutdown"],
    "election": [
        "2024-presidential-election",
        "state-presidential-election",
        "senate-elections",
        "senate-midterms",
        "house-elections",
        "governor-midterms",
        "presidential-election",
        "us-presidential-election",
        "us-elections",
        "midterms",
        "2026-midterms",
        "house",
        "house-races",
        "senate-races",
        "governor",
    ],
}


def pm_event_in_scope(category: str, event: dict[str, Any]) -> bool:
    title = event.get("title") or ""
    if category == "fed":
        return bool(re.search(r"\bfed\b|fomc|federal reserve|rate (cut|hike)|interest rate", title, re.I)) and not FOREIGN.search(title)
    if category == "cpi":
        return bool(re.search(r"\bcpi\b|inflation", title, re.I)) and not FOREIGN.search(title) and not re.search(r"pce|truflation", title, re.I)
    if category == "shutdown":
        return "shutdown" in title.lower() and not re.search(r"liv golf", title, re.I)
    if category == "election":
        tags = {t.get("slug") for t in event.get("tags") or []}
        on_topic = ELECTION_INCLUDE.search(title) or "state-presidential-election" in tags  # "Who will win Georgia?"
        return bool(on_topic) and not ELECTION_EXCLUDE.search(title) and not FOREIGN.search(title)
    return False


PM_SEARCHES = {
    "fed": ["fed decision", "fed rate cut", "fomc"],
    "cpi": ["cpi", "inflation"],
    "shutdown": ["government shutdown", "shutdown"],
    "election": [],
}


def pm_search_events(pm: Polymarket, query: str, max_pages: int = 20) -> Iterator[dict]:
    for page in range(1, max_pages + 1):
        body = pm.search(query, events_status="all", keep_closed_markets=1, limit_per_type=50, page=page)
        events = body.get("events") or []
        yield from events
        if not (body.get("pagination") or {}).get("hasMore") or not events:
            return


def pm_events(pm: Polymarket, tag_slug: str) -> Iterator[dict]:
    tag = pm.gamma.get(f"/tags/slug/{tag_slug}")
    for closed in ("true", "false"):
        cursor = None
        while True:
            body = pm.gamma.get(
                "/events/keyset",
                {"tag_id": tag["id"], "closed": closed, "limit": 100, "after_cursor": cursor},
            )
            yield from body.get("events") or []
            cursor = body.get("next_cursor")
            if not cursor:
                break


def pm_settle_ts(pm: Polymarket, condition_id: str) -> datetime | None:
    """When the oracle settled the market: the resolved entry's last update on /v2/resolutions."""
    for r in pm.resolutions(condition_id):
        if r.get("status") == "resolved" and r.get("last_update_timestamp"):
            return _dt(int(r["last_update_timestamp"]))
    return None


def pm_rows(event: dict[str, Any], category: str, pulled_at: datetime) -> Iterator[dict]:
    for m in event.get("markets") or []:
        end = m.get("closedTime") or m.get("endDate")
        close = _dt(parse_gamma_ts(end)) if end else None
        windows = ELECTION_WINDOWS if category == "election" else [(START_2024, datetime(2100, 1, 1, tzinfo=timezone.utc))]
        if not _in_windows(close, windows) or not m.get("conditionId"):
            continue
        tokens = outcome_token_ids(m)
        prices = outcome_prices(m) if m.get("closed") else []
        start = m.get("startDate") or m.get("createdAt")
        yield {
            "venue": "polymarket",
            "market_id": m["conditionId"],
            "event_id": str(event.get("id")),
            "series_id": event.get("slug"),
            "category": category,
            "title": m.get("question"),
            "outcome": m.get("groupItemTitle") or None,
            "rules": m.get("description") or event.get("description"),
            "yes_token_id": tokens[0] if tokens else None,
            "no_token_id": tokens[1] if len(tokens) > 1 else None,
            "open_ts": _dt(parse_gamma_ts(start)) if start else None,
            "close_ts": close,
            "settle_ts": None,
            "status": "closed" if m.get("closed") else "open",
            "result": prices[0] if prices else None,
            "volume_contracts": None,
            "volume_usd": float(m.get("volumeNum") or 0),
            "tick_size": float(m.get("orderPriceMinTickSize") or 0.01),
            "neg_risk": bool(m.get("negRisk")),
            "source_tier": m.get("version") or "v1",
            "url": f"https://polymarket.com/event/{event.get('slug')}",
            "pulled_at": pulled_at,
        }
