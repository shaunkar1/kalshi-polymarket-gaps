# Data appendix

Everything here is rebuilt by [`scripts/run_pipeline.sh`](../scripts/run_pipeline.sh) from public APIs. Counts are as of 2026-11-12. The raw tables live under `data/lake/` and `data/orderbooks/` and are not committed, because of their size. A snapshot of them, with order books up to 2026-11-16, is attached to this repository's GitHub release `data-2026-11-16`, and `scripts/restore_data.sh` unpacks it. Hand-reviewed inputs (`data/pairs.csv`, `data/disputes.csv`, `data/pair_exclusions.csv`) and small result files are committed. Column definitions are in [schema.md](schema.md), and endpoint behavior is in [data_sources.md](data_sources.md).

## Datasets

| dataset | source | coverage | size | used for |
|---|---|---|---|---|
| Market catalog (`markets.parquet`) | Kalshi Trade API v2 (live and `/historical/` tiers); Polymarket Gamma; `/v2/resolutions` for Polymarket settlement times | Fed, CPI, shutdown and US election markets (2024 and 2026 cycles) | 14,007 markets: 6,519 Kalshi, 7,488 Polymarket | pairing, outcomes, settlement times |
| Matched pairs (`data/pairs.csv`) | `scripts/match.py` plus hand review; rubric in [resolution_rubric.md](resolution_rubric.md); 10% audit in [pair_audit.md](pair_audit.md) | 636 pairs: 456 equivalent, 176 subset, 4 mismatched | 636 rows | everything |
| 1-minute prices (`prices_1m`) | Kalshi 1-minute candlesticks (bid/ask/last); Polymarket CLOB `/prices-history` 1-minute midpoints in windows of 15 days or less | 2024-01 to 2026-11 | Kalshi 5,865 markets, 57.1M rows; Polymarket 3,524 markets, 727.9M rows | gaps, episodes |
| Aligned pair grid (`aligned/`) | `kpgap.align`: as-of merge onto a 1-minute grid, 60-minute staleness cap, placeholder Polymarket mids removed | 613 pairs with prices on both venues | 55.7M pair-minutes (38,706 pair-days) | all gap statistics |
| Trades (`trades`) | Kalshi `/markets/trades` (live and historical); Polymarket Data API v2 trades, plus CryptoHouse on-chain fills before 2026-01-05 | 586 Kalshi and 639 Polymarket markets (all paired markets except 3 Polymarket markets truncated at 300k fills) | Kalshi 4.76M fills; Polymarket 5.18M fills | spreads, latency scaling, depth proxy |
| Recorded order books (`data/orderbooks`) | `kpgap-recorder.service`: top 10 levels on both venues about every 45 s | 2026-10-28 onward (local copy through 2026-11-05); about 31 Kalshi and 32 Polymarket targets at a time | 35.2M Kalshi and 35.7M Polymarket level rows | spread check, election night |
| Polymarket fee settings (`data/pm_fee_config.csv`) | Gamma `feesEnabled`, `feeType`, `feeSchedule`, `holdingRewardsEnabled`, `createdAt` (`scripts/fetch_cost_inputs.py`) | all 628 paired Polymarket markets; current settings only | 628 rows | Polymarket fees, holding rewards |
| Risk-free rate (`data/dtb3.csv`) | FRED DTB3 (3-month T-bill) | 2023-12-01 to 2026-11-09 | daily | lock-up cost |
| Resolution disputes (`data/disputes.csv`) | venue rules, UMA and Gamma records, news (see the file's `sources` column) | 15 hand-collected cases, 2024–2026 | 15 rows | case studies, rubric |

## Samples and filters

- **Main (liquid) sample.** At least 25,000 Kalshi contracts and $100,000 of Polymarket volume over the market's life. This was fixed before any gap statistics were computed. It gives 305 pairs (257 equivalent): 157 election, 82 Fed, 57 CPI, 9 shutdown. Together they cover 25,207 pair-days.
- **Placeholder midpoints.** Polymarket reports exactly 0.50 before anyone quotes, and snaps to about 0.50 when a book empties. Both are dropped (`kpgap.align.drop_placeholder_mids`).
- **Staleness.** A venue's last observation is carried forward for at most 60 minutes. Minutes where either side is staler are dropped.
- **Exclusions.** `data/pair_exclusions.csv` lists pairs removed after matching, each with a date and reason. One example is a Kentucky Kalshi race matched to a Louisiana Polymarket race.
- **Rubric scores.** Scores were frozen in `data/pairs.csv` before any gap was computed, and were not changed afterwards.

## Derived inputs to the cost model

| input | how it is measured | value |
|---|---|---|
| Polymarket half-spread | Median of \|fill price − 1-minute midpoint\| per pair and month, using 3.17M Polymarket fills (`data/results/pm_spreads.csv`). Pair-months with fewer than 20 fills use the pair's median. | Median 0.5¢ (CPI 1.0¢). On 648 market-days covered by the recorder, the recorded quoted half-spread has the same median, 0.5¢, and a Spearman correlation of 0.70 with the fill-based estimate (`spread_validation.csv`). |
| Kalshi half-spread | 1-minute candle ask − bid, halved | per minute |
| Latency scaling | Mean absolute change in same-side trade prices over 2 s to 15 min, relative to 60 s, on liquid pairs (`latency_scaling.csv`) | 2 s: 0.22, 5 s: 0.30, 10 s: 0.41 (average of the two venues) |
| One-minute gap closure | Mean fall in the executable gap over the minute after an episode starts, liquid pairs, per category | 0.20–0.27¢ |
| Depth proxy | Contracts traded on each venue during the episode; capacity is 10% of the smaller venue | per episode |
| P(inconsistent resolution \| R) | Closed pairs: Jeffreys posterior mean per rubric score, pooled to be non-decreasing in R | R=0: 0.71%; R≥1: 1.46% (7 inconsistent outcomes in 581 closed pairs) |
| Settlement times | Kalshi `settlement_ts`; Polymarket `/v2/resolutions` resolution time plus 1 h to redeem. If missing: close + 1 h (Kalshi) or close + 4 h (Polymarket). | per market |

## Known gaps

- **Polymarket bid/ask before 2026-10-28.** It is inferred from fills, not observed. The recorder check covers only the last two weeks.
- **Fee start dates for older Polymarket markets.** Gamma shows today's settings only. The base case charges them from 2026-03-30, and a sensitivity case never charges them.
- **Sub-minute prices.** These are not in the 1-minute history. Latency costs scale the observed one-minute closure by trade-based move ratios, and trades are sparse in thin markets, which biases short-lag moves down.
- **Truncated trades.** The 3 largest Polymarket markets stop at 300k fills each, which affects the depth proxy only.
- **Rate-limited Kalshi markets.** 14 unpaired Kalshi markets have no price history (rate limits). None is in a pair.
- **Recorder coverage after the election.** It falls to 31–32 open pairs (Fed, CPI, one shutdown, two Mississippi races) and needs a refresh after each CPI release.
