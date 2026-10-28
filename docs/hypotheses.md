# Hypotheses

**Research question:** do price gaps between matched Kalshi and Polymarket contracts represent real arbitrage, or payment for costs and risks a trader bears?

## Definitions used by all three tests

- **Pair.** A Kalshi market and a Polymarket market judged to pay off on the same event (see `data/pairs.csv`). Each pair has a label (equivalent / subset / mismatched) and a divergence-risk score R from 0 to 3, defined in [`resolution_rubric.md`](resolution_rubric.md).
- **Price grid.** One row per pair per minute, during minutes when both markets are open. Each venue's latest observation at or before the minute is carried forward, but for no more than 60 minutes. Minutes where either side is staler than that are dropped.
- **Quoted gap.** `g_mid = |mid_K − mid_P|`, in dollars per $1 contract. Kalshi's mid is the average of the 1-minute closing bid and ask. Polymarket's history only provides a midpoint.
- **Executable gap.** Buy YES on the cheap venue and sell YES (that is, buy NO) on the other. Before costs this earns `g_exec = max(bid_K − ask_P, bid_P − ask_K, 0)`.
  - Kalshi bid and ask come from the 1-minute candles.
  - Polymarket bid and ask are not in the history. Until the live order-book recorder provides spreads, approximate them as `mid_P ± s_P/2`, where `s_P` is the median spread the recorder observes for that pair's price bucket. Results that rely on this approximation are reported separately.
- **All-in cost.** `c` is the cost of one round trip held to resolution, from [`cost_model.md`](cost_model.md). It covers Kalshi taker fees, Polymarket fees for that period, gas, amortized on/off-ramp costs, and the cost of capital tied up until both legs pay out.
- **Episode.** A run of consecutive grid minutes with `g_exec ≥ 1¢`. An episode is **persistent** if it lasts at least 60 minutes.

## H1: Most gross gaps fall below all-in costs

**Claim.** Most of the time, the executable gap is no larger than what it costs to capture it, so the gap is not free money.

**Measure.** For each pair, compute the share of episode-minutes where `g_exec ≤ c`. Also compute the episode-level share, using each episode's median gap.

**Success criterion.** H1 is supported if the pooled share of episode-minutes with `g_exec ≤ c` is above 50%, and the lower bound of a 95% confidence interval also clears 50%. The interval comes from a bootstrap that resamples whole pairs, with 2,000 draws. H1 is rejected if the upper bound is below 50%. As a secondary check, the median of `g_exec / c` should be below 1.

**What would falsify it.** Most gap-minutes being profitable after costs, with the profit lasting long enough to trade on. We will report how much net profit survives at 1, 5 and 15 minutes of execution delay.

## H2: Persistent gaps are larger in pairs with resolution-divergence risk

**Claim.** Gaps that last are largely compensation for the chance that the two venues resolve differently, not mispricing. So they should scale with R.

**Measure.** Two regressions:
1. At the pair level, the time-weighted mean of `g_mid` across persistent episodes.
2. At the episode level, the median gap size regressed on R. Controls: log days to resolution, price level `P(1−P)` (fees are proportional to this), log volume on each venue, and category fixed effects. Standard errors are clustered by pair.

**Success criterion.** H2 is supported if both of the following hold:
1. The Spearman correlation between R and the pair-level persistent gap is positive, with a one-sided p below 0.05.
2. The coefficient on R in the episode regression is positive and significant at 5%.

The effect also has to be big enough to matter: pairs with R ≥ 2 should show a mean persistent gap at least 1.5 times that of R = 0 pairs. If only the correlation is significant, H2 counts as weakly supported.

**Threat.** R is assigned by hand. To guard against that, R is scored from contract text before any gap statistics are computed. The scores are frozen in `data/pairs.csv` together with the commit hash.

## H3: Gaps shrink over time and near resolution

**Claim.** Cross-venue pricing gets more efficient as the venues mature, and within each market as its resolution approaches.

**Measure.** Use a normalized gap, `g_mid / sqrt(P(1−P))`, where P is the average of the two mids. Near 0 or 1 every gap shrinks for purely mechanical reasons, and dividing by `sqrt(P(1−P))` removes that effect. Then fit:
1. **Calendar trend.** The pair-day mean of the normalized gap, regressed on calendar months since 2024-01. Controls are time-to-resolution bucket dummies and category (or family) dummies.
   - *Correction, 2026-10-28:* the first version of this spec used pair fixed effects. Within a pair, though, calendar time and time-to-resolution move together, so pair fixed effects would mix the two parts of H3. The trend is therefore identified across pairs.
2. **Time to resolution.** The same quantity, regressed on dummies for days-to-resolution buckets (>30, 7–30, 1–7, <1), with pair fixed effects.

**Success criterion.**
1. The calendar slope is negative, with p below 0.05 under pair-clustered standard errors.
2. Gaps get smaller as resolution approaches: the bucket coefficients fall from the >30-day bucket to the <1-day bucket. A one-sided test of `>30d` against `<1d` must reach p below 0.05.

H3 is supported if both hold, and partly supported if only one does.

**Threat.** The 2024 sample is dominated by election pairs, while 2026 is dominated by Fed and CPI pairs. The calendar trend is therefore also estimated within each category.

## Data limitations that affect all three

- **Polymarket bid/ask.** Polymarket history is a minute-sampled midpoint with no bid or ask and no depth. Executable gaps on that side are approximate until the order-book recorder has collected enough snapshots.
- **Stale Kalshi minutes.** Kalshi omits candles for minutes with no activity. The 60-minute staleness cap limits how stale a carried-forward price can get, and illiquid minutes get flagged.
- **Pair coverage.** The pairs are those we could match; see [`data_sources.md`](data_sources.md) for coverage. Results apply to these categories (Fed, elections, shutdowns, CPI) and may not carry over to others.
