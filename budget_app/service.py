import calendar
import csv
import heapq
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import asdict, replace
from itertools import chain
from pathlib import Path
from typing import Iterable, Iterator

from .model import Transaction, new_id, positive
from .storage import Repository, atomic, read, write

FIELDS = ["date", "type", "category", "amount", "memo", "tags"]


def newest(rows: Iterable[Transaction], limit: int | None) -> Iterator[Transaction]:
    """Stream latest-first.

    A finite limit keeps only the best N rows on the heap, so `list -limit 20`
    uses O(limit) memory while reading the file once. Without a limit the
    result set is unbounded, so an anonymous temporary SQLite database keeps
    the sort off the Python heap and yields rows back in order.
    """
    if limit is not None:
        for _, t in heapq.nlargest(limit, enumerate(rows),
                                   key=lambda pair: (pair[1].date, pair[0])):
            yield t
        return
    # An unnamed temporary database keeps the sort off the Python heap.
    with closing(sqlite3.connect("")) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("CREATE TABLE results(id, d, kind, category, amount, memo, tags)")
        db.executemany("INSERT INTO results VALUES(?,?,?,?,?,?,?)",
                       ((t.id, t.date, t.type, t.category, str(t.amount), t.memo, t.tags)
                        for t in rows))
        for row in db.execute("SELECT * FROM results ORDER BY d DESC,rowid DESC"):
            yield Transaction(*row)


class BudgetService:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.names = {r["name"] for r in read(repo.categories)}

    def check(self, name: str) -> None:
        if name not in self.names:
            raise ValueError(f"미등록 카테고리 {name!r}. category add로 등록하세요.")

    def category(self, action: str, name: str) -> None:
        if action == "add":
            if not name or name in self.names:
                raise ValueError("비어 있거나 중복된 이름입니다. 새 이름을 입력하세요.")
            self.names.add(name)
        else:
            self.check(name)
            if any(t.category == name for t in self.repo.transactions()) or any(
                    r["category"] == name for r in read(self.repo.rules)):
                raise ValueError("사용 중인 카테고리입니다. 거래와 반복 규칙을 확인하세요.")
            if len(self.names) == 1:
                raise ValueError("마지막 카테고리입니다. 먼저 다른 항목을 추가하세요.")
            self.names.remove(name)
        self.repo.save_categories(self.names)

    def change(self, key: str, changes: dict | None) -> None:
        def revised() -> Iterator[Transaction]:
            found = False
            for t in self.repo.transactions():
                if t.id != key:
                    yield t
                    continue
                found = True
                if changes is not None:
                    updated = replace(t, **changes)
                    self.check(updated.category)
                    yield updated
            if not found:
                raise ValueError("없는 데이터입니다. list로 id를 확인하세요.")
        self.repo.save(revised())

    def search(self, start: str = "", end: str = "", month: str = "",
               category: str = "", kind: str = "", q: str = "",
               tag: str = "") -> Iterator[Transaction]:
        if category:
            self.check(category)
        for t in self.repo.transactions():
            if (t.date >= start and (not end or t.date <= end)
                    and t.date.startswith(month)
                    and (not category or category == t.category)
                    and (not kind or kind == t.type)
                    and q.casefold() in t.memo.casefold()
                    and (not tag or tag in t.tags.split(","))):
                yield t

    def budget(self, month: str, amount: int | None = None) -> int | None:
        values = {r["month"]: positive(r["amount"]) for r in read(self.repo.budgets)}
        if amount is not None:
            values[month] = amount
            write(self.repo.budgets, ({"month": m, "amount": a} for m, a in values.items()))
        return values.get(month)

    def summary(self, month: str, top: int) -> Iterator[str]:
        income = 0
        costs: Counter[str] = Counter()
        for t in self.search(month=month):
            if t.type == "income":
                income += t.amount
            else:
                costs[t.category] += t.amount
        spent = sum(costs.values())
        if not income and not spent:
            yield "데이터 없음"
        yield f"총 수입: {income}원\n총 지출: {spent}원\n잔액: {income-spent}원"
        budget = self.budget(month)
        if budget:
            yield f"예산: {budget}원 (사용률 {spent/budget:.1%})"
            if spent > budget:
                yield f"[경고] 예산 초과 {spent-budget}원"
        yield f"지출 TOP {top}"
        for n, (name, total) in enumerate(costs.most_common(top), 1):
            yield f"{n}) {name} {total}원"

    def export(self, path: Path, rows: Iterable[Transaction]) -> int:
        if path.resolve() in {p.resolve() for p in self.repo.paths}:
            raise ValueError("저장 파일 보호를 위해 다른 출력 경로를 지정하세요.")
        count = 0
        with atomic(path) as stream:
            writer = csv.DictWriter(stream, FIELDS, extrasaction="ignore")
            writer.writeheader()
            for count, t in enumerate(rows, 1):
                writer.writerow(asdict(t))
        return count

    def load(self, path: Path) -> int:
        count = 0
        def incoming() -> Iterator[Transaction]:
            nonlocal count
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                cols = reader.fieldnames or []
                if not set(FIELDS[:4]) <= set(cols) <= set(FIELDS) or len(set(cols)) != len(cols):
                    raise ValueError(f"CSV 헤더를 확인하세요: {','.join(FIELDS)}")
                for row in reader:
                    try:
                        if None in row or None in row.values():
                            raise ValueError("열 개수를 확인하세요.")
                        self.check(row["category"])
                        yield Transaction(id=new_id(), **row)
                        count += 1
                    except ValueError as error:
                        raise ValueError(f"CSV {reader.line_num}행: {error}")
        self.repo.save(chain(self.repo.transactions(), incoming()))
        return count

    def repeat(self, month: str) -> int:
        last = calendar.monthrange(*map(int, month.split("-")))[1]
        pending = {}
        for row in read(self.repo.rules):
            rule = Transaction(**row)
            if month < rule.date[:7]:
                continue
            self.check(rule.category)
            key = f"{rule.id}-{month}"
            day = min(last, int(rule.date[-2:]))
            pending[key] = replace(rule, id=key, date=f"{month}-{day:02}")
        def merged() -> Iterator[Transaction]:
            for t in self.repo.transactions():
                pending.pop(t.id, None)
                yield t
            yield from pending.values()
        self.repo.save(merged())
        return len(pending)
