# Data schema

The tables live as parquet files under `data/lake/`. That directory is not committed; it is rebuilt by `scripts/pull.py`. The exact arrow schemas are in [`src/kpgap/schema.py`](../src/kpgap/schema.py). All timestamps are UTC (microseconds). Prices are dollars on a $1 YES contract.

| Table | File(s) | Grain | Key |
|---|---|---|---|
| `markets` | `data/lake/markets.parquet` | one row per market per venue | (`venue`, `market_id`) |
| `prices_1m` | `data/lake/prices_1m/<venue>/<market_id>.parquet` | one row per observed minute | (`venue`, `market_id`, `ts`) |
| `trades` | `data/lake/trades/<venue>/<market_id>/part-*.parquet` | one row per fill | (`venue`, `market_id`, `trade_id`) |
| `pairs` | `data/pairs.csv` (committed, hand-reviewed) | one row per matched pair | `pair_id` |
| `orderbooks` | `data/orderbooks/<venue>/<YYYY-MM-DD>/<HH>.parquet` | one row per price level per snapshot | (`venue`, `market_id`, `ts`, `side`, `level`) |

## markets

| column | Kalshi | Polymarket |
|---|---|---|
| `market_id` | market ticker | condition id |
| `event_id` / `series_id` | event ticker / series ticker | Gamma event id / event slug |
| `category` | fed, election, shutdown, cpi (from discovery rules in `kpgap.catalog`) | same |
| `title`, `outcome`, `rules` | title, yes_sub_title, rules_primary + rules_secondary | question, groupItemTitle, description |
| `yes_token_id`, `no_token_id` | null | CLOB asset ids |
| `open_ts`, `close_ts`, `settle_ts` | open_time, close_time, settlement_ts | startDate, closedTime (or endDate), `/v2/resolutions` last_update_timestamp |
| `status` | open, closed, settled | open, closed |
| `result` | 1 or 0 from `result` | `outcomePrices[0]` once closed |
| `volume_contracts` / `volume_usd` | volume_fp / null | null / volumeNum |
| `source_tier` | live or historical API tier | v1 (CTF) or v2 (Protocol V2) |

## prices_1m

| column | Kalshi (1-minute candlesticks) | Polymarket (CLOB `/prices-history`, fidelity 1) |
|---|---|---|
| `ts` | candle end (`end_period_ts`) | sample time |
| `yes_bid`, `yes_ask` | close of the yes_bid and yes_ask OHLC | null (not available historically) |
| `mid` | (bid + ask)/2 when 0 < bid ≤ ask < 1 | sampled price, which behaves as the midpoint |
| `last` | close of the trade-price OHLC (null if no trade that minute) | null |
| `volume`, `open_interest` | contracts | null |

Kalshi leaves out minutes with no activity, while Polymarket has a point every minute. Alignment (`kpgap.align`) carries the last observation forward, up to a staleness cap.

## trades

`yes_price` is always expressed as the YES contract, so a Polymarket fill on the NO token at 0.30 is recorded as 0.70. `taker_side` is also stated in YES terms: `buy_yes` or `sell_yes`. Sources:

| venue | source value | where it comes from |
|---|---|---|
| Kalshi | `kalshi_live`, `kalshi_hist` | `/markets/trades` and `/historical/trades`; duplicates across the two are removed on `trade_id` |
| Polymarket | `pm_data_v2` | Data API `/v2/trades` (taker fills only) |

## pairs

The pairs table is edited by hand and validated by `scripts/match.py`. It has these columns:

- `pm_yes_is_kalshi_yes`: the orientation of the Polymarket market relative to Kalshi.
- `label`: equivalent, subset or mismatched.
- `w_flag`, `s_flag`, `t_flag`, `o_flag`: the four rubric flags.
- `rubric_score`: `min(3, w+s+t+o)`.
- `rationale`: free text explaining the label and flags.

See [`resolution_rubric.md`](resolution_rubric.md).

## orderbooks

The live recorder (`scripts/record_books.py`) writes these snapshots. Both venues are stored as YES bids and YES asks:

- Kalshi publishes bids only. YES asks are derived from NO bids as `ask = 1 − no_bid`.
- Polymarket books for the YES token are stored as-is.
- `ts` is the cycle's start time, shared by both venues. Since 2026-11-16 the recorder fetches both venues at once and stores each venue's response time in `fetched_at`, typically within 0.1 s of each other. Earlier files have no `fetched_at`, because the venues were fetched one after the other, a few seconds apart.
