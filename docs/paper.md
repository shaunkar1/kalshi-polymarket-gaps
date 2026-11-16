# Arbitrage or Compensation? Price Gaps Between Kalshi and Polymarket

Shaun Karani · Milestone 2 / final paper · 12 November 2026, revised 16 November 2026

## Abstract

We ask whether price gaps between matched Kalshi and Polymarket contracts are arbitrage or payment for costs and risks. The data cover 636 pairs (Fed decisions, CPI, government shutdowns and US elections, 2024–2026), each scored for resolution-divergence risk before any gap was measured, plus 55.7M aligned pair-minutes, 9.9M trades and a live order-book recorder. We build a net-P&L engine that charges fees by period, the cost of crossing both spreads, capital lock-up until each venue settles, execution latency, and the risk that the two venues resolve the same event differently.

**Gaps are common.** An executable gap of 1¢ or more appears in 39% of minutes on liquid pairs.

**Most do not survive costs.** Once spreads, fees, lock-up, execution delay and resolution risk are priced, only 11.7% of episodes have a positive expected edge. The average quoted gap is 3.9¢, against 5.4¢ to capture it. Holding every liquid episode to settlement earns 0.18¢ per contract (−0.16¢ on pairs with the same payoff), or about $2,400 over two years at a size the books could absorb.

**Hypotheses.** The pre-registered H1 test counts only fees and lock-up as costs. On that narrower measure 45% of gap-minutes fall below cost (95% CI 41–50%), so H1 is narrowly rejected. Gaps shrink over calendar time and toward resolution (H3 supported). The divergence-risk score predicts gap size within elections and CPI, but misses the pre-registered pooled test (H2 not supported).

The gaps are mostly compensation for costs and risk, not free money.

## 1. Introduction

Kalshi and Polymarket often list contracts on the same event: the next FOMC decision, a CPI print, a government shutdown, a Senate race. The two venues regularly quote different prices for what looks like the same $1 claim. If a trader can buy YES on one venue and NO on the other for less than $1 combined, the difference looks like riskless profit. This paper asks whether those gaps are real arbitrage, or payment for the costs and risks a trader bears to collect them.

The question matters for anyone using prediction-market prices as probabilities. If gaps are free money left on the table, cross-venue prices are a noisy signal and the markets are not integrated. If gaps are the price of fees, capital lock-up, execution delay and the chance that the two venues settle the same event differently, then the markets may be as integrated as their frictions allow.

We match 636 Kalshi–Polymarket pairs across four categories (Fed decisions, CPI, shutdowns and US elections, 2024–2026). Every pair is scored on a 0–3 resolution-divergence rubric before any gap is computed. We build a 1-minute price panel of 55.7M pair-minutes, and add 9.9M trades and a live order-book recorder. A net-P&L engine charges each trade the fees in force on that date, the cost of crossing both spreads, capital locked until each venue actually settles, a latency penalty and a haircut for inconsistent resolution. Three hypotheses were pre-registered before the data were examined.

The main findings:

1. **Gaps are common but mostly smaller than what it costs to capture them.** At an episode's first minute, the average quoted gap on liquid pairs is 3.9¢. Crossing both spreads costs 1.9¢, fees 1.4¢, lock-up 0.7¢, resolution risk 1.3¢ and a 5-second delay 0.06¢. Only 11.7% of episodes have a positive expected edge.
2. **The pre-registered H1 test is narrowly rejected.** It measures the gap against fees and lock-up only. On that basis, 45% of gap-minutes fall below cost, with a 95% CI of 41–50% that just excludes 50%. The rest of the gap is roughly what the risk of inconsistent resolution is worth: once that risk is priced, most gaps no longer pay.
3. **Realized profits are close to zero and could not be scaled.** On pairs with the same payoff, holding each episode to settlement loses 0.16¢ per contract. Entering 1, 5 or 15 minutes late loses more: 0.31¢, 0.46¢ and 0.56¢. Capped at 10% of each episode's traded volume, all liquid episodes together made about $2,400 over 2024–2026.
4. **Polymarket's 2026 fees made a near-zero edge negative.** On equivalent pairs, realized net P&L was +0.09¢ per contract before 30 March 2026, when new markets started paying fees. Afterwards it was −0.47¢, as fees rose from 1.1¢ to 1.7¢. Older markets started paying on 28 April, a date we read from their on-chain fills.
5. **Gaps shrink over time and toward resolution (H3 supported).** The divergence-risk rubric predicts persistent gap size in the episode regression and within elections and CPI. It misses the pooled pair-level test and the 1.5× effect-size threshold, so H2 is not supported under the pre-registered rule.

The largest gaps in the data (59–98¢) are not arbitrage at all. They are bets on how two differently worded contracts will resolve.

## 2. Institutional background

**The venues.** Kalshi is a CFTC-designated contract market (since November 2020) that trades in US dollars. Its taker fee is `0.07·C·P(1−P)` per order, rounded up to the cent, so it peaks at 1.75¢ per contract at a 50¢ price. Polymarket's international venue runs an off-chain order book that settles on Polygon in stablecoins. US persons have been barred since the CFTC's January 2022 order. Polymarket charged no trading fees on these categories until **30 March 2026**, when "Fee Structure V2" set `rate·p(1−p)` taker fees on fee-enabled markets: 5% for economics and 4% for politics. Today 241 of our 628 Polymarket markets carry a non-zero fee rate: 84 created after the change and 157 older ones. Polymarket did not publish when the older markets started paying, but every fill is on-chain and records the fee paid. Searching each market's fills shows that all 142 that could be dated started paying at the exchange upgrade on 28 April 2026, and that 15 sports-fee markets created on 11 March paid from their first fill. Kalshi pays interest on cash and positions from 10 October 2024 (3.25–4.05% APY); Polymarket pays a 4% holding reward on a few long-dated political markets.

**The trade.** Buy YES on the venue where it is cheaper and NO on the other. Both legs are fully collateralized and neither venue nets against the other, so the trader commits about $1 per contract pair until *both* venues settle. Exactly one leg pays $1 if the venues resolve the event the same way. If they resolve it differently, both legs can lose.

**Settlement differs.** Kalshi settles minutes to hours after a determination, but some markets settle much later; the 2024 presidential contract paid on inauguration day, 75 days after Polymarket resolved. Polymarket resolves through UMA's optimistic oracle (a 2-hour challenge window, 4–6 days if disputed). Contract wording also differs: "shut down *on* Feb 14" is not "a new shutdown *by* Feb 14". Our dispute catalogue documents 15 cases, 8 of which diverged across venues.

**Regulation.** Kalshi could not list election contracts until a September 2024 court ruling, so 2024 election pairs only overlap from October 2024. The full timeline, from Kalshi's 2020 designation to the CFTC's October 2026 swap-definition proposal, is in [regulatory_timeline.md](regulatory_timeline.md). Section 8 summarizes what it implies for the gaps.

## 3. Data

All data come from public APIs; the [data appendix](data_appendix.md) lists sources, coverage and counts.

- **Catalog and pairs.** 14,007 markets (6,519 Kalshi, 7,488 Polymarket) in the four categories. Rule-based matching plus hand review gives 636 pairs: 456 *equivalent* (same payoff), 176 *subset* (one venue's YES implies the other's) and 4 *mismatched*. Each pair carries a rationale and four rubric flags: wording, source, timing and oracle. The score R = min(3, sum of flags) was frozen before any gap statistic was computed.
- **Prices.** Kalshi 1-minute candles give bid, ask and last. Polymarket's price history gives a 1-minute midpoint, but only in windows of 15 days or less. In total: 57.1M Kalshi and 727.9M Polymarket price rows.
- **Trades.** 4.76M Kalshi fills and 5.18M Polymarket fills (Data API, and on-chain fills before 2026). They cover every paired market, except 3 Polymarket markets truncated at 300k fills.
- **Order books.** A recorder on an always-on server has snapshotted the top 10 levels of every open pair on both venues about every 45 seconds since 28 October 2026. That covers the 3 November 2026 midterms.
- **Panel.** Each pair is aligned on a 1-minute grid. Each side's last observation is carried forward for at most 60 minutes, and Polymarket's placeholder 0.50 midpoints from empty books are dropped. 613 pairs overlap on both venues, giving 38,706 pair-days.
- **Main sample.** The *liquid* pairs: at least 25,000 Kalshi contracts and $100,000 of Polymarket volume. That is 305 pairs (257 equivalent): 157 election, 82 Fed, 57 CPI and 9 shutdown pairs, covering 25,207 pair-days.

## 4. Gaps before costs

For each pair-minute, the *quoted gap* is |mid_K − mid_P|. The *executable gap* buys YES on the cheaper venue at its ask and sells it on the other at its bid:

`g_exec = max(bid_K − ask_P, bid_P − ask_K, 0)`

Polymarket's historical bid and ask are not observed. They are estimated as the midpoint ± the median effective half-spread of that pair's fills in that month: |fill price − minute midpoint|. On the 648 market-days where the recorder also observed the book, this estimate has the same median as the quoted half-spread (0.5¢), with a rank correlation of 0.70. For subset pairs only one direction counts, because the subset contract should never trade above the superset. An **episode** is a run of consecutive minutes with `g_exec ≥ 1¢`; it is *persistent* if it lasts at least an hour.

Milestone 1 established the pre-cost picture, which is unchanged here:
- **Frequency.** Gaps are frequent but small. On liquid equivalent pairs the mean quoted gap is 2.4¢. An executable gap of at least 1¢ appears in 39% of minutes, at least 3¢ in 15% and at least 5¢ in 5%.
- **Duration.** Episodes last a median 35 minutes.
- **By category.** Fed and CPI pairs are the tightest; elections and shutdowns the widest (Figure 1).
- **Divergent resolution.** Seven pairs resolved inconsistently: four shutdown pairs whose wording differed, and three CPI pairs tied to the October 2025 print that was never published. Their gaps reached 59–98¢.

![Figure 1. Share of minutes with a quoted gap above each threshold, liquid equivalent pairs (Milestone 1).](figures/fig1_gap_exceedance.png)

## 5. The net-P&L engine

The engine implements the [cost model](cost_model.md) for every episode and every gap-minute. Amounts are dollars per contract pair for a 100-contract order. All code is in `src/kpgap/netpnl.py`.

| component | how it is charged | source |
|---|---|---|
| Spread crossing | Kalshi at its ask or bid. Polymarket at mid ± the pair-month effective half-spread from fills. | candles; 3.2M Polymarket fills |
| Kalshi fee | `ceil_cent(0.07·C·P(1−P))` per order. Maker variant: 0.0175 on Fed and CPI series from 2025-07-08. | fee schedules 2023–2026 |
| Polymarket fee | `rate·p(1−p)`, using each market's current Gamma fee schedule. Zero before 2026-01-05. Older markets are charged from the switch-on their on-chain fills show (28 April 2026 for most), and never in a sensitivity case. | Gamma, 628 markets; Polygon receipts |
| Lock-up | Each leg's cash outlay × (3-month T-bill − Kalshi interest, or Polymarket holding reward) × time until *that venue* settles | FRED DTB3; observed settlement times |
| Ramps and gas | Rebalancing half the payout across venues at 2.0 + 2.5 bps; gas is zero with a relayer wallet | bridge quotes |
| Latency | The gap closes by 0.20–0.27¢ on average in the minute after an episode starts. A delay of δ seconds costs that closure × E\|Δp(δ)\|/E\|Δp(60 s)\|, measured from same-side trades: 0.22 at 2 s, 0.30 at 5 s, 0.41 at 10 s. | 1-minute panel; trades |
| Resolution risk | If the venues resolve inconsistently, both legs lose, so the trade is worth `g − π_R`. π_R is estimated from our closed pairs: the Jeffreys posterior per rubric score, pooled to be non-decreasing in R. π = 0.71% at R = 0 and 1.46% at R ≥ 1 (7 inconsistent outcomes in 581 pairs). | closed pairs |
| Depth | Size is capped at 10% of the smaller venue's traded volume during the episode | trades |

The **break-even gap** is the sum of fees, lock-up, ramps, latency (base case 5 s) and π_R. The **expected net edge** of an episode is its executable gap at the first minute minus the break-even. The **realized net P&L** instead holds the trade to settlement and pays each leg on that venue's actual outcome. It is defined for closed pairs only, and it replaces the risk haircut with what actually happened.

## 6. Results

All results use the liquid sample unless stated. Every table is generated by `scripts/analysis.py` into [final_tables.md](results/final_tables.md).

### 6.1 H1: do gross gaps fall below all-in costs?

The pre-registered test counts *gap-minutes*, minutes with an executable gap of at least 1¢. For each, it asks whether the gap is no larger than the all-in cost `c` of trading at that minute. `c` covers fees, lock-up net of interest, and ramps. As registered, it excludes latency and resolution risk. H1 is supported if the share of gap-minutes with `g_exec ≤ c` is above 50% and the lower bound of a pair-bootstrap 95% CI also clears 50%. It is rejected if the upper bound is below 50%.

| sample | pairs | gap-minutes | share with g_exec ≤ c | 95% CI | verdict |
|---|---|---|---|---|---|
| liquid, equivalent (main) | 250 | 12.29M | 45.4% | [41.4%, 49.6%] | rejected |
| liquid, all labels | 271 | 12.40M | 45.1% | [41.1%, 49.3%] | rejected |
| all pairs | 497 | 16.05M | 45.5% | [40.9%, 49.8%] | rejected |

**H1 is narrowly rejected under the pre-registered rule.** The CI's upper bound is 49.6%, and the median of `g_exec / c` is 1.08, above the registered target of 1. On fees and lock-up alone, a little over half the gap-minutes would pay. The verdict turns on a small margin. Charging older Polymarket markets from 30 March, rather than from their observed 28 April switch-on, gives 46.3% with an upper bound of 50.5%, which is inconclusive. Counted by episode rather than by minute, 58% of episodes have a median gap at or below their entry cost.

In every category, more gap-minutes are above fees and lock-up than below them. Only 19% of CPI gap-minutes are below, because CPI costs are the lowest (1.2¢ on average). The figures are 40% for the Fed, 43% for shutdowns and 47% for elections. Elections supply 10.5M of the 12.3M gap-minutes, so the pooled result is mostly an election result.

The Milestone 1 preview used a flat 3¢ benchmark and found 62% below cost. The cost model shows that 3¢ was too high for most minutes. Polymarket charged nothing on these categories before 30 March 2026, and lock-up is small for short horizons. It was too low for long-dated 2026 election pairs.

**Falsification check.** The registered falsifier is "most gap-minutes profitable after costs, with the profit lasting long enough to trade on". Profits do not last. The table holds the trade direction fixed and enters 1, 5 or 15 minutes after the signal at the prices then observed.

| entry | expected net (¢) | share with expected net > 0 | realized net (¢), closed pairs |
|---|---|---|---|
| at the signal minute | −1.51 | 11.6% | −0.16 |
| 1 minute later | −1.66 | 11.8% | −0.31 |
| 5 minutes later | −1.81 | 11.7% | −0.46 |
| 15 minutes later | −1.91 | 11.5% | −0.56 |

![Figure 2. Share of liquid episodes with a positive expected edge as each cost is charged in turn. Fees remove 31–44% of episodes; pricing resolution risk leaves 9–18%.](figures/fig6_cost_layers.png)

### 6.2 What the gap pays for

Table 1 splits the quoted gap at each episode's first minute into its costs. Whatever is left is the *unexplained* part, the edge a trader would keep in expectation.

| category | quoted gap | spread crossing | fees | lock-up | latency (5 s) | resolution risk | unexplained | episodes with unexplained > 0 |
|---|---|---|---|---|---|---|---|---|
| Fed | 3.69 | 2.02 | 1.35 | 0.36 | 0.07 | 0.72 | −0.87 | 17.8% |
| CPI | 3.93 | 2.02 | 1.12 | 0.06 | 0.08 | 1.46 | −0.83 | 11.8% |
| election | 3.91 | 1.86 | 1.39 | 0.86 | 0.06 | 1.46 | −1.73 | 10.2% |
| shutdown | 3.60 | 1.67 | 1.32 | 0.29 | 0.06 | 1.46 | −1.23 | 9.0% |
| all liquid | 3.86 | 1.89 | 1.37 | 0.70 | 0.06 | 1.32 | −1.50 | 11.7% |
| persistent (≥ 60 min) | 4.22 | 1.78 | 1.35 | 0.84 | 0.06 | 1.37 | −1.21 | 17.6% |

*Table 1. Decomposition of the quoted gap at episode entry, ¢ per contract, means over liquid episodes. Ramps add 0.02¢ to every row.*

**Spreads and fees.** Crossing both spreads takes about half of the average quoted gap, and fees take another third. Kalshi's fee peaks at 1.75¢ at a 50¢ price, and Polymarket's new fees add up to 1.25¢ more.

**Lock-up.** Lock-up matters mainly for elections, where capital can be tied up for months. The 2024 presidential pair is the clearest case: Kalshi paid on inauguration day.

**Latency.** Latency is a small cost at seconds scale. The gap closes by about 0.2¢ in the minute after it opens, and less than a third of that move happens within 5 seconds.

**Resolution risk.** The haircut is 0.7¢ at R = 0 and 1.5¢ at R ≥ 1. Together with lock-up, it is what separates the "about half pay" result of the pre-registered test from the "one in nine pays" result here.

![Figure 3. The quoted gap at episode entry (diamonds) against the costs of capturing it (stacked bars), ¢ per contract. In every category costs exceed the average gap.](figures/fig7_gap_decomposition.png)

**Realized P&L.** The realized P&L holds each episode to settlement and pays each leg on its venue's actual outcome. It replaces the risk haircut with what happened.

| group | episodes | break-even (¢) | expected net (¢) | realized net (¢) | realized net > 0 | realized $, depth-capped |
|---|---|---|---|---|---|---|
| all liquid | 89,719 | 3.47 | −1.50 | +0.18 | 41.2% | 2,372 |
| equivalent pairs | 88,127 | 3.48 | −1.51 | −0.16 | 40.8% | 2,151 |
| persistent episodes | 38,907 | 3.65 | −1.21 | +0.27 | 51.2% | 296 |
| equivalent, before 2026-03-30 | 48,984 | 3.29 | −1.24 | +0.09 | 46.1% | 4,197 |
| equivalent, from 2026-03-30 | 39,143 | 3.73 | −1.86 | −0.47 | 34.2% | −2,046 |
| same, if older Polymarket markets were never charged | 39,143 | 3.25 | −1.38 | +0.03 | 44.3% | 81 |
| elections, 2024 | 7,699 | 2.66 | −0.69 | +0.77 | 70.7% | 2,447 |
| elections, 2026 | 56,767 | 3.95 | −1.88 | −0.39 | 35.0% | −1,147 |

*Table 2. Net P&L per contract. Depth-capped dollars trade min(100, 10% of the smaller venue's volume during the episode) contracts per episode.*

**Overall.** The realized edge is close to zero, and the dollars are trivial. Over two years, every liquid episode traded at the size its books could plausibly absorb made about $2,400 in total. In the most favorable case, filled at Polymarket's midpoint with no spread, the total is $8,100.

**Where money was made.** The 2024 election episodes earned 0.77¢ per contract and won 71% of the time. That was before Polymarket charged fees, when the Kalshi leg also earned interest.

**What the fees changed.** On equivalent pairs, the realized edge before Polymarket's 30 March 2026 fee change was already only +0.09¢ per contract. New markets paid fees from 30 March. Older markets, which carry most fee-charged episodes, started paying at the exchange upgrade on 28 April (Section 2).
- **With the observed dates.** Average fees rose from 1.1¢ to 1.7¢. The edge turned negative (−0.47¢), and the share of episodes with a positive expected edge fell from 14.5% to 8.0%.
- **If older markets had never been charged,** fees would have risen only to 1.2¢ and the edge would have stayed near zero (+0.03¢).

The fees removed a near-zero edge rather than a real one. The all-pairs average before March 2026 (+0.67¢) is mostly two shutdown pairs that resolved inconsistently, discussed next.

**Inconsistent resolutions did not hurt.** In the liquid sample, the only inconsistent resolutions were two shutdown pairs whose wording differed ("mismatched"). The gap trade there *won* 37¢ per contract on average, because the cheaper side was the one whose contract paid. The haircut assumes the trader loses when the venues diverge. That is conservative for this sample, but it is not safe to drop, because the sign depends on which wording the market misprices.

### 6.3 Execution delay

The expected edge falls steadily with delay (Figure 4). From the signal minute to 15 minutes later, Fed and CPI episodes lose a further 0.6¢, elections and shutdowns about 0.4–0.5¢. The second-scale latencies the schedule asked for (2, 5 and 10 seconds) cost 0.04–0.11¢. For a co-located bot, latency is not the binding constraint. For a person watching two screens, it is.

![Figure 4. Mean expected net edge per contract by execution delay after a gap opens, liquid pairs. Seconds-scale delays are scaled from the observed one-minute closure using trade-based price-move ratios; minute delays use observed prices.](figures/fig9_delay.png)

### 6.4 H2: are persistent gaps larger where resolution can diverge?

The pre-registered test has two parts and a size threshold:
- **Correlation.** A positive Spearman correlation between the rubric score R and the pair's time-weighted persistent gap, with one-sided p < 0.05.
- **Regression.** A positive, significant coefficient on R in an episode-level regression with controls.
- **Size.** R ≥ 2 pairs should have mean persistent gaps at least 1.5× those of R = 0 pairs.

| test | estimate | p (one-sided) | criterion met? |
|---|---|---|---|
| Spearman ρ, pair level (260 pairs) | 0.10 | 0.059 | no |
| Episode regression: ¢ per rubric point (38,907 persistent episodes; controls and category effects; pair-clustered s.e. 0.23) | +0.98 | < 0.001 | yes |
| Same, adding label dummies | +0.55 | 0.002 | yes |
| Mean persistent gap, R ≥ 2 vs R = 0 | 1.02× | — | no (needs 1.5×) |

**H2 is not supported under the pre-registered rule.** The pair-level correlation just misses, and the effect is far below the size threshold. The persistent-gap means by score are not monotone: 3.9¢ at R = 0, 6.7¢ at R = 1, 3.7¢ at R = 2 and 4.3¢ at R = 3.

The evidence is stronger within categories, where R varies for reasons other than category. Within elections (151 pairs) ρ = 0.61 (p < 0.001), and within CPI (30 pairs) ρ = 0.34 (p = 0.03). Within Fed (ρ = 0.09) and shutdowns (ρ = 0.26, 9 pairs) the correlation is not significant.

**Divergence risk is real but concentrated.** Seven of 581 closed pairs resolved inconsistently. All seven were shutdown or CPI pairs with specific wording or data-release problems, and in each their gaps reached 59–98¢. A four-flag rubric spreads that risk evenly over every pair with a wording or timing difference, so it predicts large gaps only weakly.

### 6.5 H3: do gaps shrink over time and near resolution?

The outcome is the normalized gap |mid gap|/√(P(1−P)), ×100. Dividing by √(P(1−P)) removes the mechanical shrinking of every gap near 0 or 1.

| sample | pairs | calendar slope per month | p (slope < 0) | >30 days minus <1 day | p (shrinks) |
|---|---|---|---|---|---|
| all (category effects) | 279 | −0.18 | < 0.001 | +1.77 | 0.001 |
| Fed | 70 | −0.11 | < 0.001 | +2.33 | < 0.001 |
| CPI | 57 | +0.28 | 0.95 | +3.08 | < 0.001 |
| elections | 143 | −0.21 | < 0.001 | +1.20 | 0.053 |
| elections, 2026 cycle | 63 | −0.41 | < 0.001 | +3.65 | < 0.001 |
| shutdowns | 9 | −0.62 | 0.068 | −1.61 | 0.61 |

**H3 is supported.** Both registered criteria hold in the pooled sample:
- **Over calendar time,** the normalized gap falls by 0.18 per month. It falls for the Fed and elections, but not for CPI.
- **Toward resolution,** it is 1.77 smaller in the last day than more than 30 days out.

Scheduled releases (Fed, CPI) and the 2026 elections tighten sharply toward resolution. Shutdown gaps widen instead. The near/far contrast cannot be estimated for the 2024 election cycle alone, because its pairs overlap for only two calendar months. Milestone 1 found that 2024 alone widened into election day (4.0 to 15.8 on 1-minute midpoints). The pooled election coefficient is therefore weaker than the 2026 one.

![Figure 5. Normalized gap by days to resolution and category (Milestone 1). The pooled election line rises in the last day only because of the 2024 cycle.](figures/fig2_gap_vs_time_to_resolution.png)

### 6.6 Break-even gaps and sensitivity

The median break-even gap by category and days to settlement is shown below. It combines fees, lock-up, ramps, a 5-second delay and the risk haircut.

| category | <1 day | 1–7 days | 7–30 days | >30 days | median executable gap at entry |
|---|---|---|---|---|---|
| Fed | 2.56 | 1.77 | 1.93 | 2.72 | 1.1–1.5 |
| CPI | 2.84 | 2.28 | 2.58 | 3.02 | 1.3–1.5 |
| election | 2.85 | 3.02 | 3.04 | 4.09 | 1.0–1.5 |
| shutdown | 2.12 | 2.98 | 3.03 | 3.58 | 1.1–1.5 |

*Table 3. Median break-even gap and median executable gap at entry, ¢ per contract.*

The typical executable gap is well below the break-even in every cell, at roughly 35–65% of it. Break-even is lowest 1–30 days before a Fed decision, at about 1.8–1.9¢. Elections more than a month out need over 4¢, because capital is locked for months and Polymarket's 2026 political markets charge fees.

![Figure 6. Break-even gap before latency and risk, by the Kalshi leg's price, for a 1-day and a 90-day hold, with and without Polymarket's 5% economics fee (r = 4%, Kalshi interest 3.5%).](figures/fig8_breakeven.png)

**Sensitivity.** Each case changes one assumption and recomputes every episode (Figure 7). The share of episodes with a positive expected edge ranges from 4.5% to 40.1%.

| case | share with expected net > 0 | realized net (¢) |
|---|---|---|
| base case | 11.7% | +0.18 |
| no risk haircut | 40.1% | +0.18 |
| Polymarket filled at its midpoint (no spread) | 24.4% | +1.03 |
| no lock-up cost | 20.0% | +0.83 |
| Kalshi leg as a maker on maker-fee series | 14.8% | +0.32 |
| older Polymarket markets never charged fees | 13.2% | +0.40 |
| no latency / 2 s / 10 s | 12.6% / 11.9% / 11.4% | +0.24 / +0.20 / +0.15 |
| 10-contract / 1,000-contract orders | 11.1% / 11.7% | +0.13 / +0.18 |
| risk-free rate + 2 pp | 7.2% | −0.57 |
| Polymarket spread × 2 | 6.8% | −0.67 |
| risk haircut × 2 | 4.5% | +0.18 |

The two assumptions that matter most are the resolution-risk haircut and the Polymarket spread estimate. Even with no haircut at all, only 40% of episodes clear costs, and the average expected edge is still negative (−0.18¢). The spread estimate is checked against the recorded books, which match its median (0.5¢), but before October 2026 it is inferred, not observed.

![Figure 7. Share of liquid episodes with a positive expected edge when one assumption changes (base case 11.7%).](figures/fig10_sensitivity.png)

## 7. Exploratory analyses

The analyses in this section were not pre-registered, so they describe how the gaps behave rather than test a claim. All use the liquid equivalent pairs and are generated by `scripts/explore.py` into [explore.md](results/explore.md).

### 7.1 Time of day barely matters

Kalshi serves US customers and Polymarket a global one, so gaps might widen when US traders are asleep. They hardly move. The mean quoted gap is 2.36¢ in US trading hours (weekdays 09:00–16:59 ET), 2.40¢ overnight (00:00–05:59 ET) and 2.36¢ at weekends. Every hour of the week lies between 2.30¢ and 2.47¢ (Figure 8). Kalshi's own bid–ask spread moves just as little: 2.20¢, 2.30¢ and 2.24¢ in the same windows.

![Figure 8. Mean quoted gap by weekday and hour (US Eastern), liquid equivalent pairs. The colour scale spans only 0.2¢.](figures/fig11_hour_of_week.png)

### 7.2 Neither venue clearly leads

**One-minute correlations are small.** Correlations of 1-minute price changes across the venues peak at 0.02–0.10, one minute after a Kalshi move (Figure 9, left). That offset may partly reflect how each venue timestamps its minute data, so it is weak evidence of leadership.

**Who closes a gap depends on the market.** Take every case where a gap of at least 2¢ closed to 0.5¢ or less within 30 minutes.
- **Fed, CPI and 2024 elections.** Kalshi's price did most of the moving: 67%, 61% and 65% of the move. Kalshi usually converged to Polymarket.
- **2026 elections.** The roles reverse, and Polymarket did 75% of the moving.

![Figure 9. Left: correlation between Kalshi's 1-minute price change and Polymarket's change L minutes later. Right: share of the closing move made by each venue when a 2¢ gap closes within 30 minutes.](figures/fig12_lead_lag.png)

### 7.3 Gaps take about an hour to halve

An AR(1) model of each pair's demeaned 1-minute gap gives its half-life (Figure 10). Median half-lives:

| group | half-life |
|---|---|
| CPI | 52 minutes |
| 2024 elections | 64 minutes |
| shutdowns | 73 minutes |
| Fed | 122 minutes |
| 2026 elections | about 6.7 hours (400 minutes) |

The 2026 election gaps are slow-moving levels on long-dated markets rather than brief mispricings. Half-life is not related to volume (Spearman ρ = 0.10).

![Figure 10. Left: half-life of each pair's gap, with the median for each group. Right: half-life against Polymarket volume.](figures/fig13_half_life.png)

### 7.4 Where and when the gaps were

Figure 11 shows the weekly normalized gap for each market family from 2024 to 2026.
- **Largest gaps:** early Fed markets (spring 2024), shutdown markets around the 2024 election and again in early 2026, and governor races in late 2025.
- **2026 midterms:** gaps narrow steadily as election day nears, as H3 found.
- **Polymarket's fee change:** no visible break around it, which matches the formal test in Section 8.

![Figure 11. Weekly price-normalized gap by market family, with four dates from the regulatory timeline marked.](figures/fig14_calendar.png)

### 7.5 How much could actually be traded

The recorder captured 10 levels of both books for every open pair from 28 October to 12 November 2026, including election night. For 1.07M pair-snapshots of equivalent pairs, we walked both books and computed the profit after both venues' taker fees at sizes from 1 to 10,000 contracts. Lock-up and resolution risk are not charged, so these are upper bounds. The recorder fetched the two venues a few seconds apart within each cycle, so a cross could be an artifact of a price moving in between. Almost none are. Of the snapshots profitable at a given size, at least 97% are still profitable at that size in the pair's next snapshot, about 45 seconds later, and 98% of the dollar profit persists. The recorder has fetched both venues at once since 16 November, about 0.1 seconds apart.

| trade size | elections | Fed | CPI |
|---|---|---|---|
| 1 contract | 21.3% | 12.5% | 3.2% |
| 100 contracts | 16.6% | 8.9% | 2.1% |
| 1,000 contracts | 9.6% | 5.9% | 0% |
| 10,000 contracts | 2.4% | 2.4% | 0% |

*Table 4. Share of pair-snapshots profitable after fees, by trade size.*

**How much was on the table.** Summed across all pairs, the profit after fees peaked at about $600–700 per snapshot on 31 October–2 November. It fell to almost nothing once polls closed (Figure 12). The largest single opportunity was about $300, in the Michigan Senate race on 31 October. Books recorded after 12 November, when only Fed pairs still had matched books, look the same: 14% of snapshots profitable at 1 contract, 9% at 1,000 and 2% at 10,000.

![Figure 12. Left: share of pair-snapshots profitable after taker fees, by trade size. Right: profit available after fees across all pairs at each recorder snapshot, 28 October to 12 November 2026.](figures/fig15_book_capacity.png)

### 7.6 Would a bot have made money?

Figure 13 shows three trading rules applied to every liquid episode, each sized at min(100, 10% of the smaller venue's episode volume) and held to settlement.

| rule | trades | total, Apr 2024–Nov 2026 | worst drawdown |
|---|---|---|---|
| trade every gap | 20,469 | $2,372 | −$4,264 |
| only when expected edge > 0 | 3,355 | $3,665 | −$1,108 |
| same, with a $10,000 bankroll | 1,739 | $1,929 | −$487 |

**Trading every gap.** This rule swings with a few large outcomes, mostly the two shutdown pairs whose wording differed, and loses steadily on 2026 election pairs.

**Filtering on expected edge.** Trading only episodes with a positive expected edge gives a smoother curve.

**With a $10,000 bankroll.** The cash for both legs stays locked until settlement, which cuts the profit to $1,929. That is about 3% a year above the T-bill rate.

**Out of sample.** The filter's resolution-risk haircut and spread estimates come from the whole sample, which flatters it. We reran it with only the inputs a trader would have had at the time: each episode uses its pair's latest earlier spread estimate and a haircut from pairs that had already closed. That is possible from December 2024 and covers 75,606 of the 86,067 closed liquid episodes. The two versions agree on 92% of trade decisions. Over that period the filter earns $1,089 with real-time inputs against $1,596 with in-sample inputs, and $1,003 against $850 with the $10,000 bankroll. Most of its value survives out of sample, but the amounts stay small.

![Figure 13. Cumulative realized net P&L of three trading rules over 2024–2026, net of fees, spreads, 5-second latency and lock-up.](figures/fig16_strategies.png)

### 7.7 The final hours

The H3 test compares whole days, and the <1-day bucket has smaller gaps than the >30-day bucket. Within the last day, though, gaps widen sharply as results arrive and one venue updates before the other (Figure 14).

| group | 24 hours out | final hour |
|---|---|---|
| Fed | 2.5 | 3.2 |
| CPI | 7.6 | 12.0 |
| 2026 elections | 2.8 | 7.5 |
| 2024 elections | 7.2 | 92 |

*Normalized gap ×100.*

![Figure 14. Normalized gap in the 24 hours before resolution, 10-minute steps with 30-minute smoothing. The 2024 election line runs off the scale in the final hour.](figures/fig17_final_day.png)

## 8. Regulation and market structure

The [regulatory timeline](regulatory_timeline.md) lists 55 dated events from 2020 to October 2026, with sources and confidence tags. Four matter for this paper.

1. **Kalshi's election contracts are recent.** A September 2024 district-court ruling and an October 2024 appeals-court denial of a stay let Kalshi list election contracts. That is why 2024 election pairs overlap only from October 2024, and why the 2024 cycle cannot support a calendar trend on its own.
2. **US access stayed one-sided throughout.** US persons have been barred from polymarket.com since the CFTC's January 2022 order. Polymarket US opened in December 2025 and listed Fed, CPI and politics markets on 8 April 2026, but it is a separate order book (QCX LLC) and is not in our pairs. The arbitrage measured here needs capital on both sides of a legal boundary. That is a cost the model cannot price, and it may explain part of the residual.
3. **Polymarket's fees are the only event that clearly moved the economics.** From 30 March 2026, Fee Structure V2 charged 4–5% × p(1−p) on new markets in these categories. Older markets started paying at the exchange upgrade on 28 April, which we date from their on-chain fills. On equivalent pairs, the average fee per contract rose from 1.1¢ to 1.7¢, and realized net P&L went from +0.09¢ to −0.47¢ (+0.03¢ if older markets had never been charged). The **mid-to-mid** gap did not jump: a pair fixed-effects test within 21 days of the date finds no significant shift (−0.25, p = 0.54). Nor did it jump when Polymarket US listed Fed and CPI on 8 April (Fed and CPI pairs: +1.6, p = 0.14), or at the 28 April order-book cutover (+0.29, p = 0.54). Gaps did not widen to make room for the new fees. The new fees simply left fewer profitable gaps.
4. **Most litigation and rulemaking concerns sports.** State actions against Kalshi, the CFTC's 2026 rulemaking (an advance notice in March, a proposed rule in June, and the October proposal to define event contracts as swaps) mostly concern sports. They change listing risk, not the cost of these trades. Nevada's orders are the only ones that reach election contracts.

## 9. Limitations

- **Polymarket's bid and ask are inferred before October 2026.** They come from fills against the minute midpoint. The recorded books agree on the median, with a rank correlation of 0.70, but the estimate is noisy for thin pair-months. A spread twice as wide would leave only 6.7% of episodes profitable; no spread would leave 24%.
- **Sub-minute dynamics are modelled, not observed.** Trades are sparse in thin markets, which biases short-lag price moves down and the latency cost with them. The cost is small either way.
- **The risk haircut is estimated from seven events.** It is pooled to be monotone and assumes the divergence goes against the trade. That assumption was conservative in this sample, where the gap trade won on the only two liquid inconsistent pairs.
- **Depth is a proxy.** "10% of traded volume" is a rule of thumb. The 3 largest Polymarket markets are truncated at 300k fills, which understates their depth.
- **Matching is rule-based with hand review.** A hand audit of a stratified random 10% of pairs (64 of 636) found no matching errors, which puts the error rate below 4.6% at 95% confidence ([pair_audit.md](pair_audit.md)). One earlier error, outside the sample, was fixed before the analysis. 23 pairs never overlapped in time.
- **Some costs are outside the model:** legal access, KYC, tax treatment, and the operational risk shown by Polymarket's duplicate FOMC event, which the rubric scored 0.

## 10. Conclusion

Kalshi and Polymarket disagree often, but rarely by more than it costs to act on the disagreement. A typical gap is about 4¢, against 5.4¢ to capture it:
- 1.9¢ to cross two spreads
- 1.4¢ in fees
- 0.7¢ to lock up capital until both venues settle
- about 1.3¢ for the chance that the venues settle the same event differently

The pre-registered H1 test, which leaves resolution risk out, narrowly finds that a little over half of gap-minutes clear fees and lock-up. Once resolution risk is priced, 88% of episodes are unprofitable in expectation. In realized terms, holding every liquid gap to settlement made a fraction of a cent per contract, a few thousand dollars over two years at a size the books could absorb. After Polymarket's 2026 fee change, it lost money. The recorded order books say the same at the level of single trades: crosses that pay after fees appear in up to a fifth of snapshots and persist from one snapshot to the next, but mostly for a few contracts, and they are rare beyond a thousand. A filter that trades only gaps with positive expected edge keeps most of its value out of sample, but it earns only about $1,000 over two years.

Gaps shrink as the venues mature and as scheduled events approach, consistent with integrated markets limited by frictions. The divergence-risk rubric explains gap size within elections and CPI, but not across the pooled sample at the strength we pre-registered. The largest gaps in the data are not mispricings: they are disagreements about how two differently worded contracts will resolve. They are better read as a price on wording risk than as free money.

**Answer to the research question:** the gaps are mostly payment for costs and risk, not arbitrage.

## Appendix: materials in the repository

- [data_appendix.md](data_appendix.md): sources, coverage, counts, filters and known gaps.
- [cost_model.md](cost_model.md): the full cost specification with sources.
- [hypotheses.md](hypotheses.md): pre-registration.
- [resolution_rubric.md](resolution_rubric.md) and [case_studies.md](case_studies.md): rubric, dispute catalogue and six divergence case studies.
- [pair_audit.md](pair_audit.md): the 10% hand audit of matched pairs.
- `data/pm_fee_dates.csv` (from `scripts/fee_dates.py`): when each older Polymarket market started paying fees, read from on-chain fills.
- [regulatory_timeline.md](regulatory_timeline.md): the timeline.
- [results/final_tables.md](results/final_tables.md): every table in this paper, with additional rows.
- [results/election_night.md](results/election_night.md): the 2026 midterms on recorded order books.
- [results/explore.md](results/explore.md): the exploratory analyses in Section 7.
- `scripts/run_pipeline.sh`: rebuilds every result from the public APIs.

