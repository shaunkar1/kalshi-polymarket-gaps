# Instructions for AI agents working on this repository

Read [HANDOFF.md](HANDOFF.md) first. It covers the project's status, results and where everything lives, and it lists the things that need a person. This file covers how to work in the code and data without breaking the study's guarantees.

## What this is

`kpgap` asks whether price gaps between matched Kalshi and Polymarket contracts (Fed decisions, CPI, US government shutdowns, US elections, 2024–2026) are arbitrage or payment for costs and risk. The final answer is in `docs/paper.md`. The project is complete. Treat new work as an extension, and do not quietly change published numbers.

## Setup and checks

```bash
uv sync                      # Python >= 3.11, dependencies in pyproject.toml / uv.lock
scripts/restore_data.sh      # data/lake, data/orderbooks, large result CSVs from the GitHub release (gh + zstd)
uv run pytest -q             # must stay green (18 tests)
```

Without the restored data, only the tests, the docs and the committed small CSVs work.

## Layout

| Path | Contents |
|---|---|
| `src/kpgap/` | Library code:<br>- `kalshi.py`, `polymarket.py`, `cryptohouse.py`, `http.py`: read-only API clients<br>- `catalog.py`: market catalog<br>- `matching.py`: pairing rules<br>- `pull.py`: resumable pulls<br>- `align.py`: 1-minute pair panel<br>- `backtest.py`: gaps and episodes<br>- `netpnl.py`: cost engine<br>- `books.py`: order-book recorder<br>- `schema.py`: parquet schemas |
| `scripts/` | One script per pipeline step. The order is `scripts/run_pipeline.sh`. Each has a docstring with its usage |
| `data/pairs.csv` | The 636 matched pairs. **Frozen** (see rules) |
| `data/*.csv` (small) | Cost inputs (`pm_fee_config.csv`, `dtb3.csv`), disputes, exclusions, the pair audit, recorder targets |
| `data/results/` | Committed result CSVs. The four large ones are gitignored and live in the release |
| `data/lake/`, `data/orderbooks/`, `data/state/` | Gitignored raw data and pull checkpoints, from the release |
| `docs/` | Paper, methods and generated results (`docs/results/*.md`), figures |
| `slides/source/` | Source of the slide deck (one `<section>` per file; order in `deck.json`). `scripts/build_slides.py` builds `slides/deck.html` and `slides/deck.pdf` |
| `deploy/recorder/` | systemd unit for the always-on order-book recorder (installed by `scripts/deploy_recorder.sh`) |

## Rules that protect the study

1. **Do not re-score or relabel pairs.**
   - The rubric flags and scores in `data/pairs.csv` were frozen before any gap statistic was computed. That is the H2 pre-registration in `docs/hypotheses.md`.
   - `scripts/match.py` keeps committed rows and only updates `status` and appends new pairs.
   - To remove a pair, add a dated row with the reason to `data/pair_exclusions.csv`. Never edit or delete rows by hand.
2. **The pre-registered tests stay as registered.**
   - H1–H3 and their success criteria are in `docs/hypotheses.md`.
   - Report new analyses as exploratory, as `scripts/explore.py` and paper Section 7 do. Do not swap them in for the registered tests.
3. **Generated files are generated.**
   - These are written by scripts: `docs/results/final_tables.md` (`scripts/analysis.py`), `docs/results/explore.md` (`scripts/explore.py`), `docs/results/baseline_tables.md` (`scripts/backtest.py`), `docs/pair_audit.md` (`scripts/pair_audit.py report`) and the figures in `docs/figures/`. Change the script and rerun it; never edit these outputs by hand.
   - `scripts/hypothesis_preview.py` and `scripts/election_night.py` contain some hard-coded prose. Re-read their output after a rerun.
4. **Keep numbers consistent everywhere they appear.**
   - `docs/paper.md` is hand-written, and its numbers must match the generated tables.
   - After changing a result, update the paper, rerender it, and rebuild the slides:
     - paper: `uv run --with reportlab --with pillow python scripts/render_paper.py docs/paper.md docs/paper.pdf`
     - slides: edit `slides/source/`, then run `scripts/build_slides.py --pdf`
   - The Google Docs listed in HANDOFF.md hold the same numbers, and so does the one-pager.
5. **Never commit large data.**
   - `data/.gitignore` and `logs/.gitignore` keep the lake, the order books and the big CSVs out of git. New large outputs go in a new GitHub release, not the repository.
   - Use `git add <paths>`, not `git add -A`.
6. **The APIs are read-only and need no keys.** Nothing here places orders or holds credentials, and nothing should.

## Running the pipeline

- **Steps after the pulls** (`backtest.py` through `analysis.py`, `explore.py`) run on the restored data in about 20 minutes in total. `explore.py` walks 1.07M order-book snapshots and is the slowest.
- **The pulls** (`pull.py`) take hours. Kalshi throttles hard after bursts (HTTP 429), so keep total load around 12 requests per second, and retry failed Kalshi markets at low concurrency (`--workers 2`). The original Kalshi pulls ran on the recorder VM via `scripts/remote_pull.sh`.
- **The recorder** (`scripts/record_books.py`) snapshots the top 10 levels of every open pair on both venues about every 45 seconds. Deploy it with `scripts/deploy_recorder.sh user@host` and copy its data back with `scripts/sync_orderbooks.sh user@host`. Its market list (`data/recorder_targets.csv`) needs a refresh after each CPI release, because Polymarket lists next month's CPI markets only after the print: run `scripts/match.py`, then `deploy_recorder.sh user@host --targets`.

## API behavior that is easy to get wrong

These were found empirically in October 2026 (full detail in `docs/data_sources.md`). Re-check them before relying on them.

**Kalshi**
- Settled markets and trades older than `GET /historical/cutoff` exist only under `/historical/...`.
- Live and historical candles use different field names: `close_dollars`/`volume_fp` versus `close`/`volume`.
- At most 5,000 candles per request.

**Polymarket price history**
- CLOB `/prices-history` with `interval=max` is empty below fidelity 720 for resolved markets. Explicit `startTs`/`endTs` windows of up to about 15 days still return 1-minute points. These are midpoints, not trades.
- Data API v2 `/v2/prices-history` keeps only 3h and 12h buckets for old markets.
- 1-minute midpoints snap to about 0.50 when a book empties, which creates phantom gaps. `kpgap.align` filters these.

**Polymarket trades and books**
- Goldsky's order-book subgraph has been dead since Polymarket's V2 migration.
- CryptoHouse ClickHouse `polymarket.orders_filled` (user `crypto`, no password) has on-chain fills up to 2026-01-05 only.
- CLOB `GET /books?token_ids=` fails. Use `POST /books` with `[{"token_id": ...}]`.

**Polymarket market listings**
- Gamma `/markets` defaults to `closed=false`, so pass `closed=true` for resolved markets.
- Duplicate events with the same title exist. Pick by volume.

## Editing the Google Docs (only with a Google Docs connector)

- **Figure images.** Docs can only embed an image whose Drive file is shared as "Anyone with the link". Use `https://drive.google.com/uc?export=view&id=<file id>` as the URI and check it first: an anonymous `curl -sL` must return `image/png`, not `text/html`.
- **Fonts.** The Docs use Times New Roman. Setting `weightedFontFamily` drops bold, so set bold again afterwards. Applying a named heading style clears the font, so set the font again too.
- **Revisions.** Read the document fresh before every guarded batch (`requiredRevisionId`). Other people edit these Docs.

## Open items

HANDOFF.md lists them.
- **Google Docs.** They still show the 12 November numbers; the repository has the 16 November revision. Eight figures there need a person to set Drive link sharing first.
- **Further research.** The only remaining work is updating realized P&L as the open pairs settle.
- **Fee dates.** `scripts/fee_dates.py` reads public Polygon RPCs. publicnode serves only recent blocks, so the script uses drpc and Tenderly for older receipts.

## Writing style for docs in this repo

Plain, specific prose with the number in the sentence ("fees rose from 1.1¢ to 1.8¢"), not adjectives. Say what was pre-registered and what is exploratory. Report results that miss a registered threshold as misses.
