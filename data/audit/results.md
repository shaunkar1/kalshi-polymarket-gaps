# Source audit raw results

Generated 2026-10-28 19:35 UTC by `scripts/source_audit.py`. Times are UTC.
Kalshi historical cutoff at run time: `{"market_positions_last_updated_ts": "2026-08-29T00:00:00Z", "market_settled_ts": "2026-08-29T00:00:00Z", "orders_updated_ts": "2026-10-14T00:00:00Z", "trades_created_ts": "2026-08-29T00:00:00Z"}`.
CryptoHouse `polymarket.orders_filled` range: 2022-11-21 19:50 to 2026-01-05 22:05 (257649337 rows).

## fomc_2026_09: Sept 2026 FOMC decision, 'hike 25bp' leg

- Kalshi `KXFEDDECISION-26SEP-H25` (live tier): open 2025-09-29 14:00, close 2026-09-16 17:59, result `yes`, volume 18770408.08
- Polymarket `will-the-fed-increase-interest-rates-by-25-bps-after-the-september-2026-meeting-649` (v1, negRisk=True): start 2026-05-13 21:23, closed 2026-09-16 21:40, outcomePrices [1.0, 0.0], volume 42158279.47949004

| venue | endpoint | variant | ok | status | n | first | last | median step (s) | note |
|---|---|---|---|---|---|---|---|---|---|
| kalshi | `GET /events/{event_ticker}` | with_nested_markets=true | yes | 200 | 5 | - | - | - |  |
| kalshi | `GET /markets` | event_ticker=KXFEDDECISION-26SEP | yes | 200 | 5 | - | - | - |  |
| kalshi | `GET /markets/{ticker}` | KXFEDDECISION-26SEP-H25 | yes | 200 | None | - | - | - |  |
| kalshi | `GET /historical/markets` | event_ticker=KXFEDDECISION-26SEP | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /historical/markets/{ticker}` | KXFEDDECISION-26SEP-H25 | no | 404 | None | - | - | - | {"error":{"code":"failed_to_get_market_by_ticker:_not_found","message":"failed to get market by ticker: not found"}} |
| kalshi | `GET /markets/trades` | ticker, limit=1000, up to 100 pages | yes | 200 | 24242 | 2026-08-22 00:01 | 2026-09-16 17:58 | 12 |  |
| kalshi | `GET /historical/trades` | ticker, limit=1000, up to 100 pages | yes | 200 | 9670 | 2026-03-05 12:32 | 2026-08-28 23:58 | 15 |  |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life (352d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 507119.000000, max candlesticks: 5000"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | yes | 200 | 3348 | 2026-09-13 17:59 | 2026-09-16 17:59 | 60 | 2957 candles with trades, 3348 with yes_bid/yes_ask OHLC; window holds ~4320 periods |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=60, full life (352d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 8451.983333, max candlesticks: 5000"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1440, full life (352d) | yes | 200 | 333 | 2025-09-30 04:00 | 2026-09-16 04:00 | 86400.0 | 151 candles with trades, 333 with yes_bid/yes_ask OHLC; window holds ~352 periods |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | yes | 200 | 46132 | 2025-09-29 16:24 | 2026-09-16 17:59 | 120 |  |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life (352d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 507119.000000, max candlesticks: 5000"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | no | 404 | None | - | - | - | {"error":{"code":"failed_to_get_market_by_ticker:_not_found","message":"failed to get market by ticker: not found"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=60, full life (352d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 8451.983333, max candlesticks: 5000"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1440, full life (352d) | no | 404 | None | - | - | - | {"error":{"code":"failed_to_get_market_by_ticker:_not_found","message":"failed to get market by ticker: not found"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | no | 404 | None | - | - | - | {"error":{"code":"failed_to_get_market_by_ticker:_not_found","message":"failed to get market by ticker: not found"}} |
| kalshi | `GET /markets/{ticker}/orderbook` | settled market | no | 200 | 0 | - | - | - | bids only (asks implied as 1 - opposite bid); no_dollars: 0 levels, yes_dollars: 0 levels |
| polymarket | `GET gamma /events/slug/{slug}` | fed-decision-in-september-762 | yes | 200 | 5 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, default filters | no | 200 | 0 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET gamma /markets/keyset` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET gamma /events/{id}` | duplicate event 432066 | yes | 200 | 5 | - | - | - | same title as main event; volume $53,020; Gamma 'Yes'=1 on: ['Will there be no change in Fed interest rates after the September 2026 meeting?'] |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=5m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=30m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=60m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=180m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=360m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=720m | yes | 200 | 251 | 2026-05-14 00:00 | 2026-09-16 12:00 | 43200.0 |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1440m | yes | 200 | 126 | 2026-05-14 00:00 | 2026-09-16 00:00 | 86400 |  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=1m | yes | 200 | 10056 | 2026-09-09 21:41 | 2026-09-16 21:40 | 60 | 45 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 15d before close, fidelity=1m | yes | 200 | 21520 | 2026-09-01 21:41 | 2026-09-16 21:40 | 60 | 67 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 16d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 21d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=60m | yes | 200 | 168 | 2026-09-09 22:00 | 2026-09-16 21:00 | 3600 | 27 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = first 7d after start, fidelity=1m | yes | 200 | 10046 | 2026-05-13 21:38 | 2026-05-20 21:23 | 60 | 32 distinct prices |
| polymarket | `GET clob /prices-history` | fidelity=1m, full life chunked into 14d windows | yes | 200 | 180909 | 2026-05-13 21:38 | 2026-09-16 21:40 | 60.0 |  |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket omitted | yes | 200 | 252 | 2026-05-14 00:00 | 2026-09-17 00:00 | 43200 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=1800 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=3600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=10800 | yes | 200 | 689 | 2026-05-14 00:00 | 2026-09-17 00:00 | 10800.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=43200 | yes | 200 | 252 | 2026-05-14 00:00 | 2026-09-17 00:00 | 43200 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=86400 | yes | 200 | 127 | 2026-05-14 00:00 | 2026-09-17 00:00 | 86400.0 | resolution_seconds=[0, 86400] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=omitted | yes | 200 | 672 | 2026-09-02 22:00 | 2026-09-16 21:30 | 1800 | resolution_seconds=[0, 1800] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=60 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=300 | yes | 200 | 4028 | 2026-09-02 21:45 | 2026-09-16 21:40 | 300 | resolution_seconds=[0, 300] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=1800 | yes | 200 | 672 | 2026-09-02 22:00 | 2026-09-16 21:30 | 1800 | resolution_seconds=[0, 1800] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=10800 | yes | 200 | 112 | 2026-09-03 00:00 | 2026-09-16 21:00 | 10800 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | as_of=close | yes | 200 | 1 | 2026-09-16 21:35 | 2026-09-16 21:35 | - | resolution_seconds=[300] |
| polymarket | `GET clob /book` | resolved Yes token | no | 404 | None | - | - | - | {"error":"No orderbook exists for the requested token id"}  |
| polymarket | `GET data /v2/trades` | condition, taker_only, up to 100 pages | yes | 200 | 38863 | 2026-05-14 04:41 | 2026-09-16 21:39 | 21.0 | cursor exhausted; oldest trade is within 2d of market start |
| polymarket | `GET data /trades (v1)` | market=<condition>, limit=5 | yes | 200 | 5 | - | - | - |  |
| polymarket | `GET data /v2/tokens` | condition | yes | 200 | 2 | - | - | - |  |
| polymarket | `GET data /v2/resolutions` | condition | yes | 200 | 1 | - | - | - | status=resolved price=1000000000000000000 disputed=False |
| polymarket | `SQL cryptohouse polymarket.orders_filled` | fills touching Yes token | no | 200 | 0 | - | - | - |  |

## pres_2024: 2024 presidential election, Trump wins

- Kalshi `PRES-2024-DJT` (historical tier): open 2024-10-04 12:15, close 2025-01-20 17:03, result `yes`, volume 262334207.00
- Polymarket `will-donald-trump-win-the-2024-us-presidential-election` (v1, negRisk=True): start 2024-01-04 22:58, closed 2024-11-06 15:17, outcomePrices [1.0, 0.0], volume 1531479284.504353

| venue | endpoint | variant | ok | status | n | first | last | median step (s) | note |
|---|---|---|---|---|---|---|---|---|---|
| kalshi | `GET /events/{event_ticker}` | with_nested_markets=true | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /markets` | event_ticker=PRES-2024 | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /markets/{ticker}` | PRES-2024-DJT | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /historical/markets` | event_ticker=PRES-2024 | yes | 200 | 6 | - | - | - |  |
| kalshi | `GET /historical/markets/{ticker}` | PRES-2024-DJT | yes | 200 | None | - | - | - |  |
| kalshi | `GET /markets/trades` | ticker, limit=1000, up to 100 pages | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /historical/trades` | ticker, limit=1000, up to 100 pages | yes | 200 | 100000 | 2024-10-04 12:16 | 2025-01-20 17:03 | 1 | paging stopped at 100 pages (newest 100000 trades); first_ts found by binary search on max_ts; median gap is for the paged trades |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life (108d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 155808.800000, max candlesticks: 5000"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=60, full life (108d) | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1440, full life (108d) | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life (108d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 155808.800000, max candlesticks: 5000"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | yes | 200 | 360 | 2025-01-17 17:09 | 2025-01-20 17:03 | 360 | 360 candles with trades, 360 with yes_bid/yes_ask OHLC; window holds ~4320 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=60, full life (108d) | yes | 200 | 2025 | 2024-10-04 13:00 | 2025-01-20 17:00 | 3600.0 | 2022 candles with trades, 2025 with yes_bid/yes_ask OHLC; window holds ~2596 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1440, full life (108d) | yes | 200 | 108 | 2024-10-05 04:00 | 2025-01-20 05:00 | 86400 | 108 candles with trades, 108 with yes_bid/yes_ask OHLC; window holds ~108 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | yes | 200 | 43561 | 2024-10-04 12:16 | 2025-01-20 17:03 | 60.0 |  |
| kalshi | `GET /markets/{ticker}/orderbook` | settled market | no | 200 | 0 | - | - | - | bids only (asks implied as 1 - opposite bid); no_dollars: 0 levels, yes_dollars: 0 levels |
| polymarket | `GET gamma /events/slug/{slug}` | presidential-election-winner-2024 | yes | 200 | 17 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, default filters | no | 200 | 0 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET gamma /markets/keyset` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=5m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=30m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=60m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=180m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=360m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=720m | yes | 200 | 614 | 2024-01-05 00:00 | 2024-11-06 12:00 | 43200 |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1440m | yes | 200 | 307 | 2024-01-05 00:00 | 2024-11-06 00:00 | 86400.0 |  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=1m | yes | 200 | 10074 | 2024-10-30 15:18 | 2024-11-06 15:17 | 60 | 499 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 15d before close, fidelity=1m | yes | 200 | 21588 | 2024-10-22 15:18 | 2024-11-06 15:17 | 60 | 514 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 16d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 21d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=60m | yes | 200 | 167 | 2024-10-30 16:00 | 2024-11-06 15:00 | 3600.0 | 110 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = first 7d after start, fidelity=1m | yes | 200 | 10019 | 2024-01-04 23:38 | 2024-01-11 22:57 | 60.0 | 25 distinct prices |
| polymarket | `GET clob /prices-history` | fidelity=1m, full life chunked into 14d windows | yes | 200 | 441431 | 2024-01-04 23:38 | 2024-11-06 15:17 | 60.0 |  |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket omitted | yes | 200 | 615 | 2024-01-05 00:00 | 2024-11-07 00:00 | 43200.0 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=1800 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=3600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=10800 | yes | 200 | 615 | 2024-01-05 00:00 | 2024-11-06 15:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=43200 | yes | 200 | 615 | 2024-01-05 00:00 | 2024-11-07 00:00 | 43200.0 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=86400 | yes | 200 | 308 | 2024-01-05 00:00 | 2024-11-07 00:00 | 86400 | resolution_seconds=[0, 86400] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=omitted | yes | 200 | 29 | 2024-10-24 00:00 | 2024-11-06 15:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=60 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=300 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=1800 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=10800 | yes | 200 | 29 | 2024-10-24 00:00 | 2024-11-06 15:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | as_of=close | yes | 200 | 1 | 2024-11-06 12:00 | 2024-11-06 12:00 | - | resolution_seconds=[10800] |
| polymarket | `GET clob /book` | resolved Yes token | no | 404 | None | - | - | - | {"error":"No orderbook exists for the requested token id"}  |
| polymarket | `GET data /v2/trades` | condition, taker_only, up to 100 pages | yes | 200 | 100000 | 2024-11-05 08:44 | 2024-11-06 15:20 | 0 | stopped at 100 pages; oldest trade is NOT within 2d of market start |
| polymarket | `GET data /trades (v1)` | market=<condition>, limit=5 | yes | 200 | 5 | - | - | - |  |
| polymarket | `GET data /v2/tokens` | condition | yes | 200 | 2 | - | - | - |  |
| polymarket | `GET data /v2/resolutions` | condition | yes | 200 | 1 | - | - | - | status=resolved price=1000000000000000000 disputed=False |
| polymarket | `SQL cryptohouse polymarket.orders_filled` | fills touching Yes token | yes | 200 | 3450272 | 2024-01-05 02:36 | 2024-11-06 15:20 | - |  |

## shutdown_2025_10: US government shutdown on/by Oct 1, 2025

- Kalshi `KXGOVSHUT-25OCT01` (historical tier): open 2025-09-16 00:00, close 2025-10-01 14:00, result `yes`, volume 6796800.00
- Polymarket `us-government-shutdown-by-october-1` (v1, negRisk=False): start 2025-09-02 00:55, closed 2025-10-01 06:31, outcomePrices [1.0, 0.0], volume 13491651.789377

| venue | endpoint | variant | ok | status | n | first | last | median step (s) | note |
|---|---|---|---|---|---|---|---|---|---|
| kalshi | `GET /events/{event_ticker}` | with_nested_markets=true | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /markets` | event_ticker=KXGOVSHUT-25OCT01 | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /markets/{ticker}` | KXGOVSHUT-25OCT01 | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /historical/markets` | event_ticker=KXGOVSHUT-25OCT01 | yes | 200 | 1 | - | - | - |  |
| kalshi | `GET /historical/markets/{ticker}` | KXGOVSHUT-25OCT01 | yes | 200 | None | - | - | - |  |
| kalshi | `GET /markets/trades` | ticker, limit=1000, up to 100 pages | no | 200 | 0 | - | - | - |  |
| kalshi | `GET /historical/trades` | ticker, limit=1000, up to 100 pages | yes | 200 | 28992 | 2025-09-16 01:42 | 2025-10-01 13:59 | 6 |  |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life (16d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 22440.000000, max candlesticks: 5000"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=60, full life (16d) | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1440, full life (16d) | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | no | 404 | None | - | - | - | {"error":{"code":"not_found","message":"not found"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life (16d) | no | 400 | None | - | - | - | {"error":{"code":"bad_request","message":"bad request","details":"requested time range with candlesticks: 22440.000000, max candlesticks: 5000"}} |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, last 3 days | yes | 200 | 4056 | 2025-09-28 14:01 | 2025-10-01 14:00 | 60 | 3584 candles with trades, 4056 with yes_bid/yes_ask OHLC; window holds ~4320 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=60, full life (16d) | yes | 200 | 371 | 2025-09-16 01:00 | 2025-10-01 14:00 | 3600.0 | 365 candles with trades, 371 with yes_bid/yes_ask OHLC; window holds ~374 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1440, full life (16d) | yes | 200 | 16 | 2025-09-16 04:00 | 2025-10-01 04:00 | 86400 | 16 candles with trades, 16 with yes_bid/yes_ask OHLC; window holds ~15 periods |
| kalshi | `GET /historical/markets/{ticker}/candlesticks` | period_interval=1, full life chunked into <=5000-candle requests | yes | 200 | 17398 | 2025-09-16 00:02 | 2025-10-01 14:00 | 60 |  |
| kalshi | `GET /markets/{ticker}/orderbook` | settled market | no | 200 | 0 | - | - | - | bids only (asks implied as 1 - opposite bid); no_dollars: 0 levels, yes_dollars: 0 levels |
| polymarket | `GET gamma /events/slug/{slug}` | us-government-shutdown-by-october-1 | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, default filters | no | 200 | 0 | - | - | - |  |
| polymarket | `GET gamma /markets` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET gamma /markets/keyset` | slug=<market>, closed=true | yes | 200 | 1 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=5m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=30m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=60m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=180m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=360m | no | 200 | 0 | - | - | - |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=720m | yes | 200 | 58 | 2025-09-02 12:00 | 2025-10-01 00:00 | 43200 |  |
| polymarket | `GET clob /prices-history` | interval=max, fidelity=1440m | yes | 200 | 29 | 2025-09-03 00:00 | 2025-10-01 00:00 | 86400.0 |  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=1m | yes | 200 | 10078 | 2025-09-24 06:32 | 2025-10-01 06:31 | 60 | 152 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 15d before close, fidelity=1m | yes | 200 | 21589 | 2025-09-16 06:32 | 2025-10-01 06:31 | 60.0 | 185 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 16d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 21d before close, fidelity=1m | no | 400 | None | - | - | - | {"error":"invalid filters: 'startTs' and 'endTs' interval is too long"}  |
| polymarket | `GET clob /prices-history` | startTs/endTs = last 7d before close, fidelity=60m | yes | 200 | 168 | 2025-09-24 07:00 | 2025-10-01 06:00 | 3600 | 63 distinct prices |
| polymarket | `GET clob /prices-history` | startTs/endTs = first 7d after start, fidelity=1m | yes | 200 | 10065 | 2025-09-02 01:11 | 2025-09-09 00:55 | 60.0 | 77 distinct prices |
| polymarket | `GET clob /prices-history` | fidelity=1m, full life chunked into 14d windows | yes | 200 | 42070 | 2025-09-02 01:11 | 2025-10-01 06:31 | 60 |  |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket omitted | yes | 200 | 59 | 2025-09-02 12:00 | 2025-10-01 12:00 | 43200.0 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=1800 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=3600 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=10800 | yes | 200 | 59 | 2025-09-02 12:00 | 2025-10-01 03:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=43200 | yes | 200 | 59 | 2025-09-02 12:00 | 2025-10-01 12:00 | 43200.0 | resolution_seconds=[0, 43200] |
| polymarket | `GET data /v2/prices-history` | interval=max, bucket_seconds=86400 | yes | 200 | 31 | 2025-09-02 00:00 | 2025-10-02 00:00 | 86400.0 | resolution_seconds=[0, 86400] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=omitted | yes | 200 | 29 | 2025-09-17 12:00 | 2025-10-01 03:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=60 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=300 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=1800 | no | 200 | 0 | - | - | - | resolution_seconds=[] |
| polymarket | `GET data /v2/prices-history` | start/end = last 14d before close, bucket_seconds=10800 | yes | 200 | 29 | 2025-09-17 12:00 | 2025-10-01 03:00 | 43200.0 | resolution_seconds=[0, 10800] |
| polymarket | `GET data /v2/prices-history` | as_of=close | yes | 200 | 1 | 2025-10-01 00:00 | 2025-10-01 00:00 | - | resolution_seconds=[10800] |
| polymarket | `GET clob /book` | resolved Yes token | no | 404 | None | - | - | - | {"error":"No orderbook exists for the requested token id"}  |
| polymarket | `GET data /v2/trades` | condition, taker_only, up to 100 pages | yes | 200 | 16531 | 2025-09-02 04:52 | 2025-10-01 06:31 | 18.0 | cursor exhausted; oldest trade is within 2d of market start |
| polymarket | `GET data /trades (v1)` | market=<condition>, limit=5 | yes | 200 | 5 | - | - | - |  |
| polymarket | `GET data /v2/tokens` | condition | yes | 200 | 2 | - | - | - |  |
| polymarket | `GET data /v2/resolutions` | condition | yes | 200 | 1 | - | - | - | status=resolved price=1000000000000000000 disputed=False |
| polymarket | `SQL cryptohouse polymarket.orders_filled` | fills touching Yes token | yes | 200 | 20839 | 2025-09-02 04:52 | 2025-10-01 06:31 | - |  |

## live_reference

| venue | endpoint | variant | ok | status | n | first | last | median step (s) | note |
|---|---|---|---|---|---|---|---|---|---|
| kalshi | `GET /markets/{ticker}/orderbook` | KXFEDDECISION-26DEC-H0 | yes | 200 | 69 | - | - | - | bids only (asks implied as 1 - opposite bid); no_dollars: 53 levels, yes_dollars: 16 levels |
| kalshi | `GET /series/{series}/markets/{ticker}/candlesticks` | KXFEDDECISION-26DEC-H0, period_interval=1, last 1d | yes | 200 | 403 | 2026-10-27 19:40 | 2026-10-28 19:39 | 60.0 |  |
| polymarket | `GET clob /book` | open Dec 2026 'no change' token | yes | 200 | 69 | - | - | - | will-there-be-no-change-in-fed-interest-rates-after-the-december-2026-meeting-20260729232808635: 16 bid / 53 ask levels; timestamp=1793216366310 |
| polymarket | `GET clob /prices-history` | open market, interval=1d, fidelity=1m | yes | 200 | 1358 | 2026-10-27 19:36 | 2026-10-28 19:34 | 60 |  |
| polymarket | `GET data /v2/prices-history` | open market, interval=1d, bucket_seconds=60 | yes | 200 | 1435 | 2026-10-27 19:40 | 2026-10-28 19:39 | 60.0 |  |

