# Handover: Kalshi vs Polymarket price gaps

Status on 16 November 2026: **the project is finished.** The final results, the Milestone 2 paper, the slide deck and the one-page progress report are done. The last planned check, a hand audit of 10% of the matched pairs, was completed on 16 November and found no errors. Nothing more is required. A few optional extensions are listed at the end.

## The answer

When Kalshi and Polymarket price the same event differently, the gap is mostly payment for costs and risk, not arbitrage.
- **Gap versus cost.** A typical gap at entry is 3.9¢ per $1 contract. Capturing it costs about 5.4¢:
  - spreads 1.9¢
  - fees 1.4¢
  - capital lock-up 0.7¢
  - resolution risk 1.3¢
  - latency 0.06¢
- **Few gaps pay.** Only 11.5% of gap episodes have a positive expected edge.
- **Realized profit is close to zero.** Holding every liquid gap to settlement earned +0.14¢ per contract, or −0.19¢ on pairs with identical payoffs. That is about $2,300 over 2024–2026 at the sizes the order books could absorb.
- **Hypothesis tests.**
  - H1 (gaps fall below costs): inconclusive under the pre-registered rule. 46% of gap-minutes are below cost, with a 95% CI of 42–51%.
  - H2 (gaps are larger where resolution can diverge): not supported under the pre-registered rule, though strong within elections and CPI.
  - H3 (gaps shrink over time and toward resolution): supported.

## Where everything is

| What | Where |
|---|---|
| Final paper | [docs/paper.md](docs/paper.md), rendered to [docs/paper.pdf](docs/paper.pdf) (21 pages) |
| Every table in the paper | [docs/results/final_tables.md](docs/results/final_tables.md); exploratory analyses in [docs/results/explore.md](docs/results/explore.md) |
| Figures | [docs/figures/](docs/figures/) |
| Slides (18) | [slides/deck.pdf](slides/deck.pdf), [slides/deck.html](slides/deck.html) (opens offline, with speaker notes), source in [slides/source/](slides/source/). Rebuild with `uv run python scripts/build_slides.py --pdf` |
| Milestone 1 write-ups | [progress_memo.md](docs/progress_memo.md), [hypotheses.md](docs/hypotheses.md) (pre-registration), [cost_model.md](docs/cost_model.md), [resolution_rubric.md](docs/resolution_rubric.md), [case_studies.md](docs/case_studies.md), [data_sources.md](docs/data_sources.md), [schema.md](docs/schema.md) |
| Supporting documents | [data_appendix.md](docs/data_appendix.md), [regulatory_timeline.md](docs/regulatory_timeline.md), [pair_audit.md](docs/pair_audit.md) |
| Matched pairs | [data/pairs.csv](data/pairs.csv) (636 pairs with labels, rubric flags and rationale); removals in [data/pair_exclusions.csv](data/pair_exclusions.csv) |
| Code | `src/kpgap/` (library), `scripts/` (one script per pipeline step), `tests/` |
| Large data (7.7 GB) | GitHub release `data-2026-11-16` on this repository: data lake, recorded order books, large result CSVs, pull checkpoints, logs. Restore with `scripts/restore_data.sh` |

### Google Docs and Drive (on Shaun's Google account; ask him for access)

| Document | Link |
|---|---|
| Milestone 2 paper, with a one-page plain-language tab | https://docs.google.com/document/d/11r6cdXlgJks3MoWSa9tm-muoDoJ3Ycvs1zkQy7oAZzY/edit |
| Milestone 2 one-page progress report | https://docs.google.com/document/d/1bYSJbsNGnlVybIeKp6yDAW39esWtk0njG34WTge1jE8/edit |
| Milestone 1 report (all Milestone 1 documents in one) | https://docs.google.com/document/d/1-0awItqPPW77qzsc5tv-Jruo2Bie2XbswH8ml7zNfuE/edit |
| Milestone 1 one-page progress report (Daniel's) | https://docs.google.com/document/d/1gcGJoLTmLx9N0PXpvKNnmqkW05h_JDT38X_XgvvfjoY/edit |
| Drive folder with every figure PNG | https://drive.google.com/drive/folders/1MxqgEfhHYvBXqo6mWkzDQKxiLtv92SbR |
| Live slide deck (a private Claude artifact) | https://claude.ai/artifact/5T1vWcUQXmEgjogka6WMtc. `slides/deck.pdf` is the same deck |

The Google Docs are copies of the repository's markdown, not synced with it. If a number in `docs/` changes, it has to be changed in the Doc too.

## Setting up

```bash
brew install uv gh zstd          # or your platform's equivalents
gh auth login
uv sync
scripts/restore_data.sh          # about 4.9 GB download; needed for anything beyond reading
uv run pytest -q                 # 17 tests
```

Each step can then be rebuilt from the restored data, for example `uv run python scripts/analysis.py` (Milestone 2 tables and figures) or `uv run python scripts/explore.py` (Section 7). `scripts/run_pipeline.sh` reruns everything from the public APIs. That takes hours, mostly the Kalshi pulls.

## Things only a person can sort out

1. **Access.** The Google Docs, the Drive folder and the slide artifact belong to Shaun's accounts, and the Milestone 1 one-pager belongs to Daniel. Ask them to share or transfer ownership. Add collaborators to this GitHub repository in its settings.
2. **Two figures in the Milestone 2 Doc are placeholders.**
   - The figures are 11 (`fig11_hour_of_week.png`) and 13 (`fig13_half_life.png`). Both are already uploaded to the Drive folder.
   - Each file's sharing must be set to "Anyone with the link can view" before Google Docs can embed it.
   - Then replace the `[Image to add: …]` line with the image: Insert → Image → Drive.
   - Every other figure is in place in both Docs.
3. **The order-book recorder is still running.**
   - It is a systemd service, `kpgap-recorder`, on Shaun's Oracle Cloud VM. That VM also runs Shaun's unrelated trading bot, so leave that bot alone.
   - Snapshots up to 16 November 2026 are in the data release.
   - Options: Shaun keeps it running and syncs it occasionally (`scripts/sync_orderbooks.sh user@host`), you deploy your own copy (`scripts/deploy_recorder.sh user@host`), or it is stopped.
   - If it keeps running, refresh its market list after each monthly CPI release: `uv run python scripts/match.py`, then `scripts/deploy_recorder.sh user@host --targets`. Polymarket lists next month's CPI markets only after the print.

## Optional extensions

None of these is needed for the results. Each would tighten a caveat in the paper's Limitations section.
- **Fee dates.** Find when Polymarket switched fees on for the 157 older markets. The start date is unpublished, so the post-March 2026 result is reported as two bounds.
- **Simultaneous books.** Snapshot both venues' books at the same moment, for example from their websocket feeds. Today they are fetched a few seconds apart, so the capacity numbers in Section 7.5 are upper bounds.
- **Out-of-sample filter test.** Test the "trade only positive expected edge" filter on order books recorded after 12 November. It was estimated on the same data it was tested on.
- **Settling pairs.** Update realized P&L and the resolution-risk haircut as the 32 still-open pairs settle. The haircut rests on 7 inconsistent resolutions.

## Team (Milestone 1 split)

- Daniel: data and infrastructure.
- Shaun: costs, risk and matching.
- Aum: backtest and analysis.
