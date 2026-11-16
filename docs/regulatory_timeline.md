# Regulatory and market-structure timeline

This timeline lists regulatory, legal and market-structure events from 2020 to November 2026 that could move Kalshi–Polymarket price gaps or change who can trade on each venue. "Polymarket" means the international venue (polymarket.com) in our pairs, and "Polymarket US" means the separate CFTC-regulated exchange (QCX LLC) with its own order book. All sources were accessed 2026-11-12; fee dates come from `docs/cost_model.md`, and confidence gives the source type (some primary sources were read through search summaries, not opened in full).

| date | venue | event | why it matters for cross-venue gaps | source | confidence |
|---|---|---|---|---|---|
| 2020-11-03 | Kalshi | CFTC designates KalshiEX LLC as a contract market (DCM). The press release is dated 2020-11-04. | Kalshi becomes a legal US venue for event contracts. This sets up the onshore/offshore split behind every pair. | CFTC-8302-20; CFTC-KALSHI-DCM | primary |
| 2022-01-03 | Polymarket | CFTC order settles charges against Blockratize Inc. d/b/a Polymarket for offering unregistered event-based binary options. $1.4M penalty. Non-compliant markets wound down (reported: closed by 2022-01-14, refunds by 2022-01-24). Polymarket then blocks US users. | US persons cannot legally trade on polymarket.com from here on. US arbitrage capital is legally limited to the Kalshi leg. | CFTC-8478-22; BLOCKWORKS-2022 | primary |
| 2023-06-12 | Kalshi | Kalshi self-certifies congressional control contracts. CFTC opens a Rule 40.11 review on 2023-06-22. | First attempt to list election contracts on a US DCM. | CFTC-8780-23 | primary |
| 2023-09-22 | Kalshi | CFTC disapproves the congressional control contracts (gaming, unlawful under state law, contrary to the public interest). | No Kalshi election contracts while the dispute runs. | CFTC-8780-23 | primary |
| 2023-11 | Kalshi | Kalshi sues the CFTC in D.D.C. (KalshiEX v. CFTC, No. 1:23-cv-03257). Filing date not checked. | Starts the case that later opens US election contracts. | CL-KALSHI-OPINION | UNVERIFIED |
| 2024-05-10 | both (CFTC) | CFTC proposes amending Rule 40.11 so contracts on political contests count as "gaming". Published 2024-06-10 (89 FR 48968). | Risk that Kalshi election listings could be barred. Withdrawn 2026-02-04. | CFTC-8907-24 | primary |
| 2024-09-06 | Kalshi | D.D.C. (Judge Cobb) grants Kalshi summary judgment and vacates the 2023 CFTC order. Memorandum opinion released 2024-09-12. | Clears the legal path for Kalshi election contracts. | CL-KALSHI-OPINION; THEBLOCK-2024-09 | primary |
| 2024-09-12 | Kalshi | Kalshi briefly lists congressional control contracts. CFTC appeals. The D.C. Circuit enters an administrative stay (exact date UNVERIFIED) and hears argument on 2024-09-19. | A short window of Kalshi election trading, then a pause. | AXIOS-2024-09-12; THEBLOCK-2024-09 | secondary |
| 2024-10-02 | Kalshi | D.C. Circuit denies the CFTC's motion for a stay pending appeal (No. 24-5205). Kalshi resumes congressional control trading. | Kalshi election contracts can trade through the 2024 election. | DCCIR-24-5205 | primary |
| 2024-10-03 | Kalshi | Kalshi lists the presidential winner contract (PRES-2024). Date from a press timing note, not a Kalshi release. | Start date for the main 2024 presidential pair. Earlier Polymarket prices have no Kalshi counterpart. | COINDESK-2024-10-02 | secondary |
| 2024-10-10 | Kalshi | Kalshi starts paying interest (4.05% APY) on cash and positions for eligible users. The rate changed later (see `cost_model.md` §5). | Lowers the carry cost of the Kalshi leg. Matters most for long-dated pairs. | K-APY | primary |
| 2024-11-13 | Polymarket | FBI searches CEO Shayne Coplan's home and seizes devices. Reported as part of a DOJ (SDNY) probe of US users trading on Polymarket. | Raises legal risk for US-linked traders using Polymarket. Could deter arbitrage capital. | AXIOS-2024-11-13 | secondary |
| 2025-02-05 | both (CFTC) | Acting Chairman Pham announces a prediction-markets roundtable. It was later canceled (date UNVERIFIED; planned for about 2025-04-30). | Early sign of a friendlier CFTC. No direct price effect expected. | THEBLOCK-2025-02; LSR-ROUNDTABLE | secondary |
| 2025-03-04 | Kalshi | Nevada Gaming Control Board sends Kalshi a cease-and-desist over sports and election contracts. Kalshi sues on 2025-03-28. | First state action. Could cut Nevada access to Kalshi, including election contracts. | VIXIO-NV; THEBLOCK-2025-03 | secondary |
| 2025-03-17 | Kalshi | Robinhood launches a prediction-markets hub built on Kalshi. First contracts include the May 2025 Fed rate and March Madness. Not offered in Nevada. | Adds a large retail channel into Kalshi Fed books. Could change Kalshi-side flow and depth. | FORTUNE-2025-03-17; SBC-2025-03-17 | secondary |
| 2025-03-27 | Kalshi | New Jersey DGE orders Kalshi and Robinhood to stop sports contracts in NJ. Reported deadlines differ (2025-03-28 vs 2025-03-29). Kalshi sues. | Sports only. Little direct effect on Fed, CPI, shutdown or election pairs. | SBD-NJ; THEBLOCK-2025-03 | secondary |
| 2025-04-09 | Kalshi | D. Nev. (Judge Gordon) grants Kalshi a preliminary injunction against Nevada regulators. | Kalshi stays open in Nevada for now. | IGB-NJ-PI | secondary |
| 2025-04-28 | Kalshi | D.N.J. (Judge Kiel) grants Kalshi a preliminary injunction against the NJ DGE. | Kalshi keeps sports contracts in NJ. | COVERS-NJ-PI; IGB-NJ-PI | secondary |
| 2025-05-05 | Kalshi | CFTC files an unopposed motion to dismiss its D.C. Circuit appeal. The court's dismissal date was not checked. | Ends the federal challenge to Kalshi election contracts. | THEBLOCK-2025-05 | secondary |
| 2025-05-13 | Kalshi | Maker fees first appear in the fee schedule: flat $0.0025 per contract on listed series, including KXFEDDECISION, KXFED and KXCPI. The real start is between 2025-01-23 and 2025-05-13 (exact date UNVERIFIED). | Raises the cost of resting Kalshi legs on Fed and CPI. KXGOVSHUT and PRES are not maker-fee series. | K-PDF; cost_model.md §1 | primary |
| 2025-07-08 | Kalshi | Maker fee becomes `ceil_cent(0.0175·C·P·(1−P))`, a quarter of the taker coefficient. | Maker cost now scales with P(1−P). Fed and CPI only. | K-PDF; K-SERIES | primary |
| 2025-07-09 | Polymarket US | CFTC designates QCX LLC as a DCM. The order bars FCM intermediation. One report says QCEX was registered in December 2024; the CFTC order and DCM list give 2025-07-09. | The licensed exchange that becomes Polymarket US. | CFTC-QCX-ORDER; CFTC-DCM-LIST; CASINOBEATS-QCEX | primary |
| 2025-07-15 | Polymarket | Bloomberg reports DOJ and CFTC closed their Polymarket probes with no charges. Notices reportedly arrived in early July. | Lowers legal tail risk for Polymarket. US persons are still barred from polymarket.com. | BBG-2025-07-15; THEBLOCK-2025-07-15 | secondary |
| 2025-07-21 | Polymarket | Polymarket announces it is buying QCEX (QCX LLC and QC Clearing LLC) for $112M. | A route back to US users through a separate regulated venue. | MONDO-QCEX | secondary |
| 2025-08-01 | Kalshi | D. Md. (Judge Abelson) denies Kalshi a preliminary injunction. Maryland agrees not to enforce until the Fourth Circuit rules. | Sports only. Kalshi stays open in Maryland pending appeal. | CCH-MD; YOGONET-MD | secondary |
| 2025-09-02 | Polymarket US | CFTC staff no-action letter 25-28 to QCX and QC Clearing (swap reporting and recordkeeping relief for fully collateralized event contracts). | Removes an operational hurdle to launching Polymarket US. | COINTELEGRAPH-NAL; SBC-2025-09-03 | secondary |
| 2025-09-30 | both (CFTC) | CFTC staff advisory (Staff Letter 25-36) warns registered entities about state litigation risk in sports event contracts. Withdrawn 2026-02-04. | Sports only. Signals legal risk for DCMs. | ALSTON-25-36 | secondary |
| 2025-11-24 | Kalshi | D. Nev. dissolves Kalshi's Nevada preliminary injunction (entered 2025-11-25). Stay requests later denied. | Nevada can enforce against Kalshi. Start of Nevada geofencing pressure. | SBC-2025-11-25 | secondary |
| 2025-11-24 | Polymarket US | CFTC amended order of designation for QCX LLC d/b/a Polymarket US removes the FCM bar, allowing intermediated access. Signed 2025-11-24; press reports say 2025-11-25. | Lets Polymarket US onboard US customers through brokers. Separate book from polymarket.com. | AMENDED-ORDER-PDF; CFI-2025-11 | secondary |
| 2025-12-03 | Polymarket US | Polymarket US starts opening its app to waitlisted US users, sports first. One outlet reports a quiet beta on 2025-11-13. | First legal US access to a Polymarket-branded venue. No Fed, CPI or politics yet. | COINTELEGRAPH-PMUS; THEBLOCK-PMUS | secondary |
| 2025-12-22 | both (CFTC) | Michael Selig sworn in as CFTC Chairman (confirmed 2025-12-18). | Start of the 2026 CFTC agenda on prediction markets. | CFTC-9164-25 | primary |
| 2026-01-05 | Polymarket | First taker fees on polymarket.com (15-minute crypto markets), with maker rebates. | Ends the zero-fee era, though not yet for Fed, CPI, shutdown or election markets. | PM-CHANGELOG | primary |
| 2026-01 | Polymarket | Nevada Gaming Control Board sues Blockratize (Polymarket) in Carson City. A state judge grants a 14-day TRO around 2026-01-30. Polymarket US appears to leave Nevada. | Nevada users lose Polymarket US. | COVERS-PM-NV; SBC-2026-02-02 | secondary |
| 2026-01-20 | Kalshi | Massachusetts Superior Court grants the AG a preliminary injunction against Kalshi sports contracts (effective 2026-01-23). The Appeals Court stays it on 2026-02-17 pending an expedited appeal. Later status UNVERIFIED. | Sports only. | MASS-AG; BBG-MA-STAY | primary |
| 2026-01-29 | both (CFTC) | Selig announces the CFTC will withdraw the 2024 event-contract proposal and write new rules. | Lowers federal listing risk for election contracts. | CNBC-2026-01-29 | secondary |
| 2026-02-04 | both (CFTC) | CFTC formally withdraws the 2024 "Event Contracts" proposal and Staff Letter 25-36 (via Staff Letter 26-04). | Removes the proposed ban on political-contest contracts. | CFTC-9179-26 | primary |
| 2026-02-25 | both (CFTC) | CFTC Enforcement Division advisory on insider trading in event contracts. | Signals enforcement against informed trading. No cost change. | DWT-2026-03 | secondary |
| 2026-03 | Kalshi | Fees move to per-fill rounding to $0.000001 with a per-order accumulator, alongside fractional contracts and sub-penny prices. Rolled out the week of 2026-03-09 (exact date UNVERIFIED). | Cuts rounding overpayment. Under 1¢ per order, so minor for gap thresholds. | K-ROUND; K-CHANGELOG | primary |
| 2026-03-12 | both (CFTC) | CFTC issues an ANPRM on prediction markets (Federal Register 2026-03-16, 91 FR 12516; comments to 2026-04-30) and DMO Staff Letter 26-08 on listing event contracts. | Starts new federal rulemaking. No direct cost change. | CFTC-FR-2026-05105; DWT-2026-03 | primary |
| 2026-03-20 | Kalshi | Nevada state judge (Carson City) grants a TRO barring Kalshi's unlicensed sports and election contracts in Nevada. A preliminary injunction follows on 2026-04-03, with a geofencing deadline of 2026-05-04. | First order that reaches Kalshi election contracts. Nevada users lose Kalshi election access. | THEBLOCK-NV-KALSHI; KSL-NV | secondary |
| 2026-03-30 | Polymarket | "Fee Structure V2": taker fees on fee-enabled markets deployed on or after 2026-03-30, `C·rate·p·(1−p)`. Economics 0.05, politics 0.04, geopolitics 0. Makers pay nothing. | Raises the Polymarket cost floor for new Fed, CPI and election markets. Matches Kalshi's fee shape. | PM-CHANGELOG; PM-FEES | primary |
| 2026-04-06 | Kalshi | Third Circuit (2–1) affirms the NJ preliminary injunction. Sports contracts on a DCM are likely swaps, and NJ law is likely preempted. | Sports only. Supports Kalshi's federal-preemption position. | CA3-25-1922 | primary |
| 2026-04-08 | Polymarket US | Polymarket US lists its first politics and economics markets, including an April Fed decision and April CPI. Follows 16 self-certifications filed 2026-03-31. | US users can trade Fed, CPI and politics on Polymarket US. Separate book; not in our pairs. | DEFIRATE-PMUS | secondary |
| 2026-04-28 | Polymarket | CLOB V2 goes live (about 11:00Z). Fees are set at match time, open orders are wiped, and pUSD replaces USDC.e as collateral. Older fee-enabled markets start paying fees at this point: all 142 of ours that could be dated from on-chain fills switch on within the cutover window. | Break in the order-book series. No new fee formula, but older politics and economics markets start paying `rate·p(1−p)`. | PM-CHANGELOG; PM-PUSD | primary |
| 2026-05-07 | Kalshi | Fourth Circuit hears argument in KalshiEX v. Martin (Maryland). No decision found as of late October 2026. | Sports only. | COVERS-MD-2026-05; TICKER-KALSHI | secondary |
| 2026-05-12 | Polymarket US | Polymarket US drops the waitlist for iOS users. | Wider US access to Polymarket US. | COVERS-PMUS-IOS | secondary |
| 2026-05-28 | Polymarket | Taker rebates by 30-day volume tier (0–50% of taker fees). This date is from the rebate program page; the predictions changelog has no entry for it. | Lowers net fees for large takers. Our default model uses tier 0. | PM-TAKER | primary |
| 2026-05-29 | Polymarket US | Nevada state judge grants a preliminary injunction barring QCX LLC (Polymarket) from offering contracts in Nevada. | Nevada users stay off Polymarket US. | SBC-2026-06-02; YOGONET-2026-06-03 | secondary |
| 2026-06-10 | both (CFTC) | CFTC proposes "Prediction Markets; Public Interest Determination" (amends Rule 40.11; limits some sports contracts; 90-day review). Published about 2026-06-12; comments to 2026-07-27. | Sets listing standards. Sports props are most affected. No cost change for our categories. | CFTC-NPRM-2026-06; WILMERHALE-2026-06 | primary |
| 2026-07-01 | Polymarket US | Polymarket US taker coefficient rises from 0.05 to 0.06 (maker rebate −0.0125), then to 0.0695 on 2026-09-17. From CFTC rule filings found by search but not opened. | Costs on Polymarket US only, not the polymarket.com legs in our pairs. | PMUS-FILINGS | secondary |
| 2026-08-28 | Kalshi | Ninth Circuit (KalshiEX v. Assad, 3–0) affirms dissolution of the Nevada injunction. Sports contracts are likely not swaps. Election contracts are remanded. | Nevada can exclude Kalshi sports. The election-contract question stays open in Nevada. | CA9-25-7516; THEBLOCK-NINTH | primary |
| 2026-09-02 | Kalshi | New Jersey petitions the Supreme Court (Flaherty v. KalshiEX, No. 26-299). No cert decision found. | A grant could settle state power over DCM event contracts. | NJOAG-CERT; SCOTUS-26-299 | primary |
| 2026-09-25 | Kalshi | Sixth Circuit rules for Ohio and Tennessee. Sports contracts are not shown to be swaps, and there is no preemption. Kalshi seeks rehearing en banc on 2026-10-09. | Sports only. Deepens the circuit split. | TN-AG; THEBLOCK-2026-09-26; FOLEY-2026-11 | primary |
| 2026-10-09 | both (CFTC) | CFTC proposes defining "swap" to include event contracts (sports, political, cultural, weather). It also issues an interim final rule excluding casino-style gambling. Federal Register 2026-10-19; comments due 2026-11-18. | Aims to settle federal jurisdiction. Regime risk, not a fee change. | CFTC-9310-26; KPMG-2026-10 | primary |
| 2026-10-28 | Polymarket | Observed: about 550 of 2,000 sampled pre-2026-03-30 markets now carry non-zero fee schedules. On-chain fills later dated the switch-on (see 2026-04-28). | Older Fed, CPI and political markets became fee-paying mid-life. | cost_model.md §2; PM-GAMMA | primary |

## What this means for the gap analysis

- **2024 election pairs start late.** Kalshi had no election contracts until 2024-09-12 (briefly) and then 2024-10-02/03. Gap series for the 2024 elections should start there. Earlier Polymarket prices have no legal onshore counterpart.
- **US access stayed one-sided for the whole sample.** US persons could not legally use polymarket.com from 2022-01-03. The 2024-11-13 FBI search raised that risk, and the 2025-07-15 probe closures lowered it. Either could plausibly change how much US capital arbitrages the two venues, mostly in the 2024 election pairs.
- **Polymarket US does not link the books we price.** It opened 2025-12-03 and added Fed, CPI and politics on 2026-04-08, but it is a separate QCX order book. It should not close polymarket.com–Kalshi gaps directly. A level-shift test for Fed and CPI pairs around 2026-04-08 is reasonable; we expect a small effect at most.
- **Polymarket's cost floor rose on 2026-03-30.** Before that, our categories were fee-free on polymarket.com. New economics markets (Fed, CPI) now pay 0.05·p(1−p), about 1.25¢ per contract at p = 0.5; new political markets pay 0.04 (about 1.0¢). No-arbitrage bands should be wider for markets created after that date. Older markets in these categories started paying fees at the CLOB V2 cutover on 2026-04-28, as their on-chain fills show (`data/pm_fee_dates.csv`).
- **Kalshi maker fees (from 2025-05, quadratic from 2025-07-08) touch Fed and CPI only.** They raise the cost of passive Kalshi legs. Shutdown (KXGOVSHUT) and PRES-2024 are not maker-fee series.
- **Kalshi interest from 2024-10-10 lowers net carry on the Kalshi leg.** This matters most for long-dated pairs: the 2024 election (Kalshi settled 2025-01-20), shutdowns, and the 2026 midterms.
- **2026-04-28 is a data break, not a signal.** The CLOB V2 cutover wiped open orders and changed collateral. Exclude or flag a window around it for all Polymarket pairs.
- **State actions and CFTC rulemaking mostly concern sports.** Only Nevada's state orders (2026-03-20 and 2026-04-03 for Kalshi; 2026-05-29 for Polymarket US) reach election contracts, and Nevada is a small share of US flow. The CFTC rule dates (2026-02-04, 2026-03-12, 2026-06-10, 2026-10-09) change listing risk, not fees. We do not expect visible gap jumps on these dates; at most, use them as placebo dates.

## Sources

All accessed 2026-11-12.

| key | URL |
|---|---|
| CFTC-8302-20 | https://www.cftc.gov/PressRoom/PressReleases/8302-20 |
| CFTC-KALSHI-DCM | https://cftc.gov/filings/documents/2020/orgkexkalshidesignation201103.pdf |
| CFTC-8478-22 | https://www.cftc.gov/PressRoom/PressReleases/8478-22 |
| BLOCKWORKS-2022 | https://blockworks.co/news/cftc-fines-crypto-betting-service-polymarket-1-4-million-orders-shutdown |
| CFTC-8780-23 | https://www.cftc.gov/PressRoom/PressReleases/8780-23 |
| CFTC-8907-24 | https://www.cftc.gov/PressRoom/PressReleases/8907-24 |
| CL-KALSHI-OPINION | https://storage.courtlistener.com/recap/gov.uscourts.dcd.261465/gov.uscourts.dcd.261465.51.0_2.pdf |
| THEBLOCK-2024-09 | https://www.theblock.co/post/316176/judge-rules-cftc-exceeded-authority-in-blocking-kalshis-election-contracts |
| AXIOS-2024-09-12 | https://www.axios.com/2024/09/12/betting-elections-predictions-market-cftc-kalshi |
| DCCIR-24-5205 | https://media.cadc.uscourts.gov/opinions/docs/2024/10/24-5205-2077790.pdf |
| COINDESK-2024-10-02 | https://hotfix.coindesk.com/policy/2024/10/02/us-election-betting-court-ends-pause-on-kalshis-congressional-contracts |
| K-APY | https://help.kalshi.com/en/articles/13823847-apy-on-kalshi.md (via `cost_model.md`) |
| AXIOS-2024-11-13 | https://www.axios.com/2024/11/13/polymarket-fbi-shayne-coplan |
| THEBLOCK-2025-02 | https://www.theblock.co/amp/post/337247/cftc-acting-chair-rolls-out-roundtables-focused-on-crypto-prediction-markets |
| LSR-ROUNDTABLE | https://www.legalsportsreport.com/231844/sports-prediction-markets-roundtable-canceled-by-cftc/ |
| VIXIO-NV | https://www.vixio.com/insights/gc-nevada-regulator-tells-kalshi-cease-sports-election-contracts |
| THEBLOCK-2025-03 | https://www.theblock.co/post/348767/kalshi-sues-nevada-new-jersey-gaming-boards-after-receiving-orders-to-cease-sports-contracts |
| FORTUNE-2025-03-17 | https://fortune.com/2025/03/17/robinhood-launches-prediction-market-with-march-madness-fed-rates-as-first-offerings/ |
| SBC-2025-03-17 | https://sbcamericas.com/2025/03/17/robinhood-kalshi-sports-event-contracts/ |
| SBD-NJ | https://www.sportsbettingdime.com/news/betting/new-jersey-orders-robinhood-kalshi-to-cease-sports-event-contracts |
| IGB-NJ-PI | https://igamingbusiness.com/legal-compliance/judge-grants-kalshi-preliminary-injunction-new-jersey/ |
| COVERS-NJ-PI | https://www.covers.com/industry/kalshi-granted-temporary-injunction-in-new-jersey-sports-betting-case-apr-28-2025 |
| THEBLOCK-2025-05 | https://www.theblock.co/post/353326/kalshi-says-cftc-moved-to-dismiss-appeal-against-prediction-platform |
| K-PDF | https://kalshi.com/docs/kalshi-fee-schedule.pdf (Wayback copies listed in `cost_model.md`) |
| K-SERIES | https://docs.kalshi.com/api-reference/market/get-series.md |
| CFTC-QCX-ORDER | https://www.cftc.gov/filings/documents/2025/orgdcmqcexorderofd250709.pdf |
| CFTC-DCM-LIST | https://cftc.gov/IndustryOversight/IndustryFilings/TradingOrganizations |
| CASINOBEATS-QCEX | https://casinobeats.com/?p=158879 |
| BBG-2025-07-15 | https://www.bloomberg.com/news/articles/2025-07-15/polymarket-probe-ended-by-doj-in-win-for-crypto-bets-under-trump |
| THEBLOCK-2025-07-15 | https://www.theblock.co/news/regulation/2025-07-15-us-justice-department-and-cftc-close-probes-into-polymarket-bloomberg-362703 |
| MONDO-QCEX | https://mondovisione.com/media-and-resources/news/polymarket-acquires-cftc-licensed-exchange-and-clearinghouse-qcex-for-112-milli-2025721/ |
| CCH-MD | https://business.cch.com/srd/20250805_SRD_Kalshi-v-Martin_opinion_MD.pdf |
| YOGONET-MD | https://www.yogonet.com/international/news/2025/08/18/114873-maryland-to-delay-enforcement-against-kalshi-pending-federal-appeals-court-decision |
| COINTELEGRAPH-NAL | https://cointelegraph.com/news/cftc-no-action-polymarket-letter-qcex-event-contracts |
| SBC-2025-09-03 | https://sbcamericas.com/2025/09/03/cftc-ruling-polymarket-us-return/ |
| ALSTON-25-36 | https://www.alston.com/en/insights/publications/2025/10/cftc-advisory-25-36-sports-event-contracts |
| SBC-2025-11-25 | https://sbcamericas.com/2025/11/25/nevada-judge-dissolve-kalshi-injunction/ |
| AMENDED-ORDER-PDF | https://defirate.com/wp-content/uploads/2026/04/Polymarket-US-Amended-Order-of-Designation_Signed_11-24-2025.pdf (third-party copy of the CFTC order) |
| CFI-2025-11 | https://www.crowdfundinsider.com/2025/11/255968-polymarket-obtains-cftc-approval-of-amended-order-of-designation-allowing-for-intermediated-us-market-access/ |
| COINTELEGRAPH-PMUS | https://cointelegraph.com/news/polymarket-us-relaunch-waitlisted-users |
| THEBLOCK-PMUS | https://www.theblock.co/amp/post/381253/polymarket-begins-opening-us-app-to-users-on-waitlist |
| CFTC-9164-25 | https://www.cftc.gov/PressRoom/PressReleases/9164-25 |
| PM-CHANGELOG | https://docs.polymarket.com/changelog/predictions.md |
| COVERS-PM-NV | https://www.covers.com/industry/polymarket-temporarily-forced-out-of-nevada-jan-31-2026 |
| SBC-2026-02-02 | https://sbcamericas.com/2026/02/02/nevada-judge-initial-ban-polymarket/ |
| MASS-AG | https://www.mass.gov/news/ag-campbell-secures-court-order-that-will-block-kalshi-from-offering-unlawful-sports-wagers-in-massachusetts |
| BBG-MA-STAY | https://news.bloomberglaw.com/bloomberg-government-news/kalshi-wins-breathing-room-on-massachusetts-ban-during-appeal |
| CNBC-2026-01-29 | https://www.cnbc.com/2026/01/29/cftc-scraps-proposed-ban-on-sports-contracts-says-new-rules-coming.html |
| CFTC-9179-26 | https://www.cftc.gov/PressRoom/PressReleases/9179-26 |
| DWT-2026-03 | https://www.dwt.com/blogs/financial-services-law-advisor/2026/03/cftc-advisory-and-anprm-on-prediction-markets |
| K-ROUND | https://docs.kalshi.com/getting_started/fee_rounding.md |
| K-CHANGELOG | https://docs.kalshi.com/changelog/index.md |
| CFTC-FR-2026-05105 | https://www.cftc.gov/LawRegulation/FederalRegister/proposedrules/2026-05105.html |
| THEBLOCK-NV-KALSHI | https://www.theblock.co/post/396350/nevada-judge-extends-kalshi-ban-calls-sports-contracts-indistinguishable-from-gambling |
| KSL-NV | https://www.ksl.com/article/51469030/nevada-judge-temporarily-blocks-kalshi-from-operating-prediction-market-in-state |
| PM-FEES | https://docs.polymarket.com/trading/fees.md |
| CA3-25-1922 | https://law.justia.com/cases/federal/appellate-courts/ca3/25-1922/25-1922-2026-04-06.html |
| DEFIRATE-PMUS | https://defirate.com/news/polymarket-us-posts-256m-march-launches-politics-built-to-scale/ |
| PM-PUSD | https://docs.polymarket.com/concepts/pusd.md |
| COVERS-MD-2026-05 | https://www.covers.com/industry/maryland-appeals-court-hearing-kalshi-duck-quack-sports-betting-argue-may-2026 |
| TICKER-KALSHI | https://ticker-tracker.com/legal/litigation-tracker/kalshi |
| COVERS-PMUS-IOS | https://covers.com/industry/polymarket-removes-waitlist-launches-for-american-ios-users-may-12-2026 |
| PM-TAKER | https://docs.polymarket.com/programs/taker-rebates.md |
| SBC-2026-06-02 | https://sbcamericas.com/2026/06/02/judge-grants-ngcb-injunction-polymarket/ |
| YOGONET-2026-06-03 | https://www.yogonet.com/international/news/2026/06/03/122722-nevada-secures-court-order-against-polymarket-as-prediction-market-fight-grows |
| CFTC-NPRM-2026-06 | https://www.cftc.gov/media/14151/NPRM_PredictionMarkets060926/download |
| WILMERHALE-2026-06 | https://www.wilmerhale.com/en/insights/client-alerts/20260618-10-takeaways-from-the-cftc-event-contracts-proposed-rulemaking |
| PMUS-FILINGS | https://www.cftc.gov/filings/orgrules/rules0707269057.pdf, https://www.cftc.gov/filings/orgrules/rules09212628660.pdf, https://www.cftc.gov/filings/orgrules/rules09292630356.pdf, https://www.cftc.gov/filings/orgrules/rules10142633348.pdf (found by search; which filing carries which change was not checked) |
| CA9-25-7516 | https://cdn.ca9.uscourts.gov/datastore/opinions/2026/08/28/25-7516.pdf |
| THEBLOCK-NINTH | https://www.theblock.co/news/regulation/2026-08-28-ninth-circuit-deals-blow-to-kalshi-in-nevada-sports-betting-fight-challenging-cftcs-exclusive-jurisdiction-claim-413046 |
| NJOAG-CERT | https://www.njoag.gov/wp-content/uploads/2026/09/2026-0902_26-_PetitionForWritOfCertiorari.pdf |
| SCOTUS-26-299 | https://www.supremecourt.gov/DocketPDF/26/26-299/428826/20261008053543625_NFL%20Amicus%20Brief.pdf |
| TN-AG | https://www.tn.gov/attorneygeneral/news/2026/9/28/pr26-39.html |
| THEBLOCK-2026-09-26 | https://www.theblock.co/news/regulation/2026-09-26-kalshi-loses-appeal-over-ohio-and-tennessee-sports-betting-laws-widening-circuit-split-416937 |
| FOLEY-2026-11 | https://www.foley.com/insights/publications/2026/11/prediction-markets-overview-regulation-litigation-and-the-road-to-the-supreme-court/ |
| CFTC-9310-26 | https://www.cftc.gov/PressRoom/PressReleases/9310-26 |
| KPMG-2026-10 | https://kpmg.com/us/en/articles/2026/prediction-markets-cftc-proposal-interim-final-rule-event-contracts-reg-alert.html |
| PM-GAMMA | https://gamma-api.polymarket.com/markets (per-market `feeSchedule`; via `cost_model.md`) |
