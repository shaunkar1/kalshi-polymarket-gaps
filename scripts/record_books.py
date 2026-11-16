"""Background recorder: snapshot order books of open matched markets on both venues.

    nohup .venv/bin/python scripts/record_books.py >> logs/record_books.log 2>&1 &
    kill "$(cat logs/record_books.pid)"        # stop (flushes buffered rows first)

Targets come from data/recorder_targets.csv (written by scripts/match.py) and are re-read every
10 minutes. Snapshots go to data/orderbooks/<venue>/<YYYY-MM-DD>/<HHMM>.parquet, one file per
flush (every 10 cycles), top `--depth` levels per side.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import signal
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from kpgap import books, schema
from kpgap.kalshi import Kalshi
from kpgap.polymarket import Polymarket

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ROOT / "data" / "recorder_targets.csv"
OUT = ROOT / "data" / "orderbooks"
PID_FILE = ROOT / "logs" / "record_books.pid"


def load_targets() -> tuple[list[str], dict[str, str]]:
    kalshi, pm = [], {}
    if TARGETS.exists():
        with TARGETS.open() as f:
            for row in csv.DictReader(f):
                if row["venue"] == "kalshi":
                    kalshi.append(row["market_id"])
                elif row["venue"] == "polymarket" and row["yes_token_id"]:
                    pm[row["yes_token_id"]] = row["market_id"]
    return sorted(set(kalshi)), pm


def flush(buffer: dict[str, list[dict]]) -> None:
    now = datetime.now(timezone.utc)
    for venue, rows in buffer.items():
        if rows:
            path = OUT / venue / now.strftime("%Y-%m-%d") / f"{now.strftime('%H%M%S')}.parquet"
            schema.write(schema.frame(rows, schema.ORDERBOOKS), path, schema.ORDERBOOKS)
        rows.clear()


def log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=float, default=45.0, help="seconds between snapshots")
    parser.add_argument("--depth", type=int, default=10, help="levels kept per side")
    parser.add_argument("--flush-every", type=int, default=10, help="cycles per parquet file")
    args = parser.parse_args()

    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    k, pm = Kalshi(min_interval=0.2), Polymarket(min_interval=0.2)
    for client in (k.http, pm.clob):  # fail fast so one hung request can't stall the snapshot loop
        client.timeout, client.max_retries = 15.0, 3
    buffer: dict[str, list[dict]] = {"kalshi": [], "polymarket": []}
    pool = ThreadPoolExecutor(max_workers=2)

    def stop(*_):
        flush(buffer)
        log("stopped")
        PID_FILE.unlink(missing_ok=True)
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    kalshi_tickers, pm_tokens, loaded_at, cycle = [], {}, 0.0, 0
    while True:
        started = time.monotonic()
        if started - loaded_at > 600:
            kalshi_tickers, pm_tokens = load_targets()
            loaded_at = started
            log(f"targets: {len(kalshi_tickers)} kalshi, {len(pm_tokens)} polymarket")
        ts = datetime.now(timezone.utc)
        # Fetch both venues at once, so a pair's two books are as close in time as the APIs allow.
        futures = {
            "kalshi": pool.submit(books.kalshi_rows, k, kalshi_tickers, ts, args.depth),
            "polymarket": pool.submit(books.polymarket_rows, pm, pm_tokens, ts, args.depth),
        }
        for venue, future in futures.items():
            try:
                buffer[venue] += future.result()
            except Exception as err:  # keep recording the other venue / next cycle
                log(f"{venue} snapshot failed: {type(err).__name__}: {str(err)[:200]}")
        cycle += 1
        if cycle % args.flush_every == 0:
            sizes = {v: len(r) for v, r in buffer.items()}
            flush(buffer)
            log(f"cycle {cycle}: flushed {sizes}")
        time.sleep(max(0.0, args.interval + random.uniform(-5, 5) - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
