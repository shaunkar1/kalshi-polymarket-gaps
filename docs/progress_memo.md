# Progress memo: Milestone 1

**Question.** Are the price gaps between matched Kalshi and Polymarket contracts real arbitrage, or payment for costs and risks a trader bears?
**Status as of 2026-10-28.** The data pipeline, pairing, cost and rubric specs, and v0 backtest are done. Full pulls are still running in the background. All numbers below are **pre-cost**.

## 1. What we did

- **Source audit** ([data_sources.md](data_sources.md)). Every endpoint was tested on three known pairs.
  - Kalshi splits settled data into a live tier and an archived (`/historical/`) tier, and the cutoff moves forward over time. Combining them needs de-duplication on `trade_id`.
  - Polymarket has no historical order books.
  - Polymarket's `/prices-history` returns nothing below 12h resolution when `interval=max`, but explicit windows of 15 days or less still return **1-minute midpoints back to January 2024**.
- **Hypotheses and schema** ([hypotheses.md](hypotheses.md), [schema.md](schema.md)). H1–H3 each have a measurable success criterion. The data tables are `markets`, `prices_1m`, `trades`, `pairs` and `orderbooks`, stored as parquet.
- **Full pulls** (`scripts/build_catalog.py`, `scripts/pull.py`).
  - The catalog holds 13,276 markets (6,512 Kalshi, 6,764 Polymarket) across the Fed, CPI, government-shutdown and US election (2024 and 2026 midterms) categories.
  - Pulls are rate-limited, checkpointed and parallel, and run paired markets first.
  - So far: 1-minute prices for all 3,523 traded Polymarket markets and 471 Kalshi markets (Kalshi is the slower API), and trades for 633 paired Polymarket and 61 Kalshi markets.
- **Live order-book recorder** (`scripts/record_books.py`). It snapshots the top 10 levels of every open matched market on both venues (154 Kalshi, 155 Polymarket) every ~45 s. It now runs as a systemd service on an always-on Oracle Cloud VM, next to the existing paper-trading bot. The laptop run beforehand stored 108 snapshot rounds (609k rows).
- **Cost spec** ([cost_model.md](cost_model.md)). It sets out fees by period for each venue, gas, on/off-ramp costs and the cost of capital, with a parameter table and a worked example. Not implemented yet, as the brief specifies.
  - **Kalshi:** the taker fee is `0.07·C·P(1−P)`, rounded up to the cent.
  - **Polymarket:** fee-free until 2026-01-05. From 2026-03-30 the fee is `C·rate·P(1−P)` (rate 0.04 for politics, 0.05 for economics).
  - Break-even for the worked example is about a 3.15¢ gap.
- **Resolution rubric** ([resolution_rubric.md](resolution_rubric.md)). The 0–3 divergence-risk score is the capped sum of four flags: wording, source, timing and oracle/judgment. 15 dispute cases are collected in [`data/disputes.csv`](../data/disputes.csv), including the required UMA cases (Ukraine minerals deal, Zelenskyy suit). Eight of them are cross-venue divergences.
- **Matching** (`kpgap.matching` → [`data/pairs.csv`](../data/pairs.csv)). There are 635 pairs: 456 equivalent, 175 subset and 4 mismatched, with 155 still open. By category: 289 election, 223 CPI, 112 Fed and 11 shutdown. Every pair has a rationale, and the rubric flags were committed *before* any gap statistics were computed. Validation turned up 11 bad pairs (UK CPI, deflation brackets), which were removed; no remaining score changed.
- **v0 backtester** (`kpgap.align`, `kpgap.backtest`). Both venues are aligned on a 1-minute grid with a 60-minute staleness cap. The backtester measures mid gaps and executable gaps (Kalshi bid/ask against the Polymarket mid ±0.5¢), defines episodes, and computes gross hold-to-resolution P&L using each venue's actual result. 480 pairs have overlapping data so far.
- **Results so far.** [Baseline tables](results/baseline_tables.md), [figures](figures/), [hypothesis previews](results/hypothesis_preview.md) and [six case studies](case_studies.md).

## 2. Early results

The main sample is *liquid* pairs: Kalshi volume of at least 25k contracts and Polymarket volume of at least $100k, 257 pairs in all. Of these, 209 are equivalent and cover 13,432 overlapping days.

1. **Gaps are frequent but small.** For liquid equivalent pairs:
   - The mean mid-to-mid gap is **2.2¢**.
   - An executable gap of at least 1¢ exists in **37%** of minutes. At least 3¢ exists in only **12.8%**, and at least 5¢ in **3.7%**.
   - The median episode lasts 24 minutes with a median gap of 1.5¢. 42% of episodes last 60 minutes or more.
   - By category, Fed and CPI pairs are tightest (≥1¢ in 20% and 18% of minutes). Elections (43%) and shutdowns (52%) are looser ([Fig. 1](figures/fig1_gap_exceedance.png)).
2. **H1 (most gaps fall below costs): supported in the preview.** 65% of gap-minutes sit below a flat 3¢ cost benchmark, with a 95% pair-bootstrap CI of 60–70%. Pre-cost, equivalent pairs earned about 1.8¢ per episode with no losing episodes. That is below the ~3¢ round-trip cost in the cost model's example. The 2024 presidential pair is the clearest example ([case 6](case_studies.md)): Kalshi sat **2.9¢** below Polymarket for a month. That is roughly Kalshi's fee (~1.7¢ at P≈0.6) plus 75 extra days of locked-up capital.
3. **H2 (persistent gaps scale with divergence risk): not supported pooled, supported within categories.**
   - The pooled Spearman ρ is ≈0 (CI −0.14 to 0.13), but it is positive within elections (0.46) and CPI (0.29).
   - The rubric score tracks category closely: Fed 0–1, CPI 1–2, elections 2–3. Gaps differ across categories for other reasons too, so the formal test has to use within-category contrasts.
   - The tail of the gap distribution is resolution risk. **Seven pairs resolved inconsistently**, and they carry the biggest gaps in the sample (59–98¢):
     - 4 shutdown pairs ("on" vs. "by", lapse vs. shutdown, new vs. continuing shutdown).
     - 3 CPI pairs from the unpublished October 2025 and disrupted November 2025 prints.
   - A naive cross-venue "arb" on these pairs won or lost about $1 per unit, depending on which side it happened to enter ([case studies 1–4](case_studies.md)).
4. **H3 (gaps shrink over time and toward resolution): partly supported.**
   - The price-normalized gap falls about 0.11 per month (×100) once time to resolution and category are controlled for (CI −0.16 to −0.06), driven by Fed and election pairs.
   - Gaps shrink approaching resolution for scheduled releases (Fed 6.7→2.8, CPI 7.9→2.4) but **widen** in the final day for elections and shutdowns, where news arrives fast ([Fig. 2](figures/fig2_gap_vs_time_to_resolution.png)).
5. **Operational risk is outside the rubric.** A duplicate Polymarket FOMC event resolved "no change" four months early, while Kalshi paid "hike 25bp" ([case 5](case_studies.md)). Rule-based flags score this pair 0.

## 3. Data limitations

- **No historical Polymarket bid/ask or depth.** Executable gaps assume a 0.5¢ half-spread, the median across 5,000+ live book snapshots. That understates spreads in thin or historical periods.
- **Phantom gaps from empty books.** When a book empties, Polymarket's midpoint snaps to about 0.50 (seen on FOMC days and election night). We filter these and use the liquidity screen, but some may remain.
- **Polymarket's 1-minute history uses a legacy route** that Polymarket says the newer Data API "replaces". It could be retired, which is why we pulled it now.
- **Kalshi omits inactive minutes.** The 60-minute staleness cap may drop quiet but valid quotes.
- **Incomplete pulls.**
  - The remaining Kalshi markets are mostly long-lived open 2026 races, which need about 200 requests each. They are now pulling on the VM (`scripts/remote_pull.sh <host> status|fetch`).
  - Polymarket trade history for the three largest markets stopped at 300k fills. CryptoHouse can fill pre-2026 history (3.45M fills for Trump 2024) but isn't wired in yet.
  - **Order-book coverage started late.** The recorder first ran on a laptop that kept sleeping (lid closed), so only about 3 hours were captured. Since 2026-10-28 23:43 UTC it has run as a systemd service on an always-on Oracle Cloud VM (`scripts/deploy_recorder.sh`, `scripts/sync_orderbooks.sh`). Coverage is continuous from then, including the Nov 3 midterms.
- **Matching is rule-based.** Validation found and fixed two classes of error, and more may remain. The 4 mismatched and 175 subset pairs are kept separate from equivalent pairs in every statistic.
- **Gross P&L ignores costs, depth and capacity.** It assumes one contract per episode at the top of the book.

## 4. Next steps (Milestone 2)

1. **Implement the cost model per minute.** Fees by venue and period at the traded price, carry to actual settlement (Kalshi settled the 2024 election 75 days after Polymarket), Kalshi interest offsets, and amortized ramps. Then run the pre-registered H1 test on net gaps.
2. **Estimate Polymarket spreads.** Use the recorder's spreads by price bucket and category, and Polymarket trades (side and price), to bound executable prices historically, replacing the flat 0.5¢.
3. **Run the formal H2 and H3 tests.** H2 as an episode-level regression with family fixed effects and pair-clustered SEs. H3 split into scheduled vs. news-driven events, with the corrected calendar-trend specification.
4. **Keep the recorder's targets current.** After each `scripts/match.py`, push new open pairs with `scripts/deploy_recorder.sh <host> --targets`. Also backfill Kalshi's long-lived markets and the CryptoHouse trades.
5. **Hand-audit a random 10% of pairs** (stratified by family) and extend the subset/mismatched pairs, especially shutdown-length and CPI brackets.
