# Handover: Kalshi vs Polymarket price gaps

Status on 16 November 2026: **the project is finished.**
- The final results, the Milestone 2 paper, the slide deck and the one-page progress report are done.
- The last planned check, a hand audit of 10% of the matched pairs, found no errors.
- The three extensions that the Milestone 2 one-pager listed as next steps were also done on 16 November (see [What changed on 16 November](#what-changed-on-16-november)).

Nothing more is required.

## The answer

When Kalshi and Polymarket price the same event differently, the gap is mostly payment for costs and risk, not arbitrage.
- **Gap versus cost.** A typical gap at entry is 3.9¢ per $1 contract. Capturing it costs about 5.4¢:
  - spreads 1.9¢
  - fees 1.4¢
  - capital lock-up 0.7¢
  - resolution risk 1.3¢
  - latency 0.06¢
- **Few gaps pay.** Only 11.7% of gap episodes have a positive expected edge.
- **Realized profit is close to zero.** Holding every liquid gap to settlement earned +0.18¢ per contract, or −0.16¢ on pairs with identical payoffs. That is about $2,400 over 2024–2026 at the sizes the order books could absorb.
- **Hypothesis tests.**
  - H1 (gaps fall below costs): narrowly rejected under the pre-registered rule. Its cost counts only fees and lock-up. On that measure, 45% of gap-minutes are below cost (95% CI 41.4–49.6%). Pricing resolution risk reverses this: see the 11.7% above.
  - H2 (gaps are larger where resolution can diverge): not supported under the pre-registered rule, though strong within elections and CPI.
  - H3 (gaps shrink over time and toward resolution): supported.

## Where everything is

| What | Where |
|---|---|
| Final paper | [docs/paper.md](docs/paper.md), rendered to [docs/paper.pdf](docs/paper.pdf) (22 pages, revised 16 November) |
| Every table in the paper | [docs/results/final_tables.md](docs/results/final_tables.md); exploratory analyses in [docs/results/explore.md](docs/results/explore.md) |
| Figures | [docs/figures/](docs/figures/) |
| Slides (18) | [slides/deck.pdf](slides/deck.pdf), [slides/deck.html](slides/deck.html) (opens offline, with speaker notes), source in [slides/source/](slides/source/). Rebuild with `uv run python scripts/build_slides.py --pdf` |
| Milestone 1 write-ups | [progress_memo.md](docs/progress_memo.md), [hypotheses.md](docs/hypotheses.md) (pre-registration), [cost_model.md](docs/cost_model.md), [resolution_rubric.md](docs/resolution_rubric.md), [case_studies.md](docs/case_studies.md), [data_sources.md](docs/data_sources.md), [schema.md](docs/schema.md) |
| Supporting documents | [data_appendix.md](docs/data_appendix.md), [regulatory_timeline.md](docs/regulatory_timeline.md), [pair_audit.md](docs/pair_audit.md), [data/pm_fee_dates.csv](data/pm_fee_dates.csv) (when each older Polymarket market started paying fees) |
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

The Google Docs are copies of the repository's markdown, not synced with it. **They still show the 12 November numbers.** The repository (`docs/paper.md`, `slides/`) and the live slide deck have the 16 November revision. Bringing the Docs up to date is the first item below.

## Setting up

```bash
brew install uv gh zstd          # or your platform's equivalents
gh auth login
uv sync
scripts/restore_data.sh          # about 4.9 GB download; needed for anything beyond reading
uv run pytest -q                 # 18 tests
```

Each step can then be rebuilt from the restored data, for example `uv run python scripts/analysis.py` (Milestone 2 tables and figures) or `uv run python scripts/explore.py` (Section 7). `scripts/run_pipeline.sh` reruns everything from the public APIs. That takes hours, mostly the Kalshi pulls.

## Things only a person can sort out

1. **Access.** The Google Docs, the Drive folder and the slide artifact belong to Shaun's accounts, and the Milestone 1 one-pager belongs to Daniel. Ask them to share or transfer ownership. On GitHub, Daniel (`danieleafa`) was invited with write access on 16 November. Add other collaborators in the repository's settings.
2. **Bring the Milestone 2 Google Docs up to date with the 16 November revision.**
   - **Paper tab text.** Copy the changed numbers from `docs/paper.md`. These are the abstract, introduction, Sections 2, 5, 6.1, 6.2, 6.6, 7.5, 7.6, 8, 9 and 10, and Tables 1–4. `git diff c5440cf -- docs/paper.md` shows every change.
   - **Plain-language tab.** Change "$2,300" to "$2,400". "a seventh of a cent" becomes "about a fifth of a cent". "turned that tiny edge into a small loss, or at best zero" becomes "turned that tiny edge into a small loss".
   - **One-pager.** Aum's row and the approach bullet should read "H1 narrowly rejected (45% of gap-minutes below cost, CI 41–50%)" and "11.7%". Every Next-steps item is now done.
   - **Figures.**
     - Figures 11 and 13 are placeholders. The files `fig11_hour_of_week.png` and `fig13_half_life.png` are in the Drive folder.
     - Six figures were regenerated (6, 7, 9, 10, 15 and 16). Their new versions are in the Drive folder as `*_v2.png`.
     - Set each of these files to "Anyone with the link can view", then put it into the Doc (Insert → Image → Drive, or right-click the old image → Replace image). Automated sharing was blocked by permissions, so a person has to do this step.
3. **The order-book recorder is still running.**
   - It is a systemd service, `kpgap-recorder`, on Shaun's Oracle Cloud VM. That VM also runs Shaun's unrelated trading bot, so leave that bot alone.
   - Since 16 November it fetches both venues at once (about 0.1 s apart) and stores each venue's response time in `fetched_at`.
   - Snapshots up to 16 November 2026 are in the data release.
   - Options: Shaun keeps it running and syncs it occasionally (`scripts/sync_orderbooks.sh user@host`), you deploy your own copy (`scripts/deploy_recorder.sh user@host`), or it is stopped.
   - If it keeps running, refresh its market list after each monthly CPI release: `uv run python scripts/match.py`, then `scripts/deploy_recorder.sh user@host --targets`. Polymarket lists next month's CPI markets only after the print.

## What changed on 16 November

The Milestone 2 one-pager's next steps, all done:

- **Hand audit.** 64 of 64 sampled pairs are matched correctly ([docs/pair_audit.md](docs/pair_audit.md)).
- **Polymarket fee dates.**
  - Polymarket never published when its older markets started paying fees. Each fill's on-chain receipt records the fee paid, so `scripts/fee_dates.py` binary-searches each market's fills to find the switch-on.
  - All 142 markets that could be dated started paying at the exchange upgrade on 28 April 2026. Another 15 sports-fee markets paid from their first fill.
  - The engine now uses these dates; it previously assumed 30 March. That moved the headline numbers slightly. It also moved H1 from "inconclusive" to "narrowly rejected", because the CI's upper bound fell from 50.5% to 49.6%. The paper reports both versions.
- **Simultaneous books.**
  - In the old data, at least 97% of profitable order-book crosses are still there in the next snapshot, 45 s later. The few-second fetch offset is not driving them.
  - The recorder now fetches both venues at once.
- **Out-of-sample filter.**
  - With inputs known at the time, the "trade only positive expected edge" filter agrees with the in-sample version on 92% of decisions. From December 2024 it earns $1,089, against $1,596 in-sample, so most of its value survives.
  - Order books after 12 November look the same as before.

## Possible further work

- **Settling pairs.** Update realized P&L and the resolution-risk haircut as the 32 still-open pairs settle. The haircut rests on 7 inconsistent resolutions.

## Team (Milestone 1 split)

- Daniel: data and infrastructure.
- Shaun: costs, risk and matching.
- Aum: backtest and analysis.
