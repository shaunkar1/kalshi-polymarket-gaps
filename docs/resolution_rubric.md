# Resolution divergence-risk rubric: Kalshi vs. Polymarket

A price gap between "the same" question on two venues is an arbitrage only if both contracts pay the same in every state of the world that matters. This rubric scores each matched pair from **0 to 3** for the risk that the two venues resolve differently. Code computes the score from four flags set during matching. This document defines the flags, gives the decision rules, works six real pairs, explains how each venue resolves markets, and summarises 15 documented disputes ([`data/disputes.csv`](../data/disputes.csv)).

Rule texts were pulled from the venues' public APIs on 2026-10-28. Dates are UTC unless marked ET.

## 1. The score

| Flag | Set to 1 when... |
|---|---|
| **W** wording | the contract conditions differ in a way that can make the outcomes differ |
| **S** source | the named resolution sources differ, or one side uses "a consensus of credible reporting" and the other names an official source |
| **T** timing | close, expiration or measurement times differ enough that the event can happen (or be revised) between them, or settlement can be delayed very differently |
| **O** oracle/judgment | resolution needs judgment rather than a mechanical read, so a UMA vote or Kalshi's discretion could plausibly go either way |

`score = min(3, W + S + T + O)`

The score is ordinal. It ranks pairs by the number of independent ways they can diverge; it is not a probability.

## 2. Decision rules

**General rules (apply to every flag)**

1. **Read the full text on both sides.**
   - Kalshi: `rules_primary`, `rules_secondary` (dated "Clarification" notes are appended here), the series `contract_terms_url` PDF and `settlement_sources`.
   - Polymarket: the market and event `description`, `resolutionSource`, and any "Additional context" notes. These are posted on-chain and may not appear in Gamma's description.
2. **Use the text in force when the gap is observed.** Rules change mid-life (Romania, Cardi B and the Venezuela invasion market all did). Store a snapshot or hash of the text with the flags.
3. **Evaluate each flag on its own definition.** One textual difference can set two flags. For example, "on Oct 1 at 10:00 AM" vs. "by Oct 1, 11:59 PM" sets both W (state vs. event) and T (different cut-off).
4. **Materiality.** A difference counts if at least one *plausible* scenario makes the outcomes differ. Plausible means any of these:
   - it has happened for this event type in roughly the last 20 years;
   - it is an explicit contingency in either rule (cancellation, delay, non-release, death, a time-out);
   - the market prices it.

   Purely theoretical gaps don't count. For example, FOMC moves that aren't multiples of 25 bp get different rounding on the two venues, but no such move has happened in this period.
5. **Unknown means 1.** If a rule text, clarification or source can't be read, set the flag to 1 and log why.
6. **Flags are pair-level.** A flag is 1 if either side's terms trigger it.

| Flag | Set 1 (examples) | Set 0 |
|---|---|---|
| **W** | <ul><li>Thresholds and brackets: Kalshi "more than 0.5%" vs. Polymarket's exact 0.1-pt buckets with ≤/≥ tails; inclusive vs. exclusive bounds.</li><li>Multi-outcome mapping that isn't one-to-one. Polymarket's "Other (incl. Georgescu)" bucket vs. Kalshi's per-candidate markets.</li><li>"On date X" (a state at a snapshot) vs. "by date X" (an event at any time).</li><li>What counts: announced vs. signed; partial vs. full shutdown; funding lapse vs. OPM notice; "perform" vs. "appear"; "leaves office" with or without death or announcement.</li><li>Subject scope: "Trump" vs. "Trump or another Republican".</li><li>Contingency handling: cancellation, postponement, data not released, death carve-outs, "if not known by date then Yes/No" time-outs.</li></ul> | The conditions are identical up to cosmetic wording in every plausible scenario. |
| **S** | <ul><li>Different official sources (OPM vs. Congress.gov).</li><li>Official source vs. "consensus of credible reporting".</li><li>Media calls (AP/Fox/NBC) vs. certification or inauguration.</li><li>Different data vintages (first print vs. revised).</li><li>One side names no source.</li></ul> | <ul><li>The same agency or publication on both sides (BLS CPI release, FOMC statement, OPM status page).</li><li>Both sides rely on media reporting. A named outlet list vs. "consensus of credible reporting" counts as the same class.</li></ul> |
| **T** | <ul><li>Cut-offs differ by more than one hour for an event that can happen at any time. Deadline events cluster at the boundary, so even a few hours matter.</li><li>A snapshot vs. an any-time window.</li><li>One venue can resolve early on news (Polymarket "may resolve as soon as...", Kalshi `early_close_condition`) while the other waits for an official act.</li><li>Revisions between the two measurement points.</li><li>Delay contingencies that differ by more than about a week. Kalshi CPI can extend "six months after the end of the government shutdown"; Polymarket waits only "until the scheduled release time of the next CPI report".</li></ul> | Both sides read the same scheduled release or decision and have the same window. |
| **O** | <ul><li>Subjective terms: "suit", "perform", "invade", "removed from power", "agree to a deal".</li><li>"Consensus of credible reporting" as the deciding source.</li><li>Clarifications likely.</li><li>Clauses that hand the Exchange discretion: Kalshi death carve-outs, "fair value" set by the Outcome Review Committee.</li></ul> | A mechanical read of an official number or announcement: a CPI print, the FOMC target range, the OPM banner, a certified result. |

## 3. Interpretation

| Score | Meaning | Treatment of the price gap |
|---|---|---|
| **0** | Same event, source and clock; mechanical. | Candidate arbitrage. The gap should be no larger than fees, spreads, capital and funding costs, and latency. Venue or operational failure remains possible (see `XV-2026-05-FED-DUPLICATE`) and the score does not capture it. |
| **1** | One divergence channel. | Near-arbitrage. Part of the gap may be a premium for that channel. Estimate the probability of the divergence scenario and report these pairs separately. |
| **2** | Two channels. | Not arbitrage without a view on the divergence scenarios. Treat the gap as a basis and exclude these pairs from headline arbitrage counts. |
| **3** | Three or more channels (capped). | Different contracts that share a topic. Use only as a correlated pair. |

If gaps are payment for resolution risk, the mean net-of-cost |gap| should rise with the score. Score-0 pairs give the cleanest test of pure arbitrage.

The divergence need not be binary. Kalshi's fallbacks pay fractional amounts: $0.26 in the Cardi B market and $0.29 in Khamenei Apr-1, so a hedged pair can lose on both legs at once.

## 4. Matching checklist

1. **Pick the canonical market on each side.** On Polymarket, take the highest-volume event and reject any market whose `closedTime` falls before the underlying event. Cross-check `/v2/resolutions`. On Kalshi, route lookups through `market_any_tier`.
2. **Map outcomes.** Can every bucket on one side be written as a union of buckets on the other, with the same tails and rounding? If not, set **W = 1**.
3. **Compare the event definition word by word.**
   - "On" vs. "by".
   - Thresholds and strictness.
   - What counts (announced, signed, partial).
   - Who counts (the named person vs. the party).
   - If any differs, set **W = 1**.
4. **Compare contingency clauses: cancellation, delay, non-release, death, time-outs.** If they differ, set **W = 1**.
5. **List each side's resolution source.** If the source class or the specific source differs, set **S = 1**.
6. **Compare cut-offs in UTC, plus any early-resolution clauses.** If they differ by more than one hour, or early resolution is possible on only one side, set **T = 1**.
7. **Compare revision and delay handling.** If the vintage differs, or delays can extend settlement more than a week longer on one side, set **T = 1**.
8. **Ask whether a reasonable reader could resolve this pair either way given plausible facts.** If yes (subjective terms, credible-reporting consensus, discretionary carve-outs), set **O = 1**.
9. **If anything can't be read, set that flag to 1 and log a note.**
10. **Store** the flags, the score, the rule-text snapshot date, and a one-line reason per flag.

## 5. Worked examples

| Pair (Kalshi / Polymarket) | W | S | T | O | Score | Outcome |
|---|---|---|---|---|---|---|
| A. `KXFEDDECISION-26SEP-H25` / `will-the-fed-increase-interest-rates-by-25-bps-after-the-september-2026-meeting-649` | 0 | 0 | 0 | 0 | **0** | Both YES |
| B. `KXCPI-26SEP-T0.5` / September Inflation US - Monthly (event 1005014), buckets 0.6%, 0.7% and ≥0.8% summed | 1 | 0 | 1 | 0 | **2** | Both 0.6% |
| C. `KXGOVSHUT-25OCT01` / `us-government-shutdown-by-october-1` | 1 | 0 | 1 | 0 | **2** | Both YES |
| D. `PRES-2024-DJT` / `will-donald-trump-win-the-2024-us-presidential-election` | 1 | 1 | 1 | 0 | **3** | Both YES |
| E. `KXKHAMENEIOUT-AKHA-26APR01` / `khamenei-out-as-supreme-leader-of-iran-by-march-31` | 1 | 0 | 1 | 1 | **3** | **Kalshi $0.29, Polymarket YES** |
| F. `KXPERFORMSUPERBOWLB-26-CAR` / `will-cardi-b-perform-during-the-super-bowl-lx-halftime-show` | 1 | 0 | 0 | 1 | **2** | **Kalshi $0.26, Polymarket YES** |

**A. September 2026 FOMC, hike 25 bp (score 0).**
- Kalshi: "If the Federal Reserve does a Hike of 25bps on September 16, 2026...". A cancelled meeting resolves to "Fed maintains rate".
- Polymarket: resolves to the change in the upper bound "versus the level it was prior to the... September 2026 meeting". Off-grid moves are "rounded up to the nearest 25". "If no statement is released by the end date of the next scheduled meeting", it resolves to "No change".
- W = 0. The rounding difference matters only for non-25 bp moves, which are not plausible. A cancellation maps to no change on both sides.
- S = 0. Both use the FOMC statement.
- T = 0. Both measure the Sep 16 decision; Kalshi closed at 17:59, before the 18:00 statement.
- O = 0.

**B. September 2026 CPI MoM, above 0.5% (score 2).** Both venues read the BLS seasonally adjusted CPI-U to one decimal, so S = 0 and O = 0. Two clauses differ:
- Non-release fallback (W = 1). Kalshi's terms: "(Last available value of the Consumer Price Index / the Consumer Price Index value from 12 months prior to that)^(1/12) - 1". Polymarket: "the figures of the most recent previous month with available data".
- Delay handling (T = 1). Kalshi's latest expiration "will be extended to the sooner of the release of the Underlying or six months after the end of the government shutdown". Polymarket "may remain open up until the scheduled release time of the next CPI report".

These clauses are why the October 2025 markets diverged (`XV-2025-11-CPI-OCT`).

**C. Government shutdown on/by Oct 1, 2025 (score 2).**
- Kalshi: "If the website of the U.S. Office of Personnel Management contains a notice that the government is shut down on October 01, 2025 at 10:00 AM ET".
- Polymarket: "if the U.S. Office of Personnel Management announces that the U.S. federal government is shut down... by October 1, 2025, 11:59 PM"; "a partial shutdown... will count".
- W = 1. A state at a snapshot vs. an announcement at any time.
- S = 0. Both use OPM's status page.
- T = 1. The 10:00 AM ET snapshot vs. an 11:59 PM ET deadline. Polymarket resolved at 06:31 on the overnight notice.
- O = 0.

The March 2024 version of this same structure did diverge (`XV-2024-03-SHUTDOWN`).

**D. 2024 presidential election (score 3).**
- Kalshi: "If Donald Trump **or another representative of the Republican party** is inaugurated...".
- Polymarket: "if Donald J. Trump wins", resolved "once all three sources [AP, Fox News, NBC] call the race for the same candidate", with inauguration as the fallback.
- W = 1. Person vs. party.
- S = 1. Media calls vs. inauguration.
- T = 1. Polymarket resolved 2024-11-06; Kalshi settled 2025-01-20, 2.5 months later.
- O = 0.

**E. Khamenei out (score 3).**
- Kalshi: "If Ali Khamenei leaves office before April 1, 2026". An announcement of leaving within a year also counts. "If Ali Khamenei leaves solely because they have died", Kalshi settles at "the last traded price (prior to the death)". The deadline is 10:00 AM ET Apr 1.
- Polymarket: "removed from power for any length of time... [by] March 31, 2026, 11:59 PM ET", including if he "is detained... or is prevented from fulfilling his duties". Polymarket uses a consensus of credible reporting; Kalshi lists 16 named outlets, which counts as the same class.
- W = 1. Death carve-out vs. none.
- S = 0. Both rely on media reporting.
- T = 1. Kalshi's cut-off is about 10 hours later.
- O = 1. "Prevented from fulfilling duties", plus Kalshi's fair-value discretion.

The death was reported on Feb 28, 2026. Kalshi settled the Apr-1 contract at $0.29; Polymarket paid $1.

**F. Cardi B at the Super Bowl LX halftime (score 2).**
- Kalshi: "If Cardi B performs **or it is announced** that Cardi B will perform at the Pro Football Championship", plus a 2026-02-05 clarification requiring an on-stage scheduled or guest appearance.
- Polymarket: "performs live and in person during the Super Bowl LX halftime show".
- W = 1. Announcement counts, and the whole event vs. halftime only.
- S = 0. Broadcast and media on both sides.
- T = 0. The same show.
- O = 1. Is dancing and mouthing lyrics "performing"?

Kalshi called the outcome ambiguous and paid YES $0.26 at the last traded price. Polymarket resolved YES.

## 6. How each venue resolves

### Polymarket (international): UMA Optimistic Oracle

- **Proposal.** A proposer submits the outcome with a bond and earns a reward if it stands. The help centre says the bond is typically $750. Gamma's `umaBond` field is per market: 500 for the 2026 FOMC and Oct-2025 shutdown markets, 99,750 for the 2024 presidential market.
- **Liveness.** There is a 2-hour challenge window. An undisputed proposal is final, whether right or wrong (see `XV-2026-05-FED-DUPLICATE`).
- **Dispute.** The disputer posts a matching bond, and the question is re-requested for a new proposal round. A second dispute escalates to UMA's DVM: a vote by UMA token holders, after 24–48 h of debate and about 48 h of voting. A disputed resolution typically takes 4–6 days.
- **Possible outcomes.** Yes, No, "too early" (the bond goes to the disputer), or 50-50 if the outcome is unknown.
- **Clarifications.** Polymarket can post "Additional context" on-chain via its bulletin-board contract. Per Polymarket's docs these notes may not change a market's fundamental intent, and UMA voters are told to consider them. Notes added late were central to the mineral-deal, Venezuela-invasion and Cardi B disputes.
- **2025 change: managed proposers.**
  - UMIP-189 passed on 2025-08-06, moving Polymarket to the Managed Optimistic Oracle V2. Enforcement began 2025-09-05, and Polymarket sets proposer whitelists per market.
  - Eligibility (Nov 2025): a rolling 6-month history of at least 5 proposals with at least 95% accuracy. The whitelist grew from 37 to 156 to 177 addresses.
  - UMA reports 59% fewer incorrect proposals and 68% fewer disputes. Disputes remain open to anyone, and the DVM is still final.
- **Polymarket US** (the CFTC-regulated app) reportedly resolves markets centrally under its own rulebook, not through UMA. If you match its markets, treat O the way you would for Kalshi.

### Kalshi: exchange determination under CFTC-filed terms

- **Contract terms.** Kalshi is a CFTC-regulated designated contract market. Each series has filed terms naming the Underlying, Source Agency, Payout Criterion, expiration and contingencies; the API exposes them as `contract_terms_url` and `settlement_sources`.
- **Settlement.** Kalshi reads the Source Agency at the expiration time. If the outcome "cannot be determined", Kalshi sets the payouts. It "may use the last traded price", and otherwise the Outcome Review Committee makes a "binding determination of fair allocation". This is Rule 6.3(b) in Rulebook v1.15 (Jan 2025); press coverage cites 6.3(c) in later versions.
- **Outcome review.** Rule 7.1's Market Outcome Review Process starts at Kalshi's sole discretion. The committee decides within 24 h, and its decisions are final. Traders cannot open a dispute; their recourse is Kalshi support or a CFTC complaint.
- **Contract modifications.** Under Rule 7.2, Kalshi can designate a new Source Agency, move expiration for delays or cancellations, or expire early once the event occurs. Markets can also be halted, with a notice posted within 24 h.
- **Clarifications** are appended to `rules_secondary` with a date (Romania 2024-12-06; Cardi B 2026-02-05).
- **Death carve-out.** It now sits in contract terms such as WLEADEROUT, and a Rule 6.3 amendment was filed on 2026-03-02.
- **Errors.** Kalshi has settled markets prematurely and then reversed them (NFL win totals in Jan 2026; Western Michigan–Michigan in Sep 2026).

### What changed in 2026

| Date | Change | Relevance to the rubric |
|---|---|---|
| 2026-04-28 | **CLOB V2** goes live on Polymarket: new exchange contracts, pUSD collateral, and resting orders wiped. | **None for resolution.** The changelog entry is about trading and collateral only; resolution stayed on UMA. |
| 2026-08-07 | Polymarket crypto up/down markets resolve on Chainlink TWAP prices. | These markets are mechanical (O = 0), but compare the price feed with Kalshi's index (S). |
| 2026-08-10 | OpenZeppelin audit of UMA's OOReporter, which "replaces the Conditional Token Framework adapter" for Polymarket v2. After the first dispute, the market follows the replacement round and is "deliberately not bound to the disputed round's own [DVM] result". | Same two-round logic as before. |
| 2026-10-05, then 2026-11-02 | **Protocol V2** (OracleAggregator) adds pluggable reporters: UMA's Optimistic Oracle, Chainlink, and a manual EOA reporter. Canary markets run through Oct 30; net-new markets move over tentatively from Nov 2; existing markets do not migrate. | Record the reporter for each V2 market. A manual EOA reporter means Polymarket decides directly, so treat O the way you would for Kalshi's discretion. |

## 7. Dispute cases

Full records are in [`data/disputes.csv`](../data/disputes.csv). In eight of the 15 cases, a matched market on the other venue resolved differently (`divergent = true`).

| case_id | Venue | Issue | Divergent | What happened |
|---|---|---|---|---|
| XV-2024-03-SHUTDOWN | PM | multiple | **true** | PM "shutdown by Mar 23" paid YES on the Mar 8–9 funding gap; Kalshi "shut down on Mar 23" (OPM notice) paid NO. |
| PM-2024-08-VEN | PM | source | unknown | Venezuela election resolved to González via credible reporting, against the official CNE result naming Maduro. |
| PM-2024-12-SHUTDOWN | PM | wording | **true** | "President fails to sign by deadline" clause gave YES because Biden signed on the Saturday after the Friday deadline; the YES was disputed. Kalshi's "shutdown in 2024" (10:00 ET checks) paid NO. |
| XV-2025-01-TIKTOK | PM | wording | false | PM YES after a dispute ($120M); Kalshi also YES under a different definition of "ban". |
| PM-2025-03-MINERALS | PM | oracle | unknown | UMA vote resolved "deal before April" YES with no deal; Polymarket refused refunds. |
| XV-2025-05-ROMANIA | PM | multiple | **true** | PM's 2024 market timed out to "Other (incl. Georgescu)" YES; Kalshi rolled over to the rerun (Georgescu NO, Dan YES). |
| PM-2025-07-SUIT | PM | oracle | unknown | $242M Zelenskyy-suit market: five dispute rounds, then the UMA vote said NO. |
| XV-2025-11-CPI-OCT | Kalshi | multiple | **true** | No October CPI was published: Kalshi's formula gave 0.2% MoM and 3.3% YoY; PM used September's 0.3% and 3.0%. |
| PM-2026-01-VENEZUELA-INVADE | PM | wording | unknown | The Maduro capture raid was ruled "not an invasion", with context added to the rules; the market resolved NO. |
| KX-2026-01-NFL-WINTOTALS | Kalshi | timing | unknown | Win totals settled early and wrongly; Kalshi first refunded, then paid winners in full. |
| XV-2026-02-CARDIB | Kalshi | oracle | **true** | Kalshi paid $0.26 at the last traded price; PM paid YES. |
| XV-2026-02-SHUTDOWN | PM | wording | **true** | PM "new shutdown by Feb 14" excluded the continuing shutdown and paid NO; Kalshi "shut down at 10:00 ET on Feb 14" paid YES. |
| XV-2026-03-KHAMENEI | Kalshi | wording | **true** | Death carve-out: Kalshi paid $0.29 on the Apr-1 strike; PM paid YES. |
| XV-2026-05-FED-DUPLICATE | PM | oracle | **true** | A duplicate PM event resolved "No change" four months early with no dispute; the Fed hiked 25 bp. |
| KX-2026-09-WMU-MICH | Kalshi | timing | unknown | Game settled for the wrong team mid-game, then reversed. |

**Lessons for the flags**

- Every rule-driven divergence was visible in the text beforehand:
  - on vs. by / lapse vs. notice: W, S, T
  - time-out vs. rollover: W, T
  - non-release fallback: W, T
  - death carve-out: W
  - "perform": O

  A score of 2 or more would have flagged every one of them.
- The duplicate Fed event scores 0 yet diverged. Venue error is a separate risk; screen for it with the canonical-market checks in step 1 of the checklist.
- Polymarket's most contentious UMA votes were all in O = 1 markets: subjective terms resolved by credible-reporting consensus. Kalshi's controversies were about discretion (fair-value payouts) and premature settlement.

## 8. Sources

- **Kalshi APIs.** `https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}` and `/historical/markets/{ticker}`, with `/series/{series}` for `contract_terms_url` and `settlement_sources`.
- **Kalshi contract terms.** [CPI.pdf](https://assets.kalshi.com/contract_terms/CPI.pdf), [YOYCPI.pdf](https://assets.kalshi.com/contract_terms/YOYCPI.pdf), [FEDDECISION.pdf](https://assets.kalshi.com/contract_terms/FEDDECISION.pdf), [WLEADEROUT.pdf](https://assets.kalshi.com/contract_terms/WLEADEROUT.pdf).
- **Kalshi Rulebook v1.15** (Jan 17, 2025; Rules 6.3, 7.1, 7.2): https://cdn.robinhood.com/assets/robinhood/legal/KalshiEX_LLC_Rulebook.pdf
- **Kalshi death-rule filing:** https://defirate.com/news/kalshi-codifies-death-settlement-rule-in-cftc-filing-amid-backlash-over-iran-market/
- **Polymarket APIs.** `https://gamma-api.polymarket.com/markets?slug=<slug>&closed=true`, `/events/{id}`, and `https://data-api.polymarket.com/v2/resolutions?condition=<id>`.
- **Polymarket resolution docs:** https://docs.polymarket.com/developers/resolution/UMA and https://help.polymarket.com/en/articles/13364518-how-are-prediction-markets-resolved
- **Polymarket changelog** (CLOB V2, Chainlink TWAP, settlement estimates): https://docs.polymarket.com/changelog
- **UMA managed proposers:** https://blog.uma.xyz/articles/managed-proposers-update and https://www.theblock.co/post/366507/polymarket-uma-oracle-update
- **OOReporter audit:** https://www.openzeppelin.com/news/uma-ooreporter-audit
- **Protocol V2:** https://parameter.io/polymarket-protocol-v2-goes-live-november-2-with-unified-trading-system/
- **Settlement comparison** (also the source for Polymarket US): https://defirate.com/prediction-markets/how-contracts-settle/
- **Per-case sources** are in the `sources` column of `data/disputes.csv`.
