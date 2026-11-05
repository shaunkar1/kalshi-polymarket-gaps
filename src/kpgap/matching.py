"""Rule-based Kalshi <-> Polymarket pair matching, one function per contract family.

Each family carries its rubric flags (W wording, S source, T timing, O judgment; see
docs/resolution_rubric.md) and a rationale written from the two venues' rule texts. Flags are set
per family from the contract terms, before any price data is looked at. Pair-specific deviations
(e.g. a subset mapping) override the family template.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from .catalog import FOREIGN

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"], 1)}
MON3 = {k[:3].upper(): v for k, v in MONTHS.items()}
STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA",
    "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new-hampshire": "NH", "new-jersey": "NJ", "new-mexico": "NM",
    "new-york": "NY", "north-carolina": "NC", "north-dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode-island": "RI", "south-carolina": "SC",
    "south-dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west-virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}


_STATE_NAME = re.compile(r"\b(" + "|".join(sorted((s.replace("-", " ") for s in STATES), key=len, reverse=True)) + r")\b", re.I)


def _title_state(title: str) -> str | None:
    """State named in a Kalshi title. It outranks the ticker: series SENATELA is the Kentucky race."""
    m = None if "district of columbia" in title.lower() else _STATE_NAME.search(title)
    return STATES[m.group(1).lower().replace(" ", "-")] if m else None


@dataclass(frozen=True)
class Family:
    name: str
    w: int
    s: int
    t: int
    o: int
    rationale: str


FAMILIES = {
    "fed_decision": Family(
        "fed_decision", 0, 0, 0, 0,
        "Both resolve on the FOMC statement's change to the upper bound of the target range at the "
        "same meeting. Polymarket rounds off-grid moves up to the next 25bp, so its '50+ bps' bucket "
        "equals Kalshi's '>25bps'. A cancelled meeting resolves to no change on both.",
    ),
    "cpi": Family(
        "cpi", 1, 0, 1, 0,
        "Both resolve on the BLS CPI release for the month, read at one decimal, and bracket edges "
        "map one to one (Polymarket '≥X' = Kalshi 'above X−0.1'; Polymarket '≤X' = NOT Kalshi "
        "'above X'). The two venues differ if no print is released. Kalshi computes a formula from "
        "the last available index; Polymarket uses the most recent month with data (W). Kalshi can "
        "extend expiry to six months after a shutdown, while Polymarket waits only until the next "
        "scheduled release (T). These clauses split the October 2025 markets.",
    ),
    "pres_winner_2024": Family(
        "pres_winner_2024", 1, 1, 1, 0,
        "Kalshi pays if Trump/Harris 'or another Republican/Democrat' is inaugurated on 2025-01-20. "
        "Polymarket pays if the named candidate is called the winner by AP, Fox and NBC, falling back "
        "to the inauguration. The contracts differ on party vs. candidate, on source (inauguration vs. "
        "media calls) and on timing (Jan 20 vs. Nov 6).",
    ),
    "popvote_2024": Family(
        "popvote_2024", 1, 1, 1, 1,
        "Kalshi is party-level and settles in January. Polymarket names the candidate, resolves on "
        "an 'overwhelming consensus of credible reporting' in November, and has an alphabetical "
        "tie-break.",
    ),
    "pres_state_2024": Family(
        "pres_state_2024", 0, 1, 1, 0,
        "Both are party-level winners of the state's electoral votes. Kalshi settled at the "
        "Jan 6 count. Polymarket resolves once AP, Fox and NBC all call the state, so a recount or "
        "litigation between the call and certification could split them.",
    ),
    "senate_race": Family(
        "senate_race", 1, 1, 1, 0,
        "Kalshi pays on the party of the senator sworn in for the new term, with early determination "
        "allowed on a media consensus. Polymarket pays on the party of the election winner, including "
        "run-offs, per AP/Fox/NBC calls or credible reporting, and does not count independents as "
        "party candidates.",
    ),
    "governor_race": Family(
        "governor_race", 1, 1, 1, 0,
        "Kalshi pays on the party of the governor who takes office, with early determination on a "
        "media consensus. Polymarket pays on the party of the election winner per media calls.",
    ),
    "chamber_control": Family(
        "chamber_control", 1, 1, 1, 0,
        "Kalshi uses a media-call consensus, otherwise the Speaker's (or Senate majority) party on "
        "Feb 1. Polymarket counts majority-of-seats rules, with the Speaker as the tie-break. "
        "Coalitions, vacancies and timing can split them.",
    ),
    "shutdown_on_vs_by": Family(
        "shutdown_on_vs_by", 1, 0, 0, 1,
        "Kalshi asks whether the government is shut down ON the date; Polymarket asks whether a "
        "shutdown occurs BY the date. A shutdown that starts and ends before the date pays only on "
        "Polymarket, and what counts as a shutdown (OPM notice, lapse in appropriations) is a "
        "judgment call on both venues.",
    ),
}


def fed_bucket(text: str) -> str | None:
    t = text.lower()
    if "no change" in t or "maintain" in t or "hike 0bps" in t or "hike rates by 0bps" in t:
        return "hold"
    direction = "cut" if re.search(r"cut|decrease|lower", t) else "hike" if re.search(r"hike|increase|raise", t) else None
    if direction is None:
        return None
    if re.search(r"75\+", t):
        return f"{direction}_ge75"
    if re.search(r"25\+", t):
        return f"{direction}_ge25"
    if re.search(r">\s*25|50\+|50 ?bps or more|more than 25", t):
        return f"{direction}_gt25"
    if re.search(r"\b50 ?bps\b", t):
        return f"{direction}_50_exact"
    if re.search(r"\b25 ?bps\b|\b25 basis", t):
        return f"{direction}_25"
    return None


_MONTH_RE = "(january|february|march|april|may|june|july|august|september|october|november|december)"


def _pm_meeting(title: str) -> str | None:
    """'... after the September 2026 meeting?' / '... after its 2024 March meeting?' -> 'YYYY-MM'."""
    m = re.search(_MONTH_RE + r"\s+(20\d\d)", title, re.I)
    if m:
        return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    m = re.search(r"(20\d\d)\s+" + _MONTH_RE, title, re.I)
    return f"{m.group(1)}-{MONTHS[m.group(2).lower()]:02d}" if m else None


def _kalshi_meeting(event_id: str) -> str | None:
    """'KXFEDDECISION-26SEP' / 'KXCPI-26SEP' -> '2026-09'."""
    m = re.search(r"-(\d\d)([A-Z]{3})\d*$", event_id or "")
    return f"20{m.group(1)}-{MON3[m.group(2)]:02d}" if m and m.group(2) in MON3 else None


def _pair(family: str, k: pd.Series, p: pd.Series, same_side: bool, label: str = "equivalent",
          note: str = "", superset: str = "", **flag_overrides: int) -> dict:
    """`superset` (subset pairs only) names the venue whose YES contains the other's YES."""
    fam = FAMILIES[family]
    flags = {"w": fam.w, "s": fam.s, "t": fam.t, "o": fam.o, **flag_overrides}
    assert (label == "subset") == bool(superset), f"subset pairs need a superset venue: {k.market_id}"
    return {
        "pair_id": f"{k.market_id}~{p.market_id[:10]}",
        "category": k.category,
        "family": family,
        "kalshi_market_id": k.market_id,
        "pm_market_id": p.market_id,
        "pm_yes_is_kalshi_yes": same_side,
        "label": label,
        "superset": superset,
        "w_flag": flags["w"],
        "s_flag": flags["s"],
        "t_flag": flags["t"],
        "o_flag": flags["o"],
        "rubric_score": min(3, sum(flags.values())),
        "rationale": (fam.rationale + (" " + note if note else "")).strip(),
        "kalshi_title": k.title,
        "pm_title": p.title,
        "status": "open" if (k.status == "open" and p.status == "open") else "closed",
    }


def _best_pm(cands: pd.DataFrame, kalshi_close: pd.Timestamp) -> pd.Series | None:
    """Highest-volume Polymarket candidate, skipping duplicates that closed well before Kalshi."""
    ok = cands[~(cands.close_ts < kalshi_close - pd.Timedelta(days=7))]
    return None if ok.empty else ok.sort_values("volume_usd", ascending=False).iloc[0]


def match_fed(km: pd.DataFrame, pm: pd.DataFrame) -> list[dict]:
    k = km[km.series_id.isin(["FEDDECISION", "KXFEDDECISION"])].copy()
    k["meeting"] = k.event_id.map(_kalshi_meeting)
    k["bucket"] = (k.outcome.fillna("") + " " + k.title.fillna("")).map(fed_bucket)
    p = pm[pm.category == "fed"].copy()
    p["meeting"] = p.title.fillna("").map(_pm_meeting)
    p["bucket"] = p.title.fillna("").map(fed_bucket)
    p = p[p.title.str.contains(r"after .*meeting", case=False, na=False)]
    # Polymarket bucket that is a superset/subset of the Kalshi bucket when no exact match exists
    fallbacks = {
        "cut_gt25": ("cut_50_exact", "kalshi", "Polymarket's bucket is exactly 50bp (75+ listed separately), a subset of Kalshi's >25bp."),
        "hike_25": ("hike_ge25", "polymarket", "Polymarket's bucket is 25+ bp, a superset of Kalshi's exactly-25bp hike."),
        "cut_25": ("cut_ge25", "polymarket", "Polymarket's bucket is 25+ bp, a superset of Kalshi's exactly-25bp cut."),
    }
    out = []
    for _, kr in k.dropna(subset=["meeting", "bucket"]).iterrows():
        exact = p[(p.meeting == kr.meeting) & (p.bucket == kr.bucket)]
        if not exact.empty and (best := _best_pm(exact, kr.close_ts)) is not None:
            out.append(_pair("fed_decision", kr, best, True))
            continue
        if kr.bucket in fallbacks:
            bucket, superset, note = fallbacks[kr.bucket]
            sub = p[(p.meeting == kr.meeting) & (p.bucket == bucket)]
            if not sub.empty and (best := _best_pm(sub, kr.close_ts)) is not None:
                out.append(_pair("fed_decision", kr, best, True, "subset", note, superset, w=1))
    return out


# Shutdown contracts differ market by market, so they are matched by hand from the rule texts.
# (kalshi ticker, Polymarket title, Polymarket close date, same_side, label, flags w/s/t/o, note)
SHUTDOWN_PAIRS = [
    ("GOVSHUT-24MAR23", "Will there be a US government shutdown by Mar 23?", "2024-03-12", True, "mismatched", (1, 0, 1, 1),
     "Kalshi: OPM notice of a shutdown ON Mar 23, 2024 at the morning check (resolved NO). "
     "Polymarket: a shutdown BY Mar 23, which paid YES on the brief Mar 8–9 funding lapse. "
     "The contracts resolved in opposite directions (docs/resolution_rubric.md, case XV-2024-03-SHUTDOWN)."),
    ("GOVSHUT-24MAR23", "US gov shutdown/lapse on Mar 23?", "2024-03-23", True, "mismatched", (1, 0, 1, 0),
     "Kalshi: government shut down at the morning check on Mar 23, 2024 (resolved NO). Polymarket: "
     "a shutdown OR funding lapse at any time on Mar 23 (resolved YES on the overnight lapse before "
     "the bill was signed). A lapse vs. a shutdown snapshot."),
    ("KXGOVSHUT-25OCT01", "US government shutdown by October 1?", "2025-10-01", True, "subset", (1, 0, 1, 0),
     "Kalshi: shut down ON Oct 1, 2025 per OPM notice. Polymarket: shutdown announced BY Oct 1. "
     "Kalshi YES implies Polymarket YES, not the reverse."),
    ("KXSHUTDOWNBY-25", "US government shutdown in 2025?", "2025-10-01", True, "equivalent", (0, 0, 1, 0),
     "Kalshi: shut down at any 10:00 ET check before 2026. Polymarket: OPM announces a shutdown by "
     "Dec 31, 2025. Only a lapse shorter than one 10:00 check could split them."),
    ("SHUTDOWNBY-24", "Will there be a US Government shutdown?", "2024-12-25", True, "mismatched", (1, 1, 1, 1),
     "Kalshi: shut down at any 10:00 ET check in 2024 (resolved NO). Polymarket: YES if funding "
     "bills are not signed by the deadline 'even if no government shutdown is explicitly announced', "
     "with credible reporting as fallback (resolved YES after the brief Dec 21, 2024 lapse). "
     "The two resolved in opposite directions."),
    ("KXGOVSHUT-26JAN31", "US government shutdown Saturday?", "2026-02-04", True, "equivalent", (1, 0, 1, 0),
     "Kalshi: OPM notice of a shutdown ON Jan 31, 2026 at 11:00 ET. Polymarket: OPM announces a "
     "shutdown BY Jan 31, 23:59 ET. The windows differ by a few hours."),
    ("KXGOVTSHUTDOWN-26FEB14", "Government shutdown on Saturday?", "2026-02-15", True, "mismatched", (1, 0, 1, 0),
     "Kalshi: government shut down at 10:00 ET on Feb 14, 2026, where the ongoing shutdown counts "
     "(resolved YES). Polymarket: a NEW shutdown announced by Feb 14, and 'a continuation ... of "
     "the partial government shutdown which began on January 31, 2026, will not qualify' "
     "(resolved NO). Same headline, opposite outcomes."),
] + [
    (f"KXGOVSHUTLENGTH-26FEB28-{n}D", f"Will the government shutdown last {n + 1} days or more?", "2026-02-0", True,
     "equivalent", (1, 0, 0, 0),
     f"Kalshi 'more than {n} days' counts OPM notices at 10:00 ET each day. Polymarket '{n + 1}+ days' "
     "counts calendar days inclusive of start and end, ending when the bill is signed. The conventions "
     "line up in the Jan 31 to Feb 3, 2026 case, but can differ by a day if signing happens before 10:00.")
    for n in (2, 3, 4, 5)
] + [
    ("KXGOVTSHUTDOWN-26DEC12", "Government shutdown by December 12?", "2026-12-13", True, "subset", (1, 1, 1, 0),
     "Kalshi: at least partially shut down at 10:00 ET ON Dec 12, 2026, per OMB/OPM status. Polymarket: a shutdown "
     "goes into effect BY Dec 12, 23:59 ET, with a consensus of credible reporting allowed alongside OMB/OPM. "
     "Kalshi YES implies Polymarket YES, not the reverse."),
]


def match_shutdown(km: pd.DataFrame, pm: pd.DataFrame) -> list[dict]:
    out = []
    for ticker, pm_title, pm_close, same, label, (w, s, t, o), note in SHUTDOWN_PAIRS:
        k = km[km.market_id == ticker]
        p = pm[(pm.title.str.strip() == pm_title.strip()) & pm.close_ts.astype(str).str.startswith(pm_close)]
        if k.empty or p.empty:
            continue
        superset = "polymarket" if label == "subset" else ""  # "shut down on X" is contained in "shutdown by X"
        row = _pair("shutdown_on_vs_by", k.iloc[0], p.sort_values("volume_usd").iloc[-1], same, label, "", superset,
                    w=w, s=s, t=t, o=o)
        row["rationale"] = note
        row["family"] = "shutdown"
        out.append(row)
    return out


def _cpi_kind(text: str) -> str | None:
    t = text.lower()
    if "core" in t:
        return None
    if re.search(r"annual|yoy|year[- ]over[- ]year|12[- ]month", t):
        return "yoy"
    if re.search(r"monthly|\bmom\b|month[- ]over[- ]month|cpi rise", t):
        return "mom"
    return None


def match_cpi(km: pd.DataFrame, pm: pd.DataFrame) -> list[dict]:
    k = km[km.series_id.isin(["KXCPI", "CPI", "KXCPIYOY", "CPIYOY"])].copy()
    k["kind"] = k.series_id.map(lambda s: "yoy" if "YOY" in s else "mom")
    k["month"] = k.event_id.map(_kalshi_meeting)
    k["strike"] = k.outcome.str.extract(r"Above (-?\d+\.\d)%", expand=False).astype(float)
    k = k.dropna(subset=["month", "strike"])
    p = pm[pm.category == "cpi"].copy()
    p["kind"] = (p.title.fillna("") + " " + p.series_id.fillna("")).map(_cpi_kind)
    mon = p.title.str.extract(r"in (January|February|March|April|May|June|July|August|September|October|November|December)", expand=False)
    p["month"] = [  # data month; the release (and close) comes the following month
        None if pd.isna(m_) else f"{c.year if MONTHS[m_.lower()] < c.month else c.year - 1}-{MONTHS[m_.lower()]:02d}"
        for m_, c in zip(mon, p.close_ts)
    ]
    out = []
    p = p[~(p.title.fillna("") + " " + p.series_id.fillna("")).str.contains(FOREIGN)]
    for _, pr in p.dropna(subset=["kind", "month"]).iterrows():
        t = pr.title
        if "decrease" in t.lower():  # deflation brackets: sign handling not worth the risk of mis-mapping
            continue
        if (m_ := re.search(r"(?:≥|>=)\s*(-?\d+\.\d)%|by (-?\d+\.\d)% or more", t)):
            x = float(m_.group(1) or m_.group(2)); strike, same, label, note, w = round(x - 0.1, 1), True, "equivalent", "", 0
        elif (m_ := re.search(r"(?:≤|<=)\s*(-?\d+\.\d)%|by (-?\d+\.\d)% or less", t)):
            x = float(m_.group(1) or m_.group(2)); strike, same, label, note, w = x, False, "equivalent", "Polymarket YES = Kalshi NO.", 0
        elif (m_ := re.search(r"above (-?\d+\.\d)%", t, re.I)):
            strike, same, label, note, w = float(m_.group(1)), True, "equivalent", "", 0
        elif (m_ := re.search(r"increase by (-?\d+\.\d)% in", t)):
            x = float(m_.group(1)); strike, same, label, w = round(x - 0.1, 1), True, "subset", 1
            note = f"Polymarket pays only on exactly {x}%, a subset of Kalshi 'above {strike}%'."
        else:
            continue
        cand = k[(k.kind == pr.kind) & (k.month == pr.month) & ((k.strike - strike).abs() < 1e-9)]
        if not cand.empty:
            kr = cand.sort_values("volume_contracts", ascending=False).iloc[0]
            out.append(_pair("cpi", kr, pr, same, label, note, "kalshi" if label == "subset" else "", w=w))
    return out


def _pm_party(title: str) -> str | None:
    t = title.lower()
    if re.search(r"another party|other|independent|third", t):
        return None
    if re.search(r"republican", t):
        return "R"
    if re.search(r"democrat", t):
        return "D"
    return None


def _pm_state(slug: str) -> str | None:
    for name, abbr in sorted(STATES.items(), key=lambda x: -len(x[0])):
        if slug.startswith(name + "-") or f"-{name}-" in slug:
            return abbr
    return None


def _pm_office(slug: str, title: str) -> str | None:
    s, t = slug.lower(), title.lower()
    if "congressional-district" in s:
        return None
    if "presidential-election-winner" in s or ("state-presidential" in s):
        return "pres_state"
    if re.search(r"who will win [a-z ]+\?$", t) and "president" not in t:
        return "pres_state"
    if "senate" in s and "state-senate" not in s and "control" not in s and "which-party" not in s:
        return "senate"
    if "governor" in s:
        return "governor"
    if re.search(r"which-party-will-win-the-house|house-control", s):
        return "house_control"
    if re.search(r"which-party-will-win-the-senate|senate-control|control-the-us-senate", s):
        return "senate_control"
    return None


def match_elections(km: pd.DataFrame, pm: pd.DataFrame) -> list[dict]:
    k = km[km.category == "election"].copy()
    k["year"] = k.event_id.str.extract(r"-(?:20)?(\d\d)$", expand=False).map(lambda y: 2000 + int(y) if isinstance(y, str) else None)
    k["party"] = k.market_id.str.extract(r"-(R|D)$", expand=False)
    st = k.series_id.str.extract(r"^(?:KX)?(PRESPARTY|SENATE|GOVPARTY-?|CONTROLH|CONTROLS|PRES|POPVOTE)([A-Z]{2})?$")
    k["office"] = st[0].map({"PRESPARTY": "pres_state", "SENATE": "senate", "GOVPARTY": "governor", "GOVPARTY-": "governor",
                            "CONTROLH": "house_control", "CONTROLS": "senate_control", "PRES": "pres", "POPVOTE": "popvote"})
    k["state"] = k.title.fillna("").map(_title_state).where(lambda s: s.notna(), st[1])
    p = pm[pm.category == "election"].copy()
    p["year"] = p.close_ts.map(lambda c: 2024 if c.year in (2024, 2025) else 2026)
    p["office"] = [_pm_office(s or "", t or "") for s, t in zip(p.series_id, p.title)]
    p["state"] = p.series_id.fillna("").map(_pm_state)
    p["party"] = p.title.fillna("").map(_pm_party)
    out = []
    for _, kr in k.iterrows():
        office, party = kr.office, kr.party
        if office == "pres" and kr.year == 2024:
            name = {"PRES-2024-DJT": "Donald Trump win the 2024 US Presidential", "PRES-2024-KH": "Kamala Harris win the 2024 US Presidential"}.get(kr.market_id)
            cand = p[p.title.str.contains(name, na=False)] if name else p.iloc[0:0]
            family, label = "pres_winner_2024", "subset"
        elif office == "popvote" and kr.year == 2024 and party in ("R", "D"):
            name = "Donald Trump win the popular vote" if party == "R" else "Kamala Harris wins the popular vote"
            cand = p[p.title.str.contains(name, na=False)]
            family, label = "popvote_2024", "subset"
        elif office in ("pres_state", "senate", "governor") and party in ("R", "D") and isinstance(kr.state, str):
            cand = p[(p.office == office) & (p.state == kr.state) & (p.year == kr.year) & (p.party == party)]
            family = {"pres_state": "pres_state_2024", "senate": "senate_race", "governor": "governor_race"}[office]
            label = "equivalent"
            if office == "pres_state" and kr.year != 2024:
                continue
        elif office in ("house_control", "senate_control") and party in ("R", "D"):
            cand = p[(p.office == office) & (p.year == kr.year) & (p.party == party)]
            family, label = "chamber_control", "equivalent"
        else:
            continue
        if not cand.empty and (best := _best_pm(cand, kr.close_ts - pd.Timedelta(days=400))) is not None:
            # Kalshi's "X or another <party> member" contains Polymarket's "X wins"
            out.append(_pair(family, kr, best, True, label, superset="kalshi" if label == "subset" else ""))
    return out


def match_all(markets: pd.DataFrame) -> pd.DataFrame:
    # plain object columns: arrow-backed NA is not truthy-testable in the row logic below
    markets = markets.astype({c: object for c in markets.columns if c not in ("open_ts", "close_ts", "settle_ts")})
    markets = markets.where(markets.notna(), None)
    markets["close_ts"] = pd.to_datetime(markets["close_ts"], utc=True)
    km = markets[markets.venue == "kalshi"]
    pm = markets[markets.venue == "polymarket"]
    rows = match_fed(km, pm) + match_cpi(km, pm) + match_elections(km, pm) + match_shutdown(km, pm)
    df = pd.DataFrame(rows)
    return df.drop_duplicates("pair_id").sort_values(["category", "family", "kalshi_market_id"]).reset_index(drop=True)
