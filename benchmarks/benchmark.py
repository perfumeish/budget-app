"""Repeatable large-ledger benchmark for the console budget app.

Usage (from the repository root):
    python benchmarks/benchmark.py
    python benchmarks/benchmark.py --rows 200000 --limit 20 --json
"""

from __future__ import annotations

import argparse
import gc
import json
import platform
import sys
import tempfile
import time
import tracemalloc
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterator, TypeVar

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from budget_app.model import Transaction  # noqa: E402
from budget_app.service import BudgetService, newest  # noqa: E402
from budget_app.storage import Repository  # noqa: E402

T = TypeVar("T")
CATEGORIES = ("food", "transport", "rent", "etc")


def synthetic_rows(count: int) -> Iterator[Transaction]:
    """Deterministic data spread across 2023-2024."""
    start = date(2023, 1, 1)
    for n in range(count):
        current = start + timedelta(days=n % 730)
        income = n % 10 == 0
        category = "salary" if income else CATEGORIES[n % len(CATEGORIES)]
        kind = "income" if income else "expense"
        memo = "meal lunch" if (not income and n % 4 == 0) else f"entry {n}"
        tags = "meal,work" if (not income and n % 3 == 0) else "daily"
        yield Transaction(f"TX-{n:07d}", current.isoformat(), kind, category,
                          (n % 97 + 1) * 100, memo, tags)


def elapsed(fn: Callable[[], T]) -> tuple[T, float]:
    gc.collect()
    start = time.perf_counter()
    result = fn()
    seconds = time.perf_counter() - start
    return result, seconds


def peak_bytes(fn: Callable[[], T]) -> int:
    gc.collect()
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak


def measure(fn: Callable[[], T]) -> tuple[T, float, int]:
    result, seconds = elapsed(fn)
    peak = peak_bytes(fn)
    return result, seconds, peak


def build_ledger(count: int) -> tuple[tempfile.TemporaryDirectory, Repository]:
    temp = tempfile.TemporaryDirectory()
    repo = Repository(Path(temp.name))
    repo.save(synthetic_rows(count))
    return temp, repo


def run(rows: int, limit: int) -> list[dict[str, object]]:
    temp, repo = build_ledger(rows)
    try:
        service = BudgetService(repo)
        start, end = "2024-01-01", "2024-01-31"
        scenarios: list[tuple[str, Callable[[], object]]] = [
            ("stream_scan (transactions only)",
             lambda: sum(1 for _ in repo.transactions())),
            ("materialize (list of all transactions)",
             lambda: len(list(repo.transactions()))),
            (f"newest(limit={limit})",
             lambda: sum(1 for _ in newest(repo.transactions(), limit))),
            (f"newest(all) via temp SQLite",
             lambda: sum(1 for _ in newest(repo.transactions(), None))),
            (f"search+newest(limit={limit})",
             lambda: sum(1 for _ in newest(
                 service.search(start, end, category="food", kind="expense"),
                 limit))),
            ("search_all (streaming scan)",
             lambda: sum(1 for _ in service.search(
                 start, end, category="food", kind="expense"))),
            ("summary(2024-01, top=3)",
             lambda: len(list(service.summary("2024-01", 3)))),
        ]
        results = []
        for name, fn in scenarios:
            value, seconds, peak = measure(fn)
            results.append({
                "scenario": name,
                "result": value,
                "seconds": round(seconds, 4),
                "peak_mib": round(peak / (1024 * 1024), 3),
            })
        return results
    finally:
        temp.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    if args.rows <= 0 or args.limit <= 0:
        parser.error("--rows and --limit must be positive integers.")

    results = run(args.rows, args.limit)
    if args.as_json:
        print(json.dumps({
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "rows": args.rows,
                "limit": args.limit,
            },
            "results": results,
        }, ensure_ascii=False, indent=2))
        return

    print(f"Python {platform.python_version()} | rows={args.rows} | limit={args.limit}")
    print(f"{'scenario':<42} {'result':>8} {'seconds':>9} {'peak MiB':>10}")
    print("-" * 73)
    for row in results:
        print(f"{row['scenario']:<42} {row['result']:>8} "
              f"{row['seconds']:>9.4f} {row['peak_mib']:>10.3f}")


if __name__ == "__main__":
    main()
