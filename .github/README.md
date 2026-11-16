# Arbitrage or compensation? Price gaps between Kalshi and Polymarket

When Kalshi and Polymarket price the same event differently, can you buy on one, sell on the other and keep the difference? This repository holds the data pipeline, cost model, tests and write-up for that question. It covers 636 matched contract pairs on Fed decisions, CPI, US government shutdowns and US elections, 2024–2026.

**Answer: mostly no.**
- A typical gap is 3.9¢ per $1 contract. Capturing it costs about 5.4¢: spreads, fees, capital lock-up and the risk that the venues settle the event differently.
- Only 11.5% of gap episodes have a positive expected edge.
- Holding every liquid gap to settlement earned about $2,300 over two years.

**Start here**
- [docs/paper.pdf](../docs/paper.pdf): the final paper (21 pages).
- [slides/deck.pdf](../slides/deck.pdf): the 18-slide presentation.
- [HANDOFF.md](../HANDOFF.md): status, where everything is, and setup.
- [AGENTS.md](../AGENTS.md): working rules for AI agents (and a good map for people too).

**Quick start**

```bash
uv sync
scripts/restore_data.sh   # large data from the GitHub release (gh + zstd)
uv run pytest -q
```
