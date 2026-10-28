# Divergence case studies

There are six matched pairs here. In five of them the two venues **resolved in opposite directions**. In the sixth, the 2024 presidential race, a gap persisted for a month even though both venues paid out the same way. Statistics come from [`results/case_stats.md`](results/case_stats.md), produced by `scripts/case_studies.py`. All P&L figures are before costs.

In every chart, prices are YES prices in the Kalshi market's own terms. The "naive arb" is the v0 rule: at the first minute of each episode where the executable gap is at least 1¢, buy one unit of YES on the cheaper venue and one unit of NO on the dearer venue, then hold both legs to resolution. Each leg pays out on its own venue's actual result.

The lesson is the same in all six cases. **The largest gaps in the sample are not mispricings. They are prices for the chance that the venues resolve differently.** A trader who treats them as arbitrage is taking a binary bet on how the resolution rules will play out.

| # | Case | Rubric score | Max gap | Kalshi / Polymarket result | Naive arb (1 unit per episode) |
|---|---|---|---|---|---|
| 1 | Shutdown on Feb 14, 2026 | 2 | 82¢ | YES / NO | 176 episodes: buying Kalshi made +$140, buying Polymarket lost $37 |
| 2 | Shutdown in 2024 | 3 | 98¢ | NO / YES | 495 episodes: the 336 that bought Polymarket won on both legs, the 159 that bought Kalshi lost on both |
| 3 | Shutdown or lapse on Mar 23, 2024 | 2 | 95¢ | NO / YES | 12 of 12 episodes lost, −$10 |
| 4 | October 2025 CPI (never published) | 2 | 59¢ | NO / YES | all 86 episodes lost, −$84 |
| 5 | Polymarket duplicate event, Sept 2026 FOMC | 0 | 19¢ | NO / YES | 139 of 140 episodes lost, −$136 |
| 6 | 2024 presidential election | 3 | 8¢ | YES / YES | 186 episodes, +$2.42 in total (about 1.3¢ each), no losses |

## 1. "Shut down on Feb 14" vs. "a new shutdown by Feb 14" (2026)

![](figures/case_shutdown_2026_02_14.png)

**The two contracts:**
- **Kalshi** (`KXGOVTSHUTDOWN-26FEB14`) pays YES if the government is "at least partially shut down due to a lapse of appropriations at 10:00 AM ET on Feb 14, 2026".
- **Polymarket** ("Government shutdown on Saturday?") pays YES only if OPM announces a **new** shutdown by Feb 14. It adds that "a continuation, without any reopening, of the partial government shutdown which began on January 31, 2026, will not qualify."

**What happened.** For six days the two venues priced the contracts as if they were the same, with both mids moving together between 0.55 and 0.95. On Feb 13 the market focused on the "new shutdown" clause. Polymarket fell to about 0.15 while Kalshi stayed near 0.9, and the gap peaked at **82¢** (Feb 13, 19:57 UTC). Kalshi paid YES and Polymarket paid NO.

**What the naive arb did.** The 138 entries that bought Kalshi YES and Polymarket NO won on both legs, close to $1 each. The 38 entries that went the other way lost on both legs. The P&L is set entirely by which side of the rule difference each entry happened to land on, not by convergence.

**Rubric.** The flags are W=1 (a new shutdown vs. the state of the government at 10am) and T=1 (a 10:00 ET snapshot vs. a deadline at end of day), for a score of 2.

## 2. "Shutdown in 2024" vs. a lapse-inclusive Polymarket contract

![](figures/case_shutdown_2024.png)

**The two contracts:**
- **Kalshi** (`SHUTDOWNBY-24`) asks whether the government was shut down "at any 10:00 AM ET" check in 2024.
- **Polymarket** resolves YES if the President "fails to sign the relevant bill(s) extending government funding by the applicable deadline(s), even if no government shutdown is explicitly announced." It also falls back on credible reporting.

**What happened.** Funding lapsed briefly overnight on Dec 20–21, 2024, before the stopgap was signed. Polymarket resolved YES and Kalshi resolved NO. The gap reached **98¢** on Dec 21. Over the 83 days the two contracts overlapped, 31% of minutes had an executable gap of at least 1¢. Polymarket was the cheaper side in 336 of the 495 episodes. That is odd, because Polymarket's contract was the broader one: it counted a lapse as well as a shutdown. The market only priced the rule difference in once the lapse happened.

**What the naive arb did.** The 336 entries that bought Polymarket YES and Kalshi NO collected on both legs. The 159 that went the other way lost on both.

**Rubric.** All four flags are set (W, S, T, O), for a score of 3.

## 3. "Shut down on Mar 23" vs. "shutdown/lapse on Mar 23" (2024)

![](figures/case_shutdown_2024_03_23.png)

**The two contracts:**
- **Kalshi** (`GOVSHUT-24MAR23`) required an OPM shutdown notice at the morning check on Mar 23, 2024.
- **Polymarket** ("US gov shutdown/lapse on Mar 23?") paid on a shutdown **or a funding lapse at any time** on Mar 23.

**What happened.** Funding lapsed for a few hours after midnight and was restored before the morning. Polymarket paid YES and Kalshi paid NO. The mean gap was **33¢** over the four overlapping days. The maximum was **95¢**, at 03:59 UTC on Mar 23, during the lapse. All 12 naive-arb entries lost.

The agent's dispute log records the matching "by Mar 23" market splitting the same way (`XV-2024-03-SHUTDOWN` in [`data/disputes.csv`](../data/disputes.csv)).

## 4. October 2025 CPI, which was never published

![](figures/case_cpi_2025_10.png)

**What happened.** The October 2025 government shutdown meant BLS never released an October CPI. The two venues' fallbacks then gave different answers:
- **Kalshi's contract terms** compute a value from the last available index. That gave 0.2% MoM, so `KXCPI-25OCT-T0.2` ("above 0.2%") paid **NO**.
- **Polymarket** used "the most recent previous month with available data", September's 0.3%, so "Will monthly inflation increase by 0.3% in October?" paid **YES**.

**Why this matters.** On paper, Polymarket's "exactly 0.3%" is a **subset** of Kalshi's "above 0.2%". It should never trade above it, and for most of the period it didn't. Once the non-publication scenario became likely, though, Polymarket traded above Kalshi by up to **59¢**. That breaks the subset bound in a way that was rational given the fallback clauses. The v0 backtest treats subset pairs as one-sided: it only enters when the subset trades above its superset. All 86 of those entries lost (−$84 in total), because the bound only holds if the venues resolve consistently.

**Rubric.** The flags are W=1 (non-release fallback) and T=1 (delay handling). These are the two clauses that set every CPI pair to a score of at least 1.

## 5. Polymarket's duplicate "Fed Decision in September?" event (2026)

![](figures/case_fomc_2026_09_duplicate.png)

**What happened.** Polymarket listed two events with identical titles and rules: event 481717 with $208M of volume, and event 432066 with $53k. The small one closed on **May 19, 2026**, four months before the meeting, and was resolved by a different resolver address to "no change" = YES. The FOMC actually hiked 25bp on Sept 16. Kalshi `KXFEDDECISION-26SEP-H0` ("Fed maintains rate") paid NO, as did the main Polymarket event.

During the three weeks the two overlapped, the duplicate traded within a few cents of Kalshi. The mean gap was **5.9¢** and the maximum **19¢**, with 72% of minutes showing an executable gap. 139 of 140 naive-arb entries lost.

**Rubric.** The rubric scores this pair 0, because the rule texts are identical. The risk here is operational, a venue resolving a market wrongly or early, and the four rule-based flags cannot see it. The production matcher (`kpgap.matching._best_pm`) avoids this trap by taking the highest-volume event and rejecting markets that closed more than 7 days before the Kalshi market.

## 6. 2024 presidential election: a persistent gap with no divergence

![](figures/case_pres_2024.png)

**The two contracts:**
- **Kalshi** (`PRES-2024-DJT`) pays if "Donald Trump **or another Republican** is inaugurated". It settled on **Jan 20, 2025**.
- **Polymarket** pays if Trump is called the winner by AP, Fox and NBC. It resolved on **Nov 6, 2024**.

**What happened.** Over the 32 days the two overlapped (Oct 4 to Nov 6, 2024), Kalshi's mid sat below Polymarket's in **99.4%** of minutes. The mean gap was **2.9¢** and the maximum 8¢. 76% of minutes had an executable gap of at least 1¢, even after paying Kalshi's 1¢ spread and an assumed 0.5¢ Polymarket half-spread.

**What the naive arb did.** All 186 entries went the same way: buy Kalshi YES, buy Polymarket NO. All of them paid out, for +$2.42 in total, or about 1.3¢ per entry before costs.

**Why the gap persisted.** Three things explain it. Kalshi's taker fee, `0.07·P(1−P)`, is about 1.7¢ per contract at P≈0.6. The Kalshi leg locks up capital for an extra 75 days. Kalshi also had a smaller and newer pool of traders. Together these roughly match the gap. This is the H1 pattern in its clearest form: a gap that never closed, and that is about the size of what it costs to capture.

**Rubric.** W, S and T are all set, for a score of 3. The two venues never diverged, but the T flag reflects a real cost: money tied up until January.

## Takeaways for the hypotheses

- **H2 (divergence risk).** The biggest gaps in the sample (59–98¢) are all on pairs where the rule texts give different answers in a plausible scenario. They are priced bets on how resolution will go. The score cannot be read off from the gap size, though. Case 5 scores 0, and case 6 scores 3 but never diverged. Mismatched pairs need to be reported separately from equivalent ones.
- **H1 (costs).** Case 6 shows how a persistent, low-risk gap can be roughly the size of fees plus carry. Testing this properly needs the cost model implemented (next milestone).
- **Data handling.** Mismatched pairs must never be pooled with equivalent ones when measuring gaps. The backtest reports by label and by rubric score for this reason.
