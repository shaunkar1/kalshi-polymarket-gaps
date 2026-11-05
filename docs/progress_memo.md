# Progress memo: Milestone 1

**Question.** Are the price gaps between matched Kalshi and Polymarket contracts real arbitrage, or payment for costs and risks a trader bears?
**Status as of 2026-11-05.** Data through settlement, pairing, specs and the v0 backtest are complete. All results below are **pre-cost**.

## 1. What we did

- **Source audit** ([data_sources.md](data_sources.md)). Every endpoint was tested on three known pairs. Polymarket has no historical order books, and `/prices-history` returns nothing below 12h resolution with `interval=max`. However, windows of 15 days or less still return **1-minute midpoints back to 2024**.
- **Hypotheses and schema** ([hypotheses.md](hypotheses.md), [schema.md](schema.md)). H1–H3 each have a pre-registered success criterion.
- **Full pulls.** The catalog holds 14,007 markets across the Fed, CPI, shutdown and US election (2024 and 2026) categories.
  - 1-minute prices: all 3,524 traded Polymarket markets and 5,865 of 5,879 traded Kalshi markets. The other 14 hit rate limits; none is in a pair. Every closed pair now has both outcomes and a settlement time.
  - Trades: all 598 paired Kalshi markets and 625 of 628 paired Polymarket markets.
  - A **live order-book recorder** runs 24/7 on an Oracle Cloud VM. It snapshots the top 10 levels of every open matched pair on both venues every ~45 s: 15,366 rounds (70.9M rows) so far, covering the Nov 3 midterms.
- **Cost spec** ([cost_model.md](cost_model.md)).
  - Kalshi's taker fee is `0.07·C·P(1−P)`, rounded up to the cent.
  - Polymarket was fee-free until 2026-01-05. From 2026-03-30 it charges `C·rate·P(1−P)`.
  - The spec also covers gas, on/off-ramps and cost of capital. Break-even in the worked example is about a 3¢ gap.
- **Resolution rubric** ([resolution_rubric.md](resolution_rubric.md)). The 0–3 risk score is built from wording, source, timing and oracle flags. There are 15 dispute cases, including the required UMA cases; 8 are cross-venue divergences.
- **Matching** ([`data/pairs.csv`](../data/pairs.csv)). There are 636 pairs: 456 equivalent, 176 subset and 4 mismatched. Each has a rationale and rubric flags committed *before* any gap statistics; three added on Nov 5 use the same rules. A Nov 5 audit found one race matched Kentucky on Kalshi to Louisiana on Polymarket; it's fixed and outside the liquid sample, so the headline numbers hold.
- **v0 backtester.** Both venues are aligned on a 1-minute grid. The executable gap uses Kalshi's bid/ask and the Polymarket mid ±0.5¢ (the median of 845k live book snapshots). Gross P&L is buy-low/sell-high held to resolution. 613 pairs have overlapping data.
- **Outputs.** [Tables](results/baseline_tables.md), [figures](figures/), [hypothesis previews](results/hypothesis_preview.md), [six case studies](case_studies.md) and an [election-night write-up](results/election_night.md).

## 2. Early results

The main sample is liquid pairs: at least 25k Kalshi contracts and $100k of Polymarket volume. That's 305 pairs, of which 257 are equivalent and cover 24,230 pair-days.

1. **Gaps are frequent but small.** On equivalent pairs, the mean mid-to-mid gap is **2.4¢**.
   - An executable gap of at least 1¢ appears in 39% of minutes, at least 3¢ in 15%, and at least 5¢ in 5.1%.
   - Episodes last a median 35 minutes at a 1.5¢ median gap.
   - Fed and CPI pairs are tightest, with a ≥1¢ gap in 21% and 18% of minutes. Elections reach 43% and shutdowns 52% ([Fig. 1](figures/fig1_gap_exceedance.png)).
2. **H1 (gaps fall below costs): supported in the preview.**
   - **62%** of gap-minutes sit below a 3¢ cost benchmark (95% pair-bootstrap CI 58–66%).
   - Equivalent pairs earn **2.0¢ per episode** before costs, with no losing episodes. That's below the ~3¢ round-trip cost.
   - The clearest example is the 2024 presidential pair ([case 6](case_studies.md)). Kalshi sat **2.9¢** below Polymarket for a month. That's roughly its fee (~1.7¢) plus 75 extra days of capital locked until inauguration.
3. **H2 (persistent gaps reflect divergence risk): mixed.**
   - Pooled, Spearman ρ = 0.11 (CI −0.01 to 0.22). Within categories it's positive: elections 0.52, CPI 0.29, shutdowns 0.26, Fed 0.11. The rubric score tracks category closely (Fed 0–1, CPI 1–2, elections 2–3), so the formal test must compare pairs *within* each category.
   - The largest gaps are resolution risk. **Seven pairs resolved inconsistently** across venues: 4 shutdown pairs ("on" vs. "by", lapse vs. shutdown, new vs. continuing) and 3 CPI pairs from the unpublished Oct 2025 print. Their gaps reached 59–98¢, and a naive "arb" won or lost about $1 per unit depending on which side it entered ([cases 1–4](case_studies.md)). The 124 outcomes added since Oct 29 were all consistent.
4. **H3 (gaps shrink over time and near resolution): partly supported.**
   - Controlling for time to resolution and category, the normalized gap falls 0.18 per month (×100; CI −0.23 to −0.13), driven by elections and the Fed.
   - Gaps narrow toward scheduled releases (Fed 6.6→2.8, CPI 7.9→2.4). The final-day election widening reported earlier (6.6→15.8) **comes only from 2024**. By cycle, gaps widened in 2024 (4.0→15.8) and narrowed in 2026 (6.8→3.5), and the recorded 2026 books agree (3.2 in the last day). Shutdowns still widen (6.7→7.9), on 9 pairs ([Fig. 2](figures/fig2_gap_vs_time_to_resolution.png)).
5. **Operational risk sits outside the rubric.** A duplicate Polymarket FOMC event resolved "no change" four months early, while Kalshi paid "hike 25bp" ([case 5](case_studies.md)). Rule-based flags score that pair 0.

## 3. Data limitations

- **No historical Polymarket bid/ask or depth.** The flat 0.5¢ half-spread understates costs in thin markets. Empty books also produce phantom ~0.50 midpoints. These are filtered and the liquidity screen applied, but some may remain.
- **Kalshi omits inactive minutes.** The 60-minute staleness cap may drop quiet but valid quotes.
- **Matching is rule-based.** Validation removed 11 bad pairs (UK CPI, deflation brackets), and more errors may remain. 23 pairs never traded at the same time on both venues.
- **Thin recorder history.** Book data starts on 2026-10-28, so historical executable costs still rest on the spread assumption. Only 32 pairs are still open to record (20 Fed, 9 CPI, 3 others).
- **Incomplete trades for the largest markets.** Polymarket trades stop at 300k fills for the 3 largest markets; CryptoHouse can backfill pre-2026 history.
- **Gross P&L ignores costs, depth and capacity.**

## 4. Next steps (Milestone 2)

1. **Implement the cost model per minute** (fees by venue and period, carry to actual settlement, Kalshi interest), then run the pre-registered H1 test on net gaps.
2. **Replace the flat spread with recorded spreads** by price bucket and category, and use trades to bound historical executable prices.
3. **Run the formal tests.** H2 as an episode-level regression with family fixed effects and pair-clustered standard errors. H3 split into scheduled vs. news-driven events.
4. **Hand-audit 10% of pairs**, and extend the subset and mismatched pairs (shutdown-length and CPI brackets).
