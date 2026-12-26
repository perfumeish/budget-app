from dataclasses import dataclass
from datetime import date
from uuid import uuid4


def day(value: str) -> str:
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise ValueError("날짜 오류 → YYYY-MM-DD 형식의 실제 날짜를 입력하세요 (예: 2024-01-15).")


def month(value: str) -> str:
    try:
        day(value + "-01")
    except ValueError:
        raise ValueError("월 오류 → YYYY-MM 형식으로 입력하세요 (예: 2024-01).")
    return value


def positive(value: str | int) -> int:
    s = str(value)
    if not s.isascii() or not s.isdecimal() or int(s) <= 0:
        raise ValueError("금액·개수는 양수 정수로 입력하세요.")
    return int(s)


@dataclass(frozen=True)
class Transaction:
    id: str
    date: str
    type: str
    category: str
    amount: int
    memo: str = ""
    tags: str = ""

    def __post_init__(self) -> None:
        day(self.date)
        if self.type not in ("income", "expense"):
            raise ValueError("타입은 income 또는 expense를 입력하세요.")
        if not self.category.strip() or not self.id.strip():
            raise ValueError("카테고리와 id는 필수입니다.")
        if not isinstance(self.memo, str) or not isinstance(self.tags, str):
            raise ValueError("메모와 태그는 문자열이어야 합니다.")
        object.__setattr__(self, "amount", positive(self.amount))
        object.__setattr__(self, "tags", ",".join(
            t.strip() for t in self.tags.split(",") if t.strip()))


def new_id() -> str:
    return "TX-" + uuid4().hex
