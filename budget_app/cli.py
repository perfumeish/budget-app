import argparse
import sys
from dataclasses import asdict
from functools import wraps
from itertools import chain
from pathlib import Path
from typing import Callable, Iterable
from unicodedata import east_asian_width

from .model import Transaction, day, month, new_id, positive
from .service import BudgetService, FIELDS, newest
from .storage import Repository, read, write


def guarded(fn: Callable[[], None]) -> Callable[[], int]:
    @wraps(fn)
    def run() -> int:
        try:
            fn()
            return 0
        except (EOFError, KeyboardInterrupt):
            print("[오류] 입력 중단. 명령을 다시 실행하세요.", file=sys.stderr)
        except Exception as error:
            print(f"[오류] {error}\n[힌트] -help로 입력 형식과 파일 경로·권한을 확인하세요.",
                  file=sys.stderr)
        return 1
    return run


class Parser(argparse.ArgumentParser):
    def __init__(self, **kwargs):
        super().__init__(allow_abbrev=False, add_help=False, **kwargs)
        self.add_argument("-h", "-help", "--help", action="help", help="사용법")
        self.option("data-dir", default=argparse.SUPPRESS, help="저장 폴더 (기본 ./data)")

    def option(self, name: str, **kwargs) -> None:
        self.add_argument("-" + name, "--" + name, **kwargs)

    def error(self, message: str) -> None:
        raise ValueError(message)


def parser() -> Parser:
    root = Parser(prog="python -m budget_app", description="콘솔 가계부")
    commands = root.add_subparsers(dest="cmd", required=True)
    for cmd, label in zip(
        "add list search summary update delete category budget import export backup recurring".split(),
        "대화형등록 최신거래 조건검색 월별요약 옵션수정 거래삭제 카테고리 월예산 CSV가져오기 CSV내보내기 ZIP백업 반복거래".split()
    ):
        p = commands.add_parser(cmd, help=label, description=label)
        if cmd in ("category", "budget", "recurring"):
            sub = p.add_subparsers(dest="action", required=True)
            if cmd == "category":
                sub.add_parser("list")
                for action in ("add", "remove"):
                    item = sub.add_parser(action)
                    item.add_argument("name", nargs="?")
                    item.option("name", dest="named")
            elif cmd == "budget":
                for action in ("set", "get", "show"):
                    item = sub.add_parser(action)
                    item.option("month", required=True)
                    if action == "set":
                        item.option("amount", required=True)
            else:
                sub.add_parser("add", description="시작 월부터 같은 일자를 매월 사용")
                sub.add_parser("generate").option("month", required=True)
        if cmd in ("list", "search"):
            p.option("limit", default=20 if cmd == "list" else None)
        if cmd in ("search", "export"):
            p.option("from", dest="start", default="")
            p.option("to", dest="end", default="")
        if cmd == "search":
            for name in ("category", "type", "q", "tag"):
                p.option(name, default="")
        if cmd == "summary":
            p.option("month", required=True)
            p.option("top", default=3)
        if cmd in ("delete", "update"):
            p.option("id", required=True)
        if cmd == "update":
            for field in FIELDS:
                p.option(field)
        if cmd == "export":
            p.description = "월(-month) 또는 기간(-from, -to) 필수"
            p.option("month", default="")
            p.option("out", required=True)
        if cmd == "import":
            p.option("from", dest="source", required=True)
    return root


def prompt(service: BudgetService) -> Transaction:
    date = day(input("날짜(YYYY-MM-DD): ").strip())
    kind = input("타입(income/expense): ").strip()
    if kind not in ("income", "expense"):
        raise ValueError("타입 오류. income 또는 expense를 입력하세요.")
    category = input("카테고리: ").strip()
    service.check(category)
    amount = positive(input("금액(양수): ").strip())
    return Transaction(new_id(), date, kind, category, amount,
                       input("메모(선택): "), input("태그(쉼표 구분): "))


def table(rows: Iterable[Transaction]) -> None:
    found = False
    for t in rows:
        found = True
        width = sum(2 if east_asian_width(c) in "WF" else 1 for c in t.category)
        name = t.category + " " * max(0, 14-width)
        memo = " ".join(t.memo.splitlines())
        print(f"{t.id} | {t.date} | {t.type:7} | {name} | {t.amount:10} | {memo} | {t.tags}")
    if not found:
        print("데이터 없음")


@guarded
def main() -> None:
    a = parser().parse_args()
    repo = Repository(Path(getattr(a, "data_dir", "data")))
    service = BudgetService(repo)
    cmd = a.cmd
    if hasattr(a, "month") and (cmd != "export" or a.month):
        month(a.month)
    if cmd in ("search", "export"):
        if a.start:
            day(a.start)
        if a.end:
            day(a.end)
        if a.start and a.end and a.start > a.end:
            raise ValueError("시작일은 종료일 이하여야 합니다.")
    if cmd == "add":
        t = prompt(service)
        repo.save(chain(repo.transactions(), [t]))
        print(f"[저장 완료] id={t.id}")
    elif cmd == "category":
        if a.action == "list":
            for name in sorted(service.names):
                print("-", name)
        else:
            name = (a.named or a.name or input("카테고리명: ")).strip()
            service.category(a.action, name)
            print(f"[{'삭제' if a.action == 'remove' else '저장'} 완료] category={name}")
    elif cmd in ("list", "search"):
        rows = repo.transactions()
        if cmd == "search":
            if a.type and a.type not in ("income", "expense"):
                raise ValueError("타입은 income 또는 expense입니다.")
            rows = service.search(a.start, a.end, category=a.category, kind=a.type,
                                  q=a.q, tag=a.tag)
        table(newest(rows, positive(a.limit) if a.limit is not None else None))
    elif cmd in ("update", "delete"):
        changes = None
        if cmd == "update":
            changes = {k: vars(a)[k] for k in FIELDS if vars(a)[k] is not None}
            if not changes:
                raise ValueError("수정할 필드를 지정하세요.")
        service.change(a.id, changes)
        print(f"[{'수정' if changes else '삭제'} 완료] id={a.id}")
    elif cmd == "summary":
        print(*service.summary(a.month, positive(a.top)), sep="\n")
    elif cmd == "budget":
        amount = service.budget(a.month, positive(a.amount) if a.action == "set" else None)
        print("[저장 완료]" if a.action == "set" else "", a.month, "예산",
              f"{amount}원" if amount else "미설정")
    elif cmd == "export":
        if not a.month and not (a.start and a.end):
            raise ValueError("-month 또는 -from과 -to를 함께 지정하세요.")
        count = service.export(Path(a.out), service.search(a.start, a.end, a.month))
        print(f"[완료] {a.out} ({count} records)")
    elif cmd == "import":
        print(f"[완료] imported={service.load(Path(a.source))}, skipped=0")
    elif cmd == "backup":
        print("[백업 완료]", repo.backup())
    elif cmd == "recurring":
        if a.action == "add":
            t = prompt(service)
            write(repo.rules, chain(read(repo.rules), [asdict(t)]))
            print("[규칙 저장 완료]", t.id)
        else:
            print("생성 건수:", service.repeat(a.month))
