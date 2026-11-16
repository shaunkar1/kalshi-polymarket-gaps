# Cost model: all-in cost of a Kalshi / Polymarket cross-venue trade

Specification only; nothing here is implemented yet. Research date and access date for every source: **2026-10-28** (UTC).
Scope: Kalshi (CFTC DCM, USD) vs the **international** Polymarket venue (polymarket.com: CLOB, Gamma, Data API, Polygon).
Polymarket US (QCX LLC) has a separate fee schedule; see the note at the end of §2. Don't mix the two.

**The trade.** Buy YES on the venue where YES is cheaper and buy NO (equivalently, sell YES) on the other.
Each leg costs `C·price + fee` up front and is fully collateralized. Neither venue nets against the other.
Exactly one leg pays $1 per contract at resolution, so the gross edge is `C·(1 − p_yes − p_no)`.

**Confidence tags.** `VERIFIED-primary` means read on the venue's own docs or API, or measured from venue data.
`secondary` means a third-party write-up or search summary. `UNVERIFIED` means a best estimate, labelled as one.

---

## 1. Kalshi trading fees

| item | specification | confidence |
|---|---|---|
| Taker formula | `fee = ceil_to_cent(θ_T · C · P · (1−P))`, with `θ_T = 0.07 · m`. `C` is contracts (may be fractional, e.g. `count_fp "450.75"`). `P` is the price in $ of the side you trade: the YES price for YES, the NO price for NO. The formula is symmetric in P. | VERIFIED-primary [K-PDF] |
| Series multiplier `m` | `GET /series/{ticker}` → `fee_type` ∈ {`quadratic`, `quadratic_with_maker_fees`, `quadratic_with_combo_maker_fees`, `flat`} and `fee_multiplier` (default 1). Per-event overrides come from `GET /events/fee_changes`, and dated history from `GET /series/fee_changes?show_historical=true`. That history reaches back only to 2025-10-04 (107 rows). Examples: `KXFEDDECISION`, `KXFED` and `KXCPI` are `quadratic_with_maker_fees`, m=1. `PRES` and `KXGOVSHUT` are `quadratic`, m=1. Some series are fee-free (m=0): `KXTRUMPOUT` and `KXGREENLAND` from 2025-10-21, `KXBTCY` from 2026-02-26, `KXGDPYEAR` from 2026-07-28. MLB props are m=0.5 from 2026-08-07. | VERIFIED-primary [K-SERIES][K-FEECHG] |
| S&P / Nasdaq-100 | `θ_T = 0.035` for every `INX*` and `NASDAQ100*` market from at least 2023-03-17 [K-PDF 2023 → Feb-2026]. The fee-change API sets `KXINX`, `KXINXY`, `KXNASDAQ100` and related series to m=1 (θ=0.07) from **2026-07-03 17:00Z**. | VERIFIED-primary |
| Maker fee | Charged only on series with `fee_type=quadratic_with_maker_fees`, and only when a resting order fills. 2025-07-08 onward: `ceil_to_cent(0.0175 · C · P · (1−P))`, which is 0.25 × the taker coefficient. Earlier, from ≤2025-05-13 to 2025-07-07: a flat `ceil_to_cent(0.0025 · C)`. Maker fees are absent from the 2025-01-23 schedule, so they started between 2025-01-23 and 2025-05-13. The first maker-fee list already included `KXFEDDECISION`, `KXFED`, `KXCPI`, `KXGDP`, `KXPAYROLLS` and `KXU3`. Combos (`quadratic_with_combo_maker_fees`) use a 0.5 maker multiplier and only matter for combo markets. | VERIFIED-primary [K-PDF][K-SERIES]. That m scales the maker fee is UNVERIFIED (inferred). |
| Rounding, pre-2026 | "round up = rounds to the next cent", on each trade. Rounding overpayment on maker fees above $10 a month was reimbursed the following month. Whether rounding was per fill or per order is not stated: **UNVERIFIED**. Model it per order. | VERIFIED-primary (text) |
| Rounding, 2026 onward | Each fill: `trade_fee = ceil(model_fee, $0.000001)`. Then a "rounding fee" re-aligns the balance to $0.01 for non-direct members or $0.0001 for direct members; direct members since 2026-05-28. A **per-order accumulator** rebates overpayment, so an order's total converges to a single-fill fee. Net fee is never below 0. Rolled out with fractional contracts and sub-penny prices from the week of 2026-03-09 (exact cut date UNVERIFIED). **Backtest rule:** use `ceil_to_cent(θ·ΣC·P(1−P))` per order. The error is under 1¢ per order. | VERIFIED-primary [K-ROUND][K-CHANGELOG] |
| Settlement fee | $0 for yes/no markets. A sub-cent rounding fee applies only to scalar settlements. | VERIFIED-primary [K-PDF][K-SETTLE] |
| Who pays | Takers pay; makers pay only on maker-fee series. Fees are charged on both buys and sells (early unwinds), not on settlement. | VERIFIED-primary |

The brief's formula (`0.07·C·P·(1−P)`, rounded up to the cent) holds for every Kalshi schedule from 2023-03-17 to today, for default series. The exceptions are series-level multipliers and the 2026 sub-cent rounding mechanics.

## 2. Polymarket (polymarket.com) trading fees by period

**Formulas.** C = shares, p = price of the token traded (symmetric in p), and fees are rounded to 5 dp (minimum 0.00001).
* `F_PM1` (legacy, 2026-01-05 → 2026-03-29): `fee = C · p · rate · (p·(1−p))^exponent`. Collected **in shares on buys**: the buyer receives about `C − fee/p` shares. Collected in USDC on sells. [PM-FEES-WB-0310]
* `F_PM2` ("Fee Structure V2", markets deployed on or after 2026-03-30): `fee = C · rate · p · (1−p)`, exponent 1. This is the same shape as Kalshi's formula. [PM-FEES][PM-FEES-WB-0401]
  * From the V2 exchange cutover (2026-04-28) the fee is set at match time and charged in pUSD on top. A Data API holder row on the FOMC market shows 1,136.3636 shares bought for $1,000 at 0.88 with `realized_pnl = −6.00`, and 1136.36·0.05·0.88·0.12 = 6.000. That matches F_PM2 and rules out F_PM1, which would give 5.28. VERIFIED-primary [PM-HOLDERS]
  * A draft dated the morning of 2026-03-30 showed `C·p·rate·(p(1−p))^e` with other rates. It was superseded by 2026-04-01; ignore it.
* Takers only. "Makers are never charged fees." VERIFIED-primary [PM-FEES]

**Per-market configuration is authoritative**, because the category tables are only defaults. Read Gamma `feesEnabled`, `feeType` and `feeSchedule{rate, exponent, takerOnly, rebateRate}`, or CLOB `GET /clob-markets/{condition_id}` → `fd{r,e,to}`.
* `GET /fee-rate?token_id=` and `/fee-rate/{token_id}` return only a legacy `base_fee` in bps. It was 1000 on the fee-enabled FOMC token and 0 on the 2024 election and 2025 shutdown tokens. **Do not use it as a rate.**
* Ignore Gamma's `fee` field on old markets (e.g. `"20000000000000000"` = 2% on the 2024 election market). It belongs to the retired AMM, not the CLOB.
* Measured on 2026-10-28:
  * FOMC Sept-2026 market (created 2026-05-13): `economics_fees`, rate 0.05, e=1. VERIFIED-primary [PM-GAMMA][PM-CLOB]
  * 2024 election and 2025 shutdown markets: `feesEnabled=false`.
  * 2028 presidential markets (created 2025-07): `zero_fees`, rate 0. One sibling market created the same day shows `politics_fees` 0.04, so check per market.
  * Among the newest open markets, many in fee categories are `zero_fees` (all 1,112 weather markets sampled, about 500 of 700 economy-tag markets). This matches the docs' "fee holiday" language.
  * About 550 of 2,000 sampled pre-2026-03-30 markets now carry non-zero schedules: `crypto_fees_v2` 0.07, `sports_fees_v2` 0.03, `general_fees` 0.05 and `politics_fees` 0.04. That contradicts the March–April docs line "pre-existing markets are unaffected". **Dated on 2026-11-16 from on-chain fills** (`scripts/fee_dates.py`, `data/pm_fee_dates.csv`):
    * All 142 older politics and economics markets in our pairs that could be bracketed started paying fees at the CLOB V2 cutover on 2026-04-28 (about 11:00Z). The method reads the fee field of the exchange's `OrderFilled` event on representative fills and binary-searches.
    * 15 `sports_fees_v2` markets created on 2026-03-11 paid fees from their first fill.
    * VERIFIED-primary (Polygon receipts).

**Period table**

| start (UTC) | end | market scope | formula | taker rate (exponent) | maker rebate (share of taker fees) | source / confidence |
|---|---|---|---|---|---|---|
| CLOB inception | 2026-01-04 | all CLOB markets | — | 0 | — | [PM-CHANGELOG] (first fee entry is 2026-01-05) and `takerBaseFee=0` on 2024/2025 markets. VERIFIED-primary |
| 2026-01-05 | 2026-03-29 | 15-min crypto up/down | F_PM1 | 0.25 (e=2); peak 1.56% of notional | 20% | [PM-CHANGELOG][PM-FEES-WB-0310] VERIFIED-primary |
| 2026-02-12 | 2026-03-29 | 5-min crypto (fees from launch) | F_PM1 | 0.25 (e=2) | 20% | same |
| 2026-02-18 | 2026-03-29 | NCAAB and Serie A markets created on/after that date | F_PM1 | 0.0175 (e=1); peak 0.44% | 25% | same |
| 2026-03-06 | 2026-03-29 | all crypto (1H/4H/daily/weekly), new markets only | F_PM1 | 0.25 (e=2) | 20% | same |
| 2026-03-30 | open | fee-enabled markets deployed ≥ 2026-03-30 | F_PM2 | Crypto 0.072 → **0.07** (switch between 2026-04-14 and 2026-05-15 snapshots; exact date UNVERIFIED). Sports 0.03 → **0.05** for new sports markets from 2026-07-10 (older ones still show 0.03). Finance 0.04, Politics 0.04, Mentions 0.04, Tech 0.04, Economics 0.05, Culture 0.05, Weather 0.05, Other 0.05, **Geopolitics 0**. Combos 0.05 (start UNVERIFIED). | 25%. Crypto 20%. Sports 15% from 2026-07-10. | [PM-FEES][PM-MAKER][PM-CHANGELOG] and snapshots. VERIFIED-primary |
| 2026-05-28 | open | taker trades on fee-paying markets | rebate | Tier by 30-day weighted volume: 0 / 3 / 8 / 18 / 32 / 44 / 50% of taker fees. Paid daily in pUSD, minimum $1. | — | [PM-TAKER] VERIFIED-primary |

* **Protocol V2 / pUSD (cutover 2026-04-28, about 11:00Z):** no new fee formula. Fees moved from the signed order (`feeRateBps`) to match time, open orders were wiped, and pUSD replaced USDC.e as collateral. The crypto rate change (0.072 → 0.07) falls in the same window. VERIFIED-primary [PM-CHANGELOG][PM-PUSD]
* **Polymarket US differs:** CFTC rule filings for QCX LLC d/b/a Polymarket US, September–October 2026, reportedly give a taker fee of `0.0695·C·p(1−p)`, a maker *rebate* of `−0.0125`, and 0.10 for table tennis. This is secondary: a search summary of cftc.gov filings that were not opened. Out of scope.

## 3. Polygon gas

| action | who pays (Deposit / Safe / Proxy wallet via relayer) | who pays (EOA) | typical cost |
|---|---|---|---|
| Order placement and cancellation | nobody (off-chain signatures) | nobody | $0 |
| Trade settlement (`match`, mint/merge inside a match) | Polymarket operator submits the tx | operator | $0 to the trader |
| Approvals, split, merge, redeem, transfers | Polymarket relayer ("without paying gas") | the EOA, in POL | $0 vs **≈$0.001–$0.008 per tx** |

* The EOA cost range assumes 50k–300k gas. Polygon `eth_gasPrice` was 274 gwei on 2026-10-28 (base fee 240–264 gwei over the last 1,024 blocks), and CoinGecko priced POL at $0.093. UNVERIFIED gas-per-call; estimate.
* **V2 changes:** since 2026-05-04 new accounts get a Deposit Wallet, which is still relayer-gasless. EOA trading now requires **allowlisting**. Neither changes who pays.
* **Model:** gas = $0 for relayer wallets. For EOAs, use $0.005 × (1 redeem, plus 1 approval amortized). Negligible either way.
* Sources: VERIFIED-primary [PM-WALLETS][PM-LIFECYCLE]. Cost: measured via [POLY-RPC].

## 4. On- and off-ramp costs

| venue | path | cost | one-time or per-trade | source / confidence |
|---|---|---|---|---|
| Kalshi | ACH deposit and withdrawal | $0. Deposits settle in ≤5 business days; part may be credited instantly. | per transfer | [K-HELP] [K-PDF] VERIFIED-primary |
| Kalshi | Wire deposit | $0 from Kalshi (bank fees vary); $1,000 minimum. Wire withdrawals only for ≥$500k. | per transfer | VERIFIED-primary |
| Kalshi | RTP deposit | $0 from Kalshi | per transfer | VERIFIED-primary |
| Kalshi | Debit card deposit | **up to 2%** | per transfer | VERIFIED-primary |
| Kalshi | Debit card withdrawal | $0 now. It was $2 per withdrawal in the 2025-01 to 2025-10 schedules. | per transfer | VERIFIED-primary |
| Kalshi | Crypto deposit (Zero Hash for US users) | "transfer provider fees and network gas"; amount not published | per transfer | UNVERIFIED (assume 0–10 bps plus gas) |
| Kalshi | Crypto withdrawal | $0. Requires a prior crypto deposit. | per transfer | VERIFIED-primary |
| Kalshi | Bank withdrawals, 2023 | $2 per withdrawal (2023-03 schedule); free by 2025-01 | historical | VERIFIED-primary |
| Polymarket | Polymarket's own deposit and withdrawal fee | $0 ("intermediaries like Coinbase or MoonPay may charge") | — | [PM-FEES] VERIFIED-primary |
| Polymarket | Bridge (Fun.xyz) deposit, USDC on Base/Ethereum/Polygon → pUSD | **≈2.5 bps** plus source-chain gas (Base $0.002, Ethereum about $0.15). Live `POST bridge.polymarket.com/quote` for $1k and $10k on 2026-10-28; about 27 s. | per transfer | VERIFIED-primary (live quote) |
| Polymarket | Bridge withdrawal, pUSD → USDC on Base/Ethereum | **≈2.0 bps**. pUSD → native USDC on Polygon ≈ 0 bps; the UI caps the Uniswap v3 leg at <10 bps. | per transfer | VERIFIED-primary |
| Polymarket | pUSD wrap/unwrap (CollateralOnramp/Offramp) | 1:1; no fee in the contract interface. Gas only (relayer or EOA). | per transfer | VERIFIED-primary [PM-PUSD] |
| Polymarket | Fiat → USDC | Coinbase USD→USDC ≈ 0% (UNVERIFIED). MoonPay card ≈ 3.99% (min about $3.99) and bank ≈ 1.99%. | per transfer | secondary [ONRAMP-2nd] |

**Amortization (proposal).**
* **Initial funding** of bankroll `B_v` on each venue is one-time. Allocate per trade as `cost_in(B_v)/N_trades`, where `N_trades` is the expected number of round trips over the bankroll's life. Include the eventual withdrawal cost the same way.
* **Rebalancing** is the recurring part. The $1 payout lands on whichever venue's leg wins, so after each round trip about half of `C·$1` must cross venues to restore balance. Charge `0.5·C·(bps_out + bps_in)/1e4` per round trip, plus carry during transit: `0.5·C·r·transit_days/365`.
  * Defaults, Polymarket→Kalshi (bridge out to USDC, then Kalshi crypto deposit): out 2 bps, in 0 bps (UNVERIFIED), transit about 0.05 days.
  * Defaults, Kalshi→Polymarket (Kalshi crypto withdrawal, then bridge in): 0 + 2.5 bps, transit about 0.05 days.
  * The ACH-plus-Coinbase route is about 0 bps but takes 1–5 business days of carry.

## 5. Cost of capital and offsets

**Carry cost per leg:** `CoC_leg = K_leg · r · (t_cash_leg − t_entry)/365` (days, ACT/365).
* `K_leg` is the cash outlay: `C·price + fee_leg`. Under F_PM1, the shares withheld on buys raise the outlay per final share to about `p·(1+fee_rate_eff)`.
* `r = FRED DTB3/100` (3-month T-bill, secondary market, discount basis, daily). Take the value on the entry date; [FRED] DTB3 was 4.05 on 2026-10-26. An optional refinement converts to bond-equivalent yield or uses DGS3MO.
* There is no cross-venue netting, so the two legs' K add.

**`t_cash`: when cash is usable again.** Take it from the data when available, otherwise use parameters.

| leg | from data | parameter fallback | confidence |
|---|---|---|---|
| Kalshi | `settlement_ts` (market endpoint, live or historical) | determination + `settlement_timer_seconds`. Observed 297 s (`KXFEDDECISION-26SEP-H25`: close 17:59Z → settled 18:08Z), 3,600 s (`KXGOVSHUT`, `PRES-2024-DJT`), and a median of 1.06 h close→settle across 29 `KXCPI` markets. A disputed market can be re-determined and the timer restarts. | VERIFIED-primary [K-SETTLE][K-API] |
| Polymarket | `/v2/resolutions` `last_update_timestamp` (or Gamma `umaEndDate` / `closedTime`), plus redemption (one relayer tx, minutes) | event time + proposer delay (UNVERIFIED; FOMC was 3.7 h from decision to resolution) + **2 h challenge period**. One dispute means a re-proposal; two disputes go to an UMA DVM vote, **4–6 days total**. `/v2/resolutions` also exposes `expected_settlement_time` for live proposals. Whether winnings auto-redeem is UNVERIFIED; assume the trader redeems within 1 h. | VERIFIED-primary [PM-RES][PM-CHANGELOG] |

* Settlement can diverge a lot between venues. `PRES-2024-DJT` settled on Kalshi on **2025-01-20** (inauguration), while Polymarket resolved on 2024-11-06. That is 75 extra days of carry on the Kalshi leg.
* Kalshi→bank withdrawal lag is excluded on purpose, because the bankroll is assumed to stay on-venue. It is charged only through rebalancing (§4).

**Offsets (subtract them).**

| offset | formula | parameters | confidence |
|---|---|---|---|
| Kalshi interest on cash **and positions** | `APY_K · V_K · days/365`. `V_K` is the end-of-day net portfolio value, positions marked at last trade; proxy with `K_leg`. | Accrues daily, paid monthly. Requires an average monthly balance ≥ $250 and US/territories residency (late-2025 text). Started **2024-10-10** at 4.05%. Later Wayback observations: 3.75% (2025-04-13), 4.00% (2025-08-16 to 09-15), 3.50% (2025-11-03), 3.25% (2025-12-19 to 2026-09-18), 3.50% (live, 2026-10-28). Change dates are only bracketed by those snapshots. | VERIFIED-primary [K-APY] |
| Polymarket holding reward | `0.04 · position_value · days/365`, only if Gamma `holdingRewardsEnabled=true` | 4.00% annualized on position value, sampled once an hour at random, paid daily, rate variable. Mostly long-dated political markets (all 3 test pairs are `false`; the 2028 presidential markets are `true`). The docs page existed by 2025-07-18; payouts were reported starting about 2025-09-24. | rate VERIFIED-primary [PM-POS]; start date secondary [PM-HOLD-2nd] |
| Polymarket idle pUSD | 0. No interest on idle collateral was found. | — | UNVERIFIED (none documented) |
| Polymarket taker rebate | `tier% · PM_fee` (§2) | default tier 0 | VERIFIED-primary |

## 6. Putting it together

**Per round trip** (YES on venue A at `p_A`, NO on venue B at `q_B = 1 − YES_bid_B`, size C, held to resolution):

```
gross        = C · (1 − p_A − q_B)
fees         = fee_K(C, P_K, θ_T(series, date), maker?) + fee_PM(C, p_PM, feeSchedule(market, date)) · (1 − taker_rebate_tier)
carry        = Σ_legs K_leg · r_DTB3(entry) · (t_cash_leg − t_entry)/365
offsets      = APY_K(date) · K_K · d_K/365 · 1[eligible]  +  0.04 · K_PM · d_PM/365 · 1[holdingRewardsEnabled]
ramps        = 0.5 · C · (bps_out + bps_in)/1e4  +  one-time funding cost / N_trades
gas          = 0 (relayer wallet) | 0.005 · n_onchain_tx (EOA)
net_edge     = gross − fees − carry + offsets − ramps − gas
early unwind = add exit taker fees on both venues (same formulas at exit prices), and end the carry at the unwind time
```

**Machine-readable parameters.**
* Dates are UTC, start-inclusive and end-exclusive. An empty `period_start` means since inception; an empty `period_end` means still in force.
* `scope` uses `key=value;...` filters on venue metadata. The per-market API config (§1 and §2) overrides these defaults whenever it is available.
* Formula ids: `F_K = ceil_cent(coef·C·P·(1−P))`, `F_PM1`, `F_PM2` (§2).

| period_start | period_end | venue | component | scope | value | unit | source |
|---|---|---|---|---|---|---|---|
| 2023-03-17 |  | kalshi | taker_formula | all | F_K | id | K-PDF |
| 2023-03-17 |  | kalshi | taker_coef | fee_multiplier=1;series!~^(KX)?(INX\|NASDAQ100) | 0.07 | coef | K-PDF |
| 2023-03-17 | 2026-07-03T17:00Z | kalshi | taker_coef | series~^(KX)?(INX\|NASDAQ100) | 0.035 | coef | K-PDF |
| 2026-07-03T17:00Z |  | kalshi | taker_coef | series~^KX(INX\|NASDAQ100) | 0.07 | coef | K-FEECHG |
|  |  | kalshi | taker_coef_multiplier | per series/event | fee_multiplier | x | K-SERIES;K-FEECHG |
| 2025-05-13 | 2025-07-08 | kalshi | maker_fee_flat | maker-fee series list (incl. KXFEDDECISION,KXFED,KXCPI) | 0.0025 | USD/contract, ceil cent | K-PDF (start UNVERIFIED, after 2025-01-23) |
| 2025-07-08 |  | kalshi | maker_coef | fee_type=quadratic_with_maker_fees | 0.0175 | coef | K-PDF;K-SERIES |
| 2023-03-17 | 2026-03-09 | kalshi | fee_rounding | all | ceil_cent_per_order | rule | K-PDF (per-order UNVERIFIED) |
| 2026-03-09 |  | kalshi | fee_rounding | all | ceil_1e-6_per_fill+align_0.01+order_accumulator | rule | K-ROUND (start UNVERIFIED) |
| 2023-03-17 |  | kalshi | settlement_fee | binary markets | 0 | USD | K-PDF;K-SETTLE |
|  |  | kalshi | settlement_lag | all | 0.0035–0.042 | days after determination | K-API |
| 2023-03-17 |  | kalshi | ramp_ach | deposit+withdrawal | 0 | USD | K-PDF;K-HELP |
| 2025-01-23 |  | kalshi | ramp_card_deposit | debit card | 0.02 | frac (max) | K-PDF;K-HELP |
| 2025-01-23 | 2026-02-05 | kalshi | ramp_card_withdrawal | debit card | 2.00 | USD/withdrawal | K-PDF |
| 2026-10-28 |  | kalshi | ramp_crypto | withdrawal | 0 | USD | K-HELP |
| 2024-10-10 | 2025-04-13 | kalshi | interest_apy | avg_balance>=250 | 0.0405 | APY | K-APY (boundaries = snapshots) |
| 2025-04-13 | 2025-08-16 | kalshi | interest_apy | avg_balance>=250 | 0.0375 | APY | K-APY (boundaries = snapshots) |
| 2025-08-16 | 2025-11-03 | kalshi | interest_apy | avg_balance>=250 | 0.0400 | APY | K-APY (boundaries = snapshots) |
| 2025-11-03 | 2025-12-19 | kalshi | interest_apy | avg_balance>=250 | 0.0350 | APY | K-APY (boundaries = snapshots) |
| 2025-12-19 | 2026-10-28 | kalshi | interest_apy | avg_balance>=250;US | 0.0325 | APY | K-APY (boundaries = snapshots) |
| 2026-10-28 |  | kalshi | interest_apy | avg_balance>=250;US | 0.0350 | APY | K-APY |
|  | 2026-01-05 | polymarket | taker_rate | all CLOB markets | 0 | rate | PM-CHANGELOG;PM-GAMMA |
| 2026-01-05 | 2026-03-30 | polymarket | taker_formula | fee-enabled markets | F_PM1 | id | PM-FEES-WB-0310 |
| 2026-01-05 | 2026-03-30 | polymarket | taker_rate | category=crypto;duration=15m | 0.25 | rate (exponent 2) | PM-CHANGELOG;PM-FEES-WB-0310 |
| 2026-02-12 | 2026-03-30 | polymarket | taker_rate | category=crypto;duration=5m | 0.25 | rate (exponent 2) | PM-CHANGELOG |
| 2026-03-06 | 2026-03-30 | polymarket | taker_rate | category=crypto;created>=2026-03-06 | 0.25 | rate (exponent 2) | PM-CHANGELOG |
| 2026-02-18 | 2026-03-30 | polymarket | taker_rate | league in (NCAAB,SerieA);created>=2026-02-18 | 0.0175 | rate (exponent 1) | PM-CHANGELOG;PM-FEES-WB-0310 |
| 2026-03-30 |  | polymarket | taker_formula | created>=2026-03-30 (or feeSchedule set) | F_PM2 | id | PM-FEES;PM-FEES-WB-0401 |
| 2026-03-30 | 2026-04-28 | polymarket | taker_rate | category=crypto | 0.072 | rate | PM-FEES-WB-0401 (end date UNVERIFIED, assumed V2 cutover) |
| 2026-04-28 |  | polymarket | taker_rate | category=crypto | 0.07 | rate | PM-FEES (start UNVERIFIED) |
| 2026-03-30 |  | polymarket | taker_rate | category=sports;created<2026-07-10 | 0.03 | rate | PM-FEES-WB-0401;PM-GAMMA |
| 2026-07-10 |  | polymarket | taker_rate | category=sports;created>=2026-07-10 | 0.05 | rate | PM-CHANGELOG;PM-GAMMA |
| 2026-03-30 |  | polymarket | taker_rate | category in (finance,politics,mentions,tech) | 0.04 | rate | PM-FEES |
| 2026-03-30 |  | polymarket | taker_rate | category in (economics,culture,weather,other) | 0.05 | rate | PM-FEES |
| 2026-03-30 |  | polymarket | taker_rate | category=geopolitics | 0 | rate | PM-FEES |
| 2026-01-05 |  | polymarket | fee_precision | all | 0.00001 | USD, round 5dp | PM-FEES |
| 2026-01-05 | 2026-04-28 | polymarket | fee_collection | buys | shares | rule | PM-FEES-WB-0401 |
| 2026-04-28 |  | polymarket | fee_collection | buys+sells | pUSD at match | rule | PM-CHANGELOG;PM-HOLDERS |
| 2026-05-28 |  | polymarket | taker_rebate | fee-paying taker trades | 0,0.03,0.08,0.18,0.32,0.44,0.50 | frac of taker fee by tier | PM-TAKER |
| 2026-03-30 |  | polymarket | maker_rebate_share | category!=crypto,sports | 0.25 | frac of taker fees | PM-MAKER |
| 2026-01-05 |  | polymarket | maker_rebate_share | category=crypto | 0.20 | frac of taker fees | PM-MAKER |
| 2026-07-10 |  | polymarket | maker_rebate_share | category=sports | 0.15 | frac of taker fees | PM-CHANGELOG |
| 2025-09-24 |  | polymarket | holding_reward | holdingRewardsEnabled=true | 0.04 | APY | PM-POS;PM-HOLD-2nd (start secondary) |
|  |  | polymarket | gas | wallet in (deposit,safe,proxy) | 0 | USD/tx | PM-WALLETS |
| 2026-10-28 |  | polymarket | gas | wallet=EOA | 0.005 | USD/tx (estimate) | POLY-RPC |
| 2026-10-28 |  | polymarket | ramp_bridge_in | USDC(Base/Eth/Polygon)->pUSD | 2.5 | bps | PM-BRIDGE-Q (live quote) |
| 2026-10-28 |  | polymarket | ramp_bridge_out | pUSD->USDC(Base/Eth) | 2.0 | bps | PM-BRIDGE-Q (live quote) |
|  |  | polymarket | ramp_wrap | USDC.e<->pUSD | 0 | bps | PM-PUSD |
|  |  | polymarket | resolution_liveness | UMA, undisputed | 0.0833 | days after proposal | PM-RES |
|  |  | polymarket | resolution_dispute | UMA, DVM vote | 4–6 | days total | PM-RES |
|  |  | both | risk_free | all | FRED:DTB3 | percent, discount basis | FRED |

**Worked example** (100 contracts; Kalshi YES ask 0.40; Polymarket NO 0.55 against YES bid 0.45; held 30 days)
* Assumptions: the market is fee-enabled on both venues, like the FOMC pair. Kalshi series is `quadratic`, m=1, taker. Polymarket is `economics_fees` 0.05 (F_PM2), taker, tier 0. r = DTB3 4.05%. Kalshi settles 300 s after determination; Polymarket settles 4 h after the event (2 h liveness plus proposer delay and redemption). Kalshi APY 3.50% (eligible). No holding reward. Relayer wallet.

| line | calculation | $ |
|---|---|---|
| Gross edge | 100 × (1 − 0.40 − 0.55) | **+5.0000** |
| Kalshi taker fee | ceil_cent(0.07·100·0.40·0.60 = 1.68) | −1.6800 |
| Polymarket taker fee | 0.05·100·0.55·0.45, rounded to 5 dp | −1.2375 |
| Carry, Kalshi leg | 41.68 × 0.0405 × 30.0035/365 | −0.1388 |
| Carry, Polymarket leg | 56.2375 × 0.0405 × 30.1667/365 | −0.1882 |
| Kalshi interest offset | 0.035 × 40 × 30/365 | +0.1151 |
| Ramps (rebalancing) | 0.5·100·$1·(2.0+2.5) bps | −0.0225 |
| Gas | relayer wallet | 0.0000 |
| **Net edge** | | **+1.85** (1.85¢ per contract; 1.9% on $97.92 committed, about 23% annualized) |

* **Sensitivities:**
  * Polymarket market `zero_fees`, geopolitics, or any non-crypto/sports market before 2026-03-30: net **+3.09**.
  * Polymarket politics (0.04): fee 0.99, net +2.10.
  * Polymarket crypto (0.07): fee 1.7325, net +1.35.
  * Kalshi leg as maker on a maker-fee series: fee 0.42 instead of 1.68, net +3.11.
  * Disputed UMA resolution: +5 days on the Polymarket leg, −$0.03.
  * Kalshi-only settlement delay like PRES-2024 (+75 days on $41.68 at a net 4.05% − 3.5% carry): −$0.05.
* **Break-even gap at these prices** ≈ 3.15¢ per contract (fees 2.92¢ plus carry net of interest 0.21¢ plus ramps 0.02¢).

## 7. Open questions / unverified

1. Kalshi rounding before 2026: per fill or per order? Exact cut-over date to the 6-dp/accumulator scheme (sometime from 2026-03-09)?
2. Kalshi fee history before 2023-03-17, and before 2025-10-04 in the series fee-change API. Exact start date of maker fees (between 2025-01-23 and 2025-05-13). Does `fee_multiplier` scale the maker fee?
3. ~~Polymarket: when were fees switched on for legacy (pre-2026-03-30) markets?~~ Resolved 2026-11-16 from on-chain fills: at the CLOB V2 cutover, 2026-04-28 (see §2).
4. Polymarket crypto 0.072 → 0.07 effective date. Combos 0.05 start date. Do "fee holidays" (`zero_fees`) start and end mid-life on a market?
5. Polymarket general formula for `exponent ≠ 1` under F_PM2: no such market was observed.
6. Polymarket holding-reward start date and history (secondary only). Does the platform auto-redeem resolved positions? Typical UMA proposer delay after the event?
7. Kalshi crypto-deposit provider fee (Zero Hash) and Coinbase USD↔USDC cost: not published or not verified. MoonPay rates are secondary.
8. Kalshi APY change dates are only bracketed by Wayback snapshots. The eligibility wording changed: "deposited through Kalshi Klear" in 2025, then "US users" from late 2025.
9. Polymarket US fee schedule (CFTC filings) not read first-hand.
10. Not costs but risks to model separately: resolution-wording mismatch (e.g. shutdown "on" vs "by"), venue settlement divergence, and partial fills or slippage beyond top of book (no historical books on either venue; see `data_sources.md`).

## Sources (all accessed 2026-10-28)

| key | URL |
|---|---|
| K-PDF | https://kalshi.com/docs/kalshi-fee-schedule.pdf. Wayback copies: `20230317202824`, `20250201011604` (Jan-2025), `20250514231857` (Apr/May-2025), `20250620203310` (Jun-2025), `20250708150126` (Jul-2025), `20251008232930` (Oct-2025), `20260612075630` (= "Feb 2026, 2.5.26 update"), each at `https://web.archive.org/web/<ts>/https://kalshi.com/docs/kalshi-fee-schedule.pdf` |
| K-ROUND | https://docs.kalshi.com/getting_started/fee_rounding.md |
| K-SERIES | https://docs.kalshi.com/api-reference/market/get-series.md; `GET https://api.elections.kalshi.com/trade-api/v2/series/{ticker}` |
| K-FEECHG | `GET https://api.elections.kalshi.com/trade-api/v2/series/fee_changes?show_historical=true`; `/events/fee_changes` |
| K-CHANGELOG | https://docs.kalshi.com/changelog/index.md |
| K-SETTLE | https://docs.kalshi.com/getting_started/market_settlement.md; https://docs.kalshi.com/getting_started/market_lifecycle.md |
| K-API | `GET .../markets/{ticker}` and `.../historical/markets/{ticker}` (`settlement_timer_seconds`, `settlement_ts`) |
| K-APY | https://help.kalshi.com/en/articles/13823847-apy-on-kalshi.md, plus Wayback copies of it and of help.kalshi.com/faq/interest-apy-on-kalshi and /navigating-the-exchange/your-portfolio/apy-on-kalshi |
| K-HELP | https://help.kalshi.com/llms.txt → articles 13823795 (card), 13823798 (bank), 13823799 (crypto dep.), 13823800 (wire), 13823802/03/04 (withdrawals), 15426429 (RTP) |
| PM-FEES | https://docs.polymarket.com/trading/fees.md. Snapshots: `https://web.archive.org/web/<ts>/https://docs.polymarket.com/trading/fees` for ts = 20260220174509, 20260310062215 (WB-0310), 20260330095359, 20260401214533 (WB-0401), 20260414210910, 20260515172252, 20260807183128 |
| PM-CHANGELOG | https://docs.polymarket.com/changelog/predictions.md |
| PM-MAKER / PM-TAKER | https://docs.polymarket.com/programs/maker-rebates.md / https://docs.polymarket.com/programs/taker-rebates.md |
| PM-MKT | https://docs.polymarket.com/market-data/market-details.md (`feeSchedule`, `holdingRewardsEnabled`) |
| PM-GAMMA / PM-CLOB | `https://gamma-api.polymarket.com/markets?slug=<slug>&closed=true`; `https://clob.polymarket.com/clob-markets/<condition_id>`; `https://clob.polymarket.com/fee-rate?token_id=<id>` |
| PM-HOLDERS | `https://data-api.polymarket.com/v2/holders?condition=0x8765…5d0d&include_pnl=true` |
| PM-POS / PM-PUSD / PM-RES | https://docs.polymarket.com/concepts/positions-tokens.md / https://docs.polymarket.com/concepts/pusd.md / https://docs.polymarket.com/concepts/resolution.md |
| PM-WALLETS / PM-LIFECYCLE | https://docs.polymarket.com/trading/wallets-auth.md / https://docs.polymarket.com/concepts/order-lifecycle.md |
| PM-BRIDGE-Q | https://docs.polymarket.com/trading/bridge/quote.md, https://docs.polymarket.com/trading/bridge/withdraw.md; live `POST https://bridge.polymarket.com/quote` |
| PM-HOLD-2nd | https://www.cointribune.com/en/polymarket-rolls-out-4-annual-rewards-for-long-term-market-positions/ (secondary) |
| ONRAMP-2nd | https://eco.com/support/en/articles/15210390-best-stablecoin-onramps-2026-moonpay-transak-coinbase-onramp-compared (secondary) |
| PMUS-2nd | https://www.cftc.gov/filings/orgrules/rules09292630356.pdf, https://www.cftc.gov/filings/orgrules/rules10142633348.pdf (found by search, not opened) |
| POLY-RPC | `eth_gasPrice` / `eth_feeHistory` at https://polygon-bor-rpc.publicnode.com; POL/USD from https://api.coingecko.com/api/v3/simple/price |
| FRED | https://fred.stlouisfed.org/series/DTB3 (CSV: https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3) |
