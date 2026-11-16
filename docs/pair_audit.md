# Pair audit

A stratified random sample of 64 of 636 matched pairs (10%, seed 473) was checked by reading both venues' rule texts. Each pair was checked for the same event and outcome, the YES mapping, and the equivalent/subset/mismatched label. The rubric flags and scores stay frozen and were not re-scored.

**Result: 64 of 64 pairs are matched correctly.** With no errors in 64, the one-sided 95% upper bound on the matching error rate is 4.6%.

One matching error was found earlier, outside this sample: Kalshi's SENATELA series is the Kentucky race, not Louisiana. Both pairs were removed on 2026-11-05 and are logged in `data/pair_exclusions.csv`.

| category | audited | correct |
|---|---|---|
| cpi | 23 | 23 |
| election | 29 | 29 |
| fed | 11 | 11 |
| shutdown | 1 | 1 |

## Correct pairs with notes

| pair | note |
|---|---|
| `KXCPI-26SEP-T0.0~0x5a5db758` | Settled Kalshi YES / Polymarket NO, consistent with Kalshi 'above 0.0%' (>=0.1) nesting Polymarket's exact 0.1% (print was >=0.2). |
| `KXCPIYOY-26MAR-T2.1~0x2091f233` | Settled Kalshi YES / Polymarket NO, consistent with Kalshi 'above 2.1%' (>=2.2) nesting Polymarket's exact 2.2% (print was >=2.3). |
| `KXSENATEOK-26-R~0xc1e1d5a2` | The match is right, but results conflict (Kalshi 0.0, Polymarket 1.0) because Kalshi settled this zero-volume duplicate listing No on 2025-12-22, before the election. That isn't possible under its 'sworn in ... term beginning in 2027' rule, so it reflects a retired listing, not a matching error or a real resolution divergence. |
| `FEDDECISION-24NOV-C25~0x3d315581` | Same Nov 2024 meeting and exact 25bp cut on both. The rationale's 'cancelled meeting = no change on both' is loose for this 2024 Kalshi series, which says all strikes resolve No, but the C25 strike is No either way. |
| `FEDDECISION-24NOV-H0~0x2a3a29b5` | Event and mapping match, but the rationale's claim that a cancelled meeting resolves to no change on both is wrong here: Kalshi's 8/5/24 clarification says a cancelled meeting resolves all strikes No, while Polymarket resolves to the No-change bracket if no statement by Dec 18, 2024 (edge-case divergence only). |
| `KXFEDDECISION-26JUL-C26~0x3d675f1c` | Kalshi rules text reads 'Cut of   25bps' with the '>' dropped, but the title, outcome ('Cut >25bps') and C26 ticker confirm it matches Polymarket's rounded-up '50+ bps decrease'. |
| `SHUTDOWNBY-24~0x87d67272` | Opposite settlements (Kalshi NO, Polymarket YES) are a genuine wording divergence, not a match error: Kalshi requires a shutdown 'at any 10:00 AM ET' while Polymarket counts an unsigned funding bill 'even if no government shutdown is explicitly announced' (Aug 30-Dec 31 window), so neither nests and 'mismatched' is right. |

Per-pair verdicts: [`data/pair_audit.csv`](../data/pair_audit.csv). Sampling and report: `scripts/pair_audit.py`.
