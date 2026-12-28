import json
import os
import tempfile
import zipfile
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator, TextIO

from .model import Transaction


@contextmanager
def atomic(path: Path) -> Iterator[TextIO]:
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                       dir=path.parent, delete=False)
    try:
        with temp:
            yield temp
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def write(path: Path, rows: Iterable[dict]) -> None:
    with atomic(path) as stream:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=stream)


def read(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("객체가 필요합니다.")
                yield row
            except ValueError as error:
                raise ValueError(f"{path} {number}행 손상: {error}. 백업을 확인하세요.")


class Repository:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.tx, self.categories, self.budgets, self.rules = self.paths = [
            root / f"{name}.jsonl" for name in
            ("transactions", "categories", "budgets", "recurring")]
        for path in self.paths:
            if not path.exists():
                path.touch()
        if not self.categories.stat().st_size:
            self.save_categories({"food", "transport", "rent", "etc", "salary"})

    def save_categories(self, names: set[str]) -> None:
        write(self.categories, ({"name": name} for name in sorted(names)))

    def transactions(self) -> Iterator[Transaction]:
        for number, row in enumerate(read(self.tx), 1):
            try:
                yield Transaction(**row)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"{self.tx} {number}행 손상: {error}. 백업을 확인하세요.") from None

    def save(self, rows: Iterable[Transaction]) -> None:
        write(self.tx, (asdict(t) for t in rows))

    def backup(self) -> Path:
        path = self.root / datetime.now().strftime("backup-%Y%m%d-%H%M%S-%f.zip")
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
            for source in self.paths:
                archive.write(source, source.name)
        return path


class LedgerBusy(Exception):
    """동일 장부에 이미 실행 중인 명령이 있다."""


@contextmanager
def ledger_lock(root: Path) -> Iterator[None]:
    """초기화부터 교체까지 한 프로세스만 장부에 접근하도록 직렬화한다."""
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".budget.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise LedgerBusy(f"장부 사용 중 ({lock})") from None
    try:
        yield
    finally:
        lock.rmdir()
