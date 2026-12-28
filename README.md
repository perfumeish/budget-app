# 콘솔 가계부 (Budget App)

Python 3.10 이상과 **표준 라이브러리만** 사용해 만든 파일 기반 가계부 콘솔 프로그램입니다. 거래 추가·조회·검색·수정·삭제, 월별 요약, 예산, 카테고리 관리, CSV 가져오기/내보내기, 반복 거래, ZIP 백업까지 하나의 작은 서비스처럼 동작합니다.

**한 줄 요약:** 내부 영구 저장은 JSONL(`data/` 아래 4개 파일), 외부 교환은 CSV를 사용합니다. 모든 명령은 `python -m budget_app <command> [options]`로 실행하며, 오류는 스택트레이스 대신 `[오류]`/`[힌트]`와 종료 코드로 알립니다.

- [AI 사전평가 보완 내역](#15-ai-사전평가-보완-내역) — 네이토 사전평가 16개 항목의 부족한 점과 반영 위치
- [전체 피드백 원문](docs/naito-pre-eval.md)

---

## 목차

1. [요구사항 대응표](#1-요구사항-대응표)
2. [빠른 시작](#2-빠른-시작)
3. [프로젝트 구조와 모듈 한 줄 요약](#3-프로젝트-구조와-모듈-한-줄-요약)
4. [명령어 레퍼런스](#4-명령어-레퍼런스)
5. [실행 예시와 실제 출력](#5-실행-예시와-실제-출력)
6. [재시작 후 데이터 유지 확인](#6-재시작-후-데이터-유지-확인)
7. [저장 파일과 CSV 규격](#7-저장-파일과-csv-규격)
8. [오류 처리와 종료 코드](#8-오류-처리와-종료-코드)
9. [아키텍처와 클래스 책임](#9-아키텍처와-클래스-책임)
10. [안전성: 원자적 교체, 잠금, 백업·복구](#10-안전성-원자적-교체-잠금-백업복구)
11. [스트리밍, 성능 벤치마크, 개선 우선순위](#11-스트리밍-성능-벤치마크-개선-우선순위)
12. [데코레이터 적용 범위](#12-데코레이터-적용-범위)
13. [타입 힌트와 정적 검사](#13-타입-힌트와-정적-검사)
14. [테스트](#14-테스트)
15. [AI 사전평가 보완 내역](#15-ai-사전평가-보완-내역)
16. [알려진 한계와 설계 선택](#16-알려진-한계와-설계-선택)

---

## 1. 요구사항 대응표

| 요구사항 | 구현 | 확인 방법 |
|---|---|---|
| `add` 거래 추가 | 대화형 입력(날짜, 타입, 카테고리, 금액, 메모, 태그), 검증 후 `TX-…` id 출력 | `test_crud`, `test_validation` |
| `list` 목록 조회 | 최신순(날짜 내림차순, 같은 날짜는 나중 등록 우선), `-limit` 기본 20, 제너레이터 스트리밍 | `test_search`, `test_newest_limit_matches_full_order` |
| `search` 조건 검색 | `-from`, `-to`, `-category`, `-type`, `-q`, `-tag`, 최신순 | `test_search` |
| `summary` 월별 요약 | `-month YYYY-MM`, `-top N`(기본 3), 총수입/총지출/잔액, 지출 TOP N, 예산 사용률·초과 경고 | `test_summary` |
| `budget` 예산 | `budget set/get/show -month YYYY-MM [-amount 금액]`, `budgets.jsonl` 영구 저장 | `test_restart_persistence_and_budget_flow` |
| `category` 관리 | `category add/list/remove`, 사용 중·마지막 카테고리 삭제 차단 | `test_category`, `test_category_in_use_is_blocked` |
| `update` 수정 | **옵션 전용으로 고정**: `update -id <id> [-date …] [-type …] [-category …] [-amount …] [-memo …] [-tags …]` | `test_crud` |
| `delete` 삭제 | `delete -id <id>`, 없는 id 처리, 임시 파일 후 원자적 교체 | `test_crud`, `test_codes_and_logs` |
| `import` 가져오기 | `import -from <csv>`, UTF-8 헤더 필수, 실패 시 전체 롤백 | `test_csv`, `test_csv_schema_rules` |
| `export` 내보내기 | `export -out <csv> -month YYYY-MM` 또는 `-from/--to`, 처리 건수 출력 | `test_csv` |
| 영구 저장 3개 이상 파일 | `transactions`, `categories`, `budgets`, `recurring` JSONL 4개 | `test_restart_persistence_and_budget_flow` |
| 제너레이터 스트리밍 | `Repository.transactions`, `BudgetService.search`, `summary`, `import`가 `yield` 기반 | `benchmarks/benchmark.py` |
| 데코레이터 | `@guarded`(예외→안내+종료 코드), `@timed`(실행 시간 로그) | `test_codes_and_logs`, `test_unexpected_error_code_and_direct_guarded` |
| 타입 힌트 | 공개 함수·데이터 구조에 적용 (`Transaction`, `BudgetService`, `Repository` 등) | 13절 참고 |
| 표준 라이브러리만 | `argparse`, `csv`, `heapq`, `sqlite3`, `zipfile`, `dataclasses`, `typing` 등만 사용 | `import` 검사 불필요 |
| 모듈 3개 이상 | `budget_app` 아래 5개 모듈 + `benchmarks/`, `test_budget.py` | 3절 참고 |
| README 필수 항목 | 실행 방법, 저장 위치/형식, 명령 예시, CSV 스키마 | 이 문서 |
| 보너스: 백업 | `backup` → 타임스탬프 ZIP | `test_recurring_backup`, `test_restore_after_delete` |
| 보너스: 반복 거래 | `recurring add/generate -month YYYY-MM` | `test_recurring_backup` |
| 보너스: 표 정렬 | 외부 라이브러리 없이 `unicodedata.east_asian_width`로 한글 폭 보정 | `list` 출력 |
| 보너스: 저장 원자성 | 같은 폴더 임시 파일 → `flush`/`fsync` → `os.replace`, 폴더 잠금 | `test_concurrent_change`, `test_corruption` |

---

## 2. 빠른 시작

### 2.1 환경

- Python 3.10 이상 (로컬 측정 환경: Python 3.15.2, Windows)
- 외부 패키지 설치 불필요 — 표준 라이브러리만 사용합니다.
- `budget_app` 폴더와 `README.md`가 함께 보이는 위치에서 실행합니다. 환경에 따라 `python` 대신 `python3`을 사용합니다.

### 2.2 예제 데이터로 5분 만에 확인하기

새 폴더에서 아래 명령을 순서대로 실행합니다. `import`는 매번 새 거래를 추가하므로 예제는 한 번만 가져오세요.

```sh
python -m budget_app -help
python -m budget_app import -from sample.csv
python -m budget_app budget set -month 2024-01 -amount 200000
python -m budget_app summary -month 2024-01 -top 3
python -m budget_app list -limit 3
```

실제 출력(발췌):

```text
$ python -m budget_app import -from sample.csv
[완료] imported=4, skipped=0

$ python -m budget_app summary -month 2024-01 -top 3
총 수입: 3000000원
총 지출: 215000원
잔액: 2785000원
예산: 200000원 (사용률 107.5%)
[경고] 예산 초과 15000원
지출 TOP 3
1) rent 180000원
2) transport 20000원
3) food 15000원

$ python -m budget_app list -limit 3
TX-… | 2024-01-15 | expense | food           |      15000 | 점심, 커피 | meal,work
TX-… | 2024-01-14 | expense | transport      |      20000 | 교통카드 | 
TX-… | 2024-01-12 | expense | rent           |     180000 | 월세 | monthly
```

- 총 지출 215000원 ÷ 예산 200000원 = 107.5%, 15000원 초과 경고가 출력됩니다.
- 지출 순위는 `rent`, `transport`, `food` 순입니다.
- 실제 거래 id는 `TX-` 뒤 32자리 UUID hex이며 예시에서는 생략했습니다.

### 2.3 저장 위치 바꾸기

기본 저장 위치는 실행 위치 기준 `./data`입니다. 다른 장부를 쓰려면 `-data-dir`를 지정하고, 그 장부의 모든 명령에 **같은 경로**를 매번 지정하세요.

```sh
python -m budget_app -data-dir ./personal add
python -m budget_app -data-dir ./personal list
```

`-help`, `-month`, `-limit`처럼 옵션은 짧은 `-` 표기를 기본으로 하며 긴 `--` 표기도 함께 지원합니다(`-help`/`--help`, `-month`/`--month` 등). 모든 명령과 하위 명령은 `-h`, `-help`, `--help`로 사용법을 출력합니다.

---

## 3. 프로젝트 구조와 모듈 한 줄 요약

```text
mission-2-1/
├── budget_app/
│   ├── __init__.py
│   ├── __main__.py      # python -m budget_app 진입점
│   ├── cli.py           # Parser, main, execute, dispatch, prompt, table, 데코레이터
│   ├── model.py         # Transaction, day, month, positive, new_id 검증
│   ├── service.py       # BudgetService, newest — 업무 규칙과 집계
│   └── storage.py       # Repository, atomic, read/write, ledger_lock, backup
├── benchmarks/
│   └── benchmark.py     # 대용량 검색·정렬·메모리 벤치마크 (표준 라이브러리)
├── docs/
│   └── naito-pre-eval.md # 네이토 사전평가 전체 피드백 (2026-12-26)
├── test_budget.py       # unittest 16개 (CLI 서브프로세스 + 라이브러리 검증)
├── sample.csv           # 예제 CSV (헤더 + 4건)
├── README.md
└── .gitignore           # __pycache__/, *.pyc, data/, *.zip
```

| 모듈 | 한 줄 역할 | 주요 책임 |
|---|---|---|
| `__main__.py` | 패키지 실행 진입점 | `cli.main()`을 호출하고 반환값을 종료 코드로 사용 |
| `cli.py` | 명령줄 경계 | 옵션 파싱, 대화형 입력, 출력 포맷, 예외→종료 코드, 시간 로그 |
| `model.py` | 도메인 값 검증 | 날짜(`YYYY-MM-DD`), 월(`YYYY-MM`), 양수 정수, `Transaction` 불변 dataclass |
| `service.py` | 업무 규칙 | 카테고리 참조 검사, 검색, 최신순 정렬(`newest`), 요약·예산, CSV 변환·반복 생성 |
| `storage.py` | 파일 I/O | JSONL 읽기/쓰기, 원자적 교체, 잠금(`.budget.lock`), ZIP 백업 |

---

## 4. 명령어 레퍼런스

모든 명령은 `python -m budget_app` 뒤에 붙여 실행합니다.

| 명령 | 주요 옵션 | 기본값·동작 |
|---|---|---|
| `add` | 없음(대화형) | 날짜(예: `2024-01-15`), 타입(`income`/`expense`), 등록된 카테고리, 양수 금액, 메모(엔터=빈 값), 태그(쉼표 구분)를 순서대로 입력. 저장 후 `[저장 완료] id=…` |
| `list` | `-limit N` | 기본 20. 최신순, 같은 날짜는 나중에 등록한 거래가 먼저 |
| `search` | `-from`, `-to`, `-category`, `-type`, `-q`, `-tag`, `-limit N` | 모든 조건 선택·동시 적용. `-limit` 기본값 없음(전체). 날짜 양 끝 포함, 메모는 대소문자 무시 부분 일치, 태그는 개별 값 완전 일치 |
| `summary` | `-month YYYY-MM`(필수), `-top N` | 기본 3. 총수입/총지출/잔액, 예산 사용률·초과 경고, 지출 카테고리 TOP N. 데이터 없는 달은 `데이터 없음` 문구 포함 |
| `budget set` | `-month YYYY-MM -amount 금액` | 같은 월 예산은 교체 저장 |
| `budget get` / `budget show` | `-month YYYY-MM` | 예산 미설정 시 `미설정` 출력 |
| `category add` | `[이름]` 또는 `-name 이름` 또는 생략(대화형) | 빈 이름·중복 거절 |
| `category list` | 없음 | 정렬된 목록 출력 |
| `category remove` | `[이름]` 또는 `-name 이름` 또는 생략(대화형) | 사용 중(거래 또는 반복 규칙 참조), 미등록, 마지막 카테고리는 거절 |
| `update` | `-id ID`(필수) + 바꿀 필드 `-date -type -category -amount -memo -tags` 중 1개 이상 | **옵션 전용**. 지정한 필드만 변경. `-memo ""`, `-tags ""`로 비우기 가능 |
| `delete` | `-id ID`(필수) | 즉시 삭제, 없는 id는 오류 |
| `import` | `-from CSV경로`(필수) | UTF-8(BOM 허용), 헤더 필수. 실패 시 전체 취소 |
| `export` | `-out CSV경로`(필수), `-month YYYY-MM` 또는 `-from YYYY-MM-DD -to YYYY-MM-DD` | 조건 필수. 둘 다 주면 교집합. 기존 출력 파일은 교체 |
| `backup` | 없음 | `data/backup-YYYYMMDD-HHMMSS-마이크로초.zip` 생성 |
| `recurring add` | 없음(대화형) | `add`와 같은 입력으로 반복 규칙 저장 |
| `recurring generate` | `-month YYYY-MM`(필수) | 시작 월 이상, 같은 일자(없으면 말일)에 거래 생성. 같은 규칙·월의 기존 거래 id는 건너뜀 |
| 공통 | `-data-dir 경로`, `-verbose` | 저장 폴더 변경, `[로그] 명령 성공/실패 시간`을 stderr로 출력 |

---

## 5. 실행 예시와 실제 출력

아래 출력은 새 임시 폴더에서 `sample.csv`를 가져온 뒤 실제 실행한 결과입니다. 거래 id는 `TX-…`로 줄였습니다.

### 5.1 거래 추가·수정·삭제

```text
$ python -m budget_app add
날짜(YYYY-MM-DD): 2024-01-20
타입(income/expense): expense
카테고리: food
금액(양수): 25000
메모(선택): 저녁
태그(쉼표 구분): meal
[저장 완료] id=TX-887d6dd04a7b44239ed596575978cbbf

$ python -m budget_app update -id TX-887d6dd04a7b44239ed596575978cbbf -amount 27000 -memo "저녁 식사"
[수정 완료] id=TX-887d6dd04a7b44239ed596575978cbbf

$ python -m budget_app delete -id TX-887d6dd04a7b44239ed596575978cbbf
[삭제 완료] id=TX-887d6dd04a7b44239ed596575978cbbf

$ python -m budget_app delete -id TX-887d6dd04a7b44239ed596575978cbbf
[오류] 없는 데이터입니다. list로 id를 확인하세요.
[힌트] -help와 입력값, 데이터 형식을 확인하세요.
```

### 5.2 검색

```sh
python -m budget_app search -from 2024-01-01 -to 2024-01-31 \
  -category food -type expense -q 점심 -tag work
```

```text
TX-… | 2024-01-15 | expense | food           |      15000 | 점심, 커피 | meal,work
```

### 5.3 카테고리 관리와 사용 중 삭제 거절

```text
$ python -m budget_app category add 교육
[저장 완료] category=교육
$ python -m budget_app category list
- etc
- food
- rent
- salary
- transport
- 교육
$ python -m budget_app category remove -name 교육
[삭제 완료] category=교육

$ python -m budget_app category remove food        # 거래에서 사용 중
[오류] 사용 중인 카테고리입니다. 거래와 반복 규칙을 확인하세요.
[힌트] -help와 입력값, 데이터 형식을 확인하세요.
```

| 시도 | 결과 | 이유 |
|---|---|---|
| 사용 중인 `food` 삭제 | 거절(종료 코드 2), 파일 변화 없음 | 과거 거래의 카테고리 참조 보존 |
| 반복 규칙만 참조하는 카테고리 삭제 | 거절 | 다음 달 자동 생성 시 참조 오류 방지 |
| 마지막 남은 카테고리 삭제 | 거절 | 다음 실행에서 기본값으로 초기화되는 상황 방지 |
| 중복·빈 이름 추가 | 거절 | 카테고리 목록 무결성 유지 |
| 사용하지 않는 카테고리 삭제 | 성공 | `categories.jsonl`에서 제거 |

### 5.4 예산 저장과 요약 출력의 분리 흐름

`budget set`은 **저장만** 하고, `summary`가 저장된 예산을 읽어 사용률과 초과 경고를 계산합니다.

```text
$ python -m budget_app budget set -month 2024-01 -amount 200000
[저장 완료] 2024-01 예산 200000원

# data/budgets.jsonl
{"month": "2024-01", "amount": 200000}

$ python -m budget_app budget get -month 2024-01
2024-01 예산 200000원

$ python -m budget_app budget get -month 2024-02
2024-02 예산 미설정

$ python -m budget_app summary -month 2024-01 -top 3
총 수입: 3000000원
총 지출: 215000원
잔액: 2785000원
예산: 200000원 (사용률 107.5%)
[경고] 예산 초과 15000원
지출 TOP 3
1) rent 180000원
2) transport 20000원
3) food 15000원
```

- 사용률 = 총 지출 ÷ 예산 × 100, 소수 첫째 자리까지 표시(`107.5%`).
- 정확히 100%이면 경고가 없고, 예산이 없으면 예산 줄을 생략합니다.
- 같은 월에 다시 `budget set`하면 기존 금액을 교체합니다.

### 5.5 내보내기와 가져오기

```text
$ python -m budget_app export -out jan.csv -month 2024-01
[완료] jan.csv (4 records)

# jan.csv
date,type,category,amount,memo,tags
2024-01-01,income,salary,3000000,급여,monthly
2024-01-15,expense,food,15000,"점심, 커피","meal,work"
2024-01-14,expense,transport,20000,교통카드,
2024-01-12,expense,rent,180000,월세,monthly

$ python -m budget_app import -from jan.csv
[완료] imported=4, skipped=0
```

- 내보내기는 별도 정렬 없이 장부에 저장된 순서를 유지하며, `export` 결과 파일은 같은 폴더의 임시 파일을 원자적으로 교체해 만듭니다.
- 가져온 거래는 새 `id`가 발급되어 파일 끝에 추가됩니다.

### 5.6 반복 거래와 백업

```text
$ python -m budget_app recurring add
날짜(YYYY-MM-DD): 2024-01-31
타입(income/expense): expense
카테고리: rent
금액(양수): 500000
메모(선택): 월세
태그(쉼표 구분): fixed
[규칙 저장 완료] TX-9054…

$ python -m budget_app recurring generate -month 2024-02
생성 건수: 1
$ python -m budget_app recurring generate -month 2024-02   # 재실행: 중복 생성 안 함
생성 건수: 0

$ python -m budget_app backup
[백업 완료] data/backup-20261228-145713-771777.zip
```

- 1월 31일 규칙을 2월에 생성하면 해당 일이 없으므로 말일인 `2024-02-29`에 생성됩니다.
- 복구: `python -m zipfile -e <backup.zip> restored` 후 `python -m budget_app -data-dir restored list`.

---

## 6. 재시작 후 데이터 유지 확인

모든 `python -m budget_app …` 호출은 **별도의 프로세스**입니다. 한 터미널에서 저장한 뒤 터미널을 닫고 다시 실행해도 같은 `-data-dir`의 JSONL 파일에서 데이터를 읽습니다.

```text
# 1) 첫 번째 프로세스: 저장
$ python -m budget_app add
… (2024-01-31 / expense / food / 15000 / 점심, A / meal, work)
[저장 완료] id=TX-…

$ python -m budget_app budget set -month 2024-01 -amount 200000
[저장 완료] 2024-01 예산 200000원

# 2) 터미널을 닫고 새 프로세스에서 조회
$ python -m budget_app list
TX-… | 2024-01-31 | expense | food           |      15000 | 점심, A | meal,work

$ python -m budget_app budget get -month 2024-01
2024-01 예산 200000원

$ python -m budget_app summary -month 2024-01
총 수입: 0원
총 지출: 15000원
잔액: -15000원
예산: 200000원 (사용률 7.5%)
지출 TOP 3
1) food 15000원
```

첫 실행 때 `-data-dir`(기본 `./data`) 아래에 파일 4개가 자동 생성됩니다. 실제 저장 내용 예시:

```jsonl
// data/transactions.jsonl
{"id": "TX-9f57…", "date": "2024-01-01", "type": "income", "category": "salary", "amount": 3000000, "memo": "급여", "tags": "monthly"}
{"id": "TX-b181…", "date": "2024-01-15", "type": "expense", "category": "food", "amount": 15000, "memo": "점심, 커피", "tags": "meal,work"}

// data/categories.jsonl
{"name": "etc"}
{"name": "food"}
{"name": "rent"}
{"name": "salary"}
{"name": "transport"}

// data/budgets.jsonl
{"month": "2024-01", "amount": 200000}

// data/recurring.jsonl
{"id": "TX-9054…", "date": "2024-01-31", "type": "expense", "category": "rent", "amount": 500000, "memo": "월세", "tags": "fixed"}
```

- 카테고리 파일이 비어 있으면 기본 카테고리(`food`, `transport`, `rent`, `etc`, `salary`)로 초기화합니다.
- 파일이 전혀 없으면 자동으로 빈 JSONL 파일을 만듭니다.
- `test_restart_persistence_and_budget_flow`가 별도 프로세스로 저장→재조회→파일 내용 확인을 검증합니다.

---

## 7. 저장 파일과 CSV 규격

### 7.1 JSONL과 CSV: 한 문장 요약

**내부 영구 저장은 ID와 정수 금액을 그대로 보존하고 줄 단위 검증이 쉬운 JSONL, 외부 교환은 스프레드시트·표 도구와 호환되는 CSV를 사용합니다.** CSV에는 id·예산·반복 규칙이 없으므로 전체 장부 복구에는 ZIP 백업(JSONL 원본 포함)을 사용합니다.

| 비교 기준 | JSONL (내부 저장) | CSV (외부 교환) |
|---|---|---|
| 자료형 | 숫자·문자열 구분, 행마다 키 기록 | 기본은 문자열이므로 금액 변환 필요 |
| 구조 변경 | 선택 키를 행별로 생략 가능, 새 키는 모델 수정 필요 | 공통 헤더와 열 개수를 함께 관리 |
| 크기·호환성 | 키 반복으로 용량 증가 가능 | 헤더 한 번으로 간결, 스프레드시트에서 열기 쉬움 |
| 순차 처리 | 물리적 한 줄 = 한 객체, 손상 위치 추적 쉬움 | 순차 처리 가능하나 인용된 줄바꿈·쉼표는 `csv` 모듈 필요 |

### 7.2 저장 파일 구성

| 파일 | 내용 | 초기화 |
|---|---|---|
| `data/transactions.jsonl` | `id` + CSV의 여섯 필드 | 빈 파일 |
| `data/categories.jsonl` | `name` | 비어 있으면 `food`, `transport`, `rent`, `etc`, `salary` |
| `data/budgets.jsonl` | `month`, `amount` | 빈 파일 |
| `data/recurring.jsonl` | 거래와 같은 구조의 반복 규칙 | 빈 파일 |

### 7.3 CSV 고정 스키마

고정 컬럼 한 줄:

```text
date,type,category,amount,memo,tags
```

| 열 | 필수 | 형식·규칙 |
|---|---|---|
| `date` | 예 | `YYYY-MM-DD` 실제 날짜 |
| `type` | 예 | `income` 또는 `expense` |
| `category` | 예 | 현재 등록된 카테고리 이름 |
| `amount` | 예 | 구분 기호 없는 양수 정수 |
| `memo` | 아니요 | 문자열 |
| `tags` | 아니요 | 쉼표(`,`) 구분 문자열 |

- 공통: **UTF-8**(BOM 허용), 첫 행 **헤더 포함**.
- 내보내기 열 순서는 항상 `date,type,category,amount,memo,tags`입니다.
- 가져오기는 헤더 **이름**으로 열을 찾으므로 선택 열 `memo`, `tags`는 헤더에서 생략할 수 있고, 열 순서는 달라도 됩니다. 단, 필수 4열은 모두 있어야 하며 모르는 열이 있거나 중복 열이 있으면 거절합니다.
- 헤더에 있는 열은 값이 없어도 쉼표로 자리를 유지합니다. 쉼표가 든 값은 큰따옴표로 감쌉니다.
- `id`는 가져올 때마다 새로 발급합니다. 같은 파일을 다시 가져오면 중복 거래가 생기므로 먼저 `imported` 건수를 확인하세요.
- 헤더만 정상인 파일은 `imported=0`으로 성공합니다.

> **중요 — CSV 가져오기는 실패 시 전체 취소입니다.** 부분 성공은 없습니다. 예를 들어 99건이 정상이고 마지막 행의 금액이 `-1`이거나 미등록 카테고리·열 개수 불일치가 있으면 앞의 99건도 반영되지 않고 `transactions.jsonl`은 원본 바이트 그대로 유지됩니다. 오류 메시지에 CSV 행 번호가 표시되고 종료 코드는 2입니다. `test_csv`가 실패 전후 파일 바이트가 같은지 검증합니다.

---

## 8. 오류 처리와 종료 코드

- 스택트레이스를 출력하지 않고 `[오류] 원인` + `[힌트] 해결 방법`을 **stderr**로 출력합니다.
- 정상 종료는 `0`, 오류 종료는 `0`이 아닙니다.

### 8.1 주요 오류 메시지 사례 (실제 출력)

| 상황 | 명령 예시 | `[오류]` 메시지 | 종료 코드 |
|---|---|---|---|
| 날짜 형식 오류 | `add` → `2024-13-40` | `날짜 오류 → YYYY-MM-DD 형식의 실제 날짜를 입력하세요 (예: 2024-01-15).` | 2 |
| 허용되지 않은 타입 | `add` → `card` | `타입 오류. income 또는 expense를 입력하세요.` | 2 |
| 미등록 카테고리 | `add` → `unknown` | `미등록 카테고리 'unknown'. category add로 등록하세요.` | 2 |
| 0/음수 금액·개수 | `add` → `0`, `list -limit 0` | `금액·개수는 양수 정수로 입력하세요.` | 2 |
| 없는 거래 id | `delete -id TX-NOPE` | `없는 데이터입니다. list로 id를 확인하세요.` | 2 |
| 사용 중 카테고리 삭제 | `category remove food` | `사용 중인 카테고리입니다. 거래와 반복 규칙을 확인하세요.` | 2 |
| CSV 헤더 오류 | `import -from bad.csv` | `CSV 헤더를 확인하세요: date,type,category,amount,memo,tags` | 2 |
| CSV 행 값 오류 | `import -from out.csv`(금액 `-1`) | `CSV N행: 금액·개수는 양수 정수로 입력하세요.` 등 행 번호 포함 | 2 |
| 없는 파일 | `import -from missing.csv` | `[Errno 2] No such file or directory: '…missing.csv'` | 3 |
| 다른 명령이 장부 사용 중 | `list` (잠금 존재) | `장부 사용 중 (data\.budget.lock)` | 4 |
| JSONL 행 손상 | 파일에 `{"id":"broken"}` 추가 후 `list` | `…transactions.jsonl N행 손상: … . 백업을 확인하세요.` | 2 |
| 입력 중단(EOF/Ctrl+C) | `add`에 빈 입력 | `입력 중단` | 130 |
| 예상 밖 오류 | 내부 `RuntimeError` 등 | `[오류] <메시지>` | 1 |

### 8.2 오류 유형별 종료 코드 매핑표

| 종료 코드 | 분류 | 해당 상황 | 해결 방법 | 검증 테스트 |
|---|---|---|---|---|
| `0` | 성공 | 모든 정상 명령, `-help`, 헤더만 있는 CSV(`imported=0`) | — | `test_codes_and_logs`, 전체 테스트 |
| `1` | 예상 밖 내부 오류 | 잡히지 않은 `Exception`(예: 직접 `guarded` 래퍼에서 `RuntimeError`) | 장부를 보존하고 백업과 비교 | `test_unexpected_error_code_and_direct_guarded` |
| `2` | 입력·데이터 형식 오류 | `ValueError`/`csv.Error`: 날짜·월·금액·타입·id·카테고리·CSV 헤더·행·손상된 JSONL 스키마·인자 오류 | 메시지의 원인을 고치고 `-help` 확인 | `test_codes_and_logs`, `test_validation`, `test_corruption`, `test_csv_schema_rules` |
| `3` | 파일 시스템 오류 | `OSError`: 없는 파일, 권한 부족, 남은 공간 부족, 잘못된 경로 | 경로·권한·디스크 공간 확인 | `test_codes_and_logs` |
| `4` | 장부 사용 중 | `LedgerBusy`: 다른 프로세스가 `.budget.lock` 보유 | 기존 작업 완료 후 최신 거래 재조회 | `test_codes_and_logs`, `test_concurrent_change` |
| `130` | 입력 중단 | `EOFError`, `KeyboardInterrupt` | 명령 재실행 | `test_codes_and_logs` |

모든 CLI 오류 경로에서 `Traceback`이 출력되지 않는지 테스트가 확인합니다.

---

## 9. 아키텍처와 클래스 책임

```text
__main__.py → cli.main [@guarded]
                ├─ parser().parse_args()
                └─ cli.execute [@timed]
                     └─ ledger_lock(data-dir)
                          └─ dispatch(args, Repository)
                               └─ BudgetService(repo)
                                    ├─ model.Transaction / day / month / positive
                                    └─ storage.Repository / read / write / atomic
```

### 9.1 클래스별 책임과 경계

| 클래스 | 책임과 경계 | 분리 이유와 변경 사례 |
|---|---|---|
| `cli.Parser` | 명령·옵션을 해석해 `Namespace` 생성. 금액 합산·저장은 하지 않음 | 옵션 별칭을 추가해도 거래 계산 코드를 수정하지 않음 |
| `model.Transaction` | 한 거래의 필드와 유효성 규칙을 가진 불변(`frozen=True`) dataclass. 카테고리 등록 여부는 서비스가 판단 | 입력 경로가 콘솔·CSV·저장 파일 중 무엇이든 날짜·금액·타입 규칙 재사용 |
| `storage.Repository` | 파일 생성, row 순회(`transactions`), 안전한 교체(`save`), 잠금·백업. 지출 순위 계산에는 관여하지 않음 | 임시 파일 기록 방식이 바뀌어도 예산·요약 로직 그대로 재사용 |
| `service.BudgetService` | 주입받은 `Repository`로 카테고리 참조, 검색, 예산, 요약, CSV 변환·반복 생성을 조율 | 여러 거래를 비교해야 하는 정책을 한 거래 모델에서 분리. 지출 순위 기준이 바뀌어도 JSONL 구조 유지 |

### 9.2 `Parser`와 `BudgetService` 역할 대비 한눈에 보기

| 구분 | `cli.Parser` (입력 경계) | `service.BudgetService` (업무 경계) |
|---|---|---|
| 입력 | `sys.argv` 문자열 | `Namespace`에서 뽑은 값과 `Repository` |
| 하는 일 | 옵션 이름·기본값·필수 여부 해석, 도움말 생성 | 카테고리 존재 검사, 검색 조건 적용, 최신순/요약/예산/반복 규칙 계산 |
| 하지 않는 일 | 파일 읽기·쓰기, 금액 합산 | `sys.argv` 해석, 콘솔 출력 포맷 |
| 오류 | 잘못된 옵션 → `ValueError` | 미등록 카테고리·없는 id·잘못된 값 → `ValueError` |
| 변경 예 | `-limit` 기본값 변경 | 지출 TOP 기준·사용률 계산 변경 |

예: `update`에서 CLI는 전달된 필드만 추립니다. `BudgetService.change`는 id를 찾아 `dataclasses.replace`로 새 `Transaction`을 만들고 값 검증 후 등록 카테고리인지 확인하며, `Repository.save`가 결과를 기록합니다. `delete`는 같은 경로에서 대상 행만 건너뜁니다.

---

## 10. 안전성: 원자적 교체, 잠금, 백업·복구

### 10.1 한 그림으로 보는 잠금 + 원자적 교체 + 백업

```mermaid
flowchart LR
    A[명령 시작] --> B{data-dir/.budget.lock<br/>mkdir 성공?}
    B -- 아니오 --> B1[LedgerBusy<br/>오류 안내 + exit 4]
    B -- 예 --> C[Repository 초기화<br/>파일 4개 확인]
    C --> D[검증·계산<br/>BudgetService]
    D --> E[같은 폴더 임시 파일에<br/>한 행씩 기록]
    E --> F[flush + fsync]
    F --> G[os.replace<br/>원자적 교체]
    G --> H[finally: 잠금 폴더 제거]
    H --> I[명령 종료]
    D -. 예외/검증 실패 .-> X[임시 파일 삭제<br/>원본 유지 + exit 2]
    style B1 fill:#ffe0e0
    style X fill:#ffe0e0
```

| 단계 | 구현 | 막는 문제 |
|---|---|---|
| 1. 잠금 | `storage.ledger_lock`: `root/.budget.lock` 디렉터리를 `mkdir`로 선점, `finally`에서 제거 | 두 프로세스가 같은 원본을 읽고 각자 수정·삭제해 마지막 교체가 먼저 변경을 덮어쓰는 lost update |
| 2. 임시 파일 기록 | `storage.atomic`: `tempfile.NamedTemporaryFile(dir=path.parent, delete=False)` | 기록 중 실패해도 원본 파일이 부분 기록으로 손상되지 않음 |
| 3. 영속화 | `temp.flush()`, `os.fsync(temp.fileno())` | 정상적으로 닫힌 뒤 교체하도록 보장 |
| 4. 교체 | `os.replace(temp.name, path)` (같은 볼륨) | 독자는 이전 파일 전체 또는 새 파일 전체만 봄 |
| 5. 실패 정리 | `finally: Path(temp.name).unlink(missing_ok=True)` | 예외·검증 실패 시 임시 파일 잔존 방지 |
| 6. 백업 | `Repository.backup`: `zipfile.ZipFile(path, "x", ZIP_DEFLATED)`로 4개 파일 묶음 | 수동 백업 시점으로 복구 가능 |

- 잠금은 초기화부터 검증·교체까지 유지됩니다. 대화형 입력 중에도 다른 조회·백업은 대기 없이 종료 코드 4로 거절됩니다.
- `os.replace`는 파일 하나에 대한 원자성을 보장하며, 외부 편집기나 잠금을 무시하는 프로그램까지 막지는 못합니다.
- 강제 종료 후 `.budget.lock`이 남으면 해당 장부를 사용하는 프로세스가 모두 끝났는지 확인한 뒤에만 빈 `.budget.lock` 폴더를 제거하세요.
- `backup`은 자동이 아니라 **수동**입니다. 중요한 `update`/`delete` 직전에 실행하세요.

### 10.2 잘못된 수정·삭제 복구 절차

1. 중요한 `update`/`delete` 직전에 `python -m budget_app backup`을 실행하고 출력된 ZIP 경로를 보관합니다.
2. 잘못된 ID를 삭제한 경우 추가 쓰기를 멈추고 현재 상태도 별도로 백업합니다.
3. 삭제 전 ZIP을 새 폴더에 풉니다. 아래 예시 파일명은 실제 백업명으로 바꾸세요.
4. `list`와 `summary`로 원래 거래 ID와 잔액을 확인합니다. 복원 폴더를 이후 장부로 지정하면 원본과 비교할 수 있습니다. 백업 이후의 정상 거래는 별도로 대조해야 합니다.

```sh
python -m zipfile -e data/backup-20240131-153000-000001.zip restored
python -m budget_app -data-dir restored list
python -m budget_app -data-dir restored summary -month 2024-01
```

---

## 11. 스트리밍, 성능 벤치마크, 개선 우선순위

### 11.1 제너레이터 스트리밍 구조

| 위치 | 스트리밍 방식 | 메모리 특징 |
|---|---|---|
| `storage.read` | 파일을 한 줄씩 `json.loads` 후 `yield` | 행 1개 분량만 유지 |
| `Repository.transactions` | `read`를 소비하며 `Transaction`을 하나씩 `yield` | 전체 거래 리스트를 만들지 않음 |
| `BudgetService.search` | 조건에 맞는 행을 순차 `yield` | 일치 결과를 모아두지 않음 |
| `BudgetService.summary` | 검색 결과를 순회하며 수입 합계·카테고리별 `Counter`만 증가 | 카테고리 수 K에 비례 |
| `BudgetService.load` | CSV를 한 행씩 읽어 새 거래를 `yield`, `Repository.save`가 임시 파일에 기록 | 전체 CSV를 메모리에 적재하지 않음 |
| `BudgetService.export` | 검색 결과를 `csv.DictWriter`로 한 행씩 기록 | 동일 |
| `newest` (유한 `limit`) | `heapq.nlargest`로 상위 N개만 힙에 유지하며 파일 1회 순회 | **O(limit)** |
| `newest` (무제한) | 익명 임시 SQLite DB에 넣어 파일 기반 정렬 후 `yield` | Python 힙이 아닌 임시 디스크 사용 |

### 11.2 실측 벤치마크 (100,000건, Python 3.15.2 / Windows)

재현 명령:

```sh
python benchmarks/benchmark.py --rows 100000 --limit 20
python benchmarks/benchmark.py --rows 100000 --limit 20 --json   # 기계 판독용
```

실제 측정 결과:

```text
Python 3.15.2 | rows=100000 | limit=20
scenario                                     result   seconds   peak MiB
-------------------------------------------------------------------------
stream_scan (transactions only)              100000    2.3502      0.146
materialize (list of all transactions)       100000    2.3917     43.978
newest(limit=20)                                 20    2.4186      0.162
newest(all) via temp SQLite                  100000    5.2729      0.149
search+newest(limit=20)                          20    2.2663      0.162
search_all (streaming scan)                     822    2.2586      0.147
summary(2024-01, top=3)                           5    2.3259      0.148
```

- 측정 방식: 시간은 `time.perf_counter`, 메모리 피크는 `tracemalloc.get_traced_memory()`의 peak(시간 측정과 분리). 합성 데이터는 2023–2024년 730일에 걸쳐 결정적으로 생성하며, 시나리오마다 파일을 한 번씩 순회합니다.
- **메모리 절감 정량 예시:** 100,000건 전체를 `list(repo.transactions())`로 적재하면 피크 43.978 MiB, 스트리밍 순회는 0.146 MiB로 약 **301배 적고 약 43.8 MiB를 절감**합니다. 거래 1건당 약 450바이트(43.978 MiB ÷ 100,000 ≈ 0.44 KiB)의 Python 객체 오버헤드가 사라지는 셈입니다.
- `newest(limit=20)`은 힙에 20건만 유지해 피크 0.162 MiB이며, 전체 정렬(`newest(all)`)의 5.2729초보다 약 2.2배 빠른 2.4186초에 끝납니다. 수치는 머신·Python 버전에 따라 달라집니다.

### 11.3 복잡도와 병목

- `list -limit K`/`search -limit K`: 전체 N건을 한 번 검사 + `heapq.nlargest` O(N log K), 추가 메모리 O(K).
- `search` 전체: O(N) 스캔, 메모리 O(1), 출력은 일치 건수만큼 지연 생성.
- `summary`: O(N) 스캔, 메모리 O(K)(지출 카테고리 수).
- `newest(all)`: 일치 M건 정렬 O(M log M) + 임시 SQLite 공간.
- `export`: 일치 M건을 정렬하지 않고 장부 저장 순서대로 O(M) 시간·O(1) 메모리로 순차 기록합니다.
- `add`/`update`/`delete`/`import`/`recurring generate`: 대상 파일 전체 재작성 O(N) 시간과 새 파일 공간. 파일 기반 저장의 본질적 비용입니다.

### 11.4 대용량 데이터 개선 우선순위와 적용 조건

| 우선순위 | 개선 | 적용 조건 | 기대 효과 | 비용·주의 |
|---|---|---|---|---|
| **P0 (적용 완료)** | `newest(limit)`에 `heapq.nlargest` 사용, 벤치마크 스크립트 추가 | 항상 | 유한 limit에서 O(limit) 메모리, 전체 정렬 제거 | limit이 매우 크면 힙 메모리 증가 |
| **P1** | 날짜·등록 순번 `(date, seq)` 영구 보조 색인 | 기간 검색·최신 조회가 반복될 때 | 범위 조회 O(log N + R), 최신 K 조회 O(K) | 수정·삭제 후 색인 재구축/원본 일치 관리 필요 |
| **P2** | 메모 키워드 검색에 SQLite FTS 또는 역색인 | `-q` 검색이 대용량에서 빈번할 때 | 전체 스캔 제거 | 표준 라이브러리 `sqlite3` FTS5 지원 여부 확인, 색인 저장 공간 |
| **P3** | JSONL → SQLite/서버 DB 이관 또는 append-only 로그+주기 병합 | 쓰기·조회가 많고 다중 사용자·동시 접근이 필요할 때 | 트랜잭션·인덱스·부분 갱신 | 현재 JSONL 백업·CSV 호환·교육용 단순성 상실 |

현재 버전은 영구 색인을 유지하지 않으며, 100만 건에서 최신 20건만 출력해도 100만 건을 검사합니다. 위 표의 조건을 만족할 때 P1부터 단계적으로 적용하는 것이 비용 대비 효과가 큽니다.

---

## 12. 데코레이터 적용 범위

| 데코레이터 | 감싸는 대상 | 포함되는 일 | 포함되지 않는 일 | 로그/반환 |
|---|---|---|---|---|
| `@guarded` | `cli.main` 전체 | 인자 파싱(`parse_args`)부터 `execute` 실행까지 | `-help`의 `SystemExit(0)`(정상 도움말 종료) | `(EOFError, KeyboardInterrupt)`→130, `LedgerBusy`→4, `OSError`→3, `ValueError`/`csv.Error`→2, 그 외 `Exception`→1. stderr에 `[오류]`/`[힌트]` 출력 후 코드 반환 |
| `@timed` | `cli.execute` | `ledger_lock` 진입부터 `dispatch` 완료까지 | `parser().parse_args()` 구간(파싱 실패·도움말) | `-verbose`일 때 성공·실패 모두 `finally`에서 stderr로 `[로그] <cmd> <성공|실패> <ms>ms` 출력. 메모·금액·태그는 기록하지 않음 |

```text
__main__.py
└─ main()                      ← @guarded: 예외를 안내문 + 종료 코드로 변환
   ├─ parser().parse_args()   ← 파싱 실패는 ValueError로 올라가 guarded가 2로 변환, timed 로그 없음
   └─ execute(args)           ← @timed: 파싱 후 실제 명령 시간만 측정
      └─ ledger_lock → dispatch → BudgetService / Repository
```

- `functools.wraps`로 원래 함수의 `__name__`·`__doc__`을 유지합니다.
- 명령마다 `try/except`와 시간 측정을 복사하며 누락하는 실수를 막습니다.
- 로그 대상은 명령명·성공 여부·소요 시간뿐이며 개인 거래 정보는 넣지 않습니다.

```sh
python -m budget_app summary -month 2024-01 -verbose
# stdout: 요약 출력
# stderr: [로그] summary 성공 2.3ms   (실행마다 시간은 다름)
```

- 이후 파일 로그가 필요하면 `timed`의 출력 부분만 로거로 교체하면 됩니다.
- 파싱 실패는 `execute` 진입 전이므로 `-verbose`여도 시간 로그가 없습니다.
- 공통 값 검증(`day`, `positive`, `Transaction`)은 CLI 밖(CSV 행 처리 등)에서도 재사용해야 하므로 모델에 두었고, 현재 장부가 필요한 카테고리 존재 검사는 `BudgetService.check`에서 수행합니다.

---

## 13. 타입 힌트와 정적 검사

```python
from budget_app.model import positive
from budget_app.service import BudgetService

def remaining(service: BudgetService, raw: str) -> int | None:
    budget = service.budget("2024-01")  # int | None
    if budget is None:
        return None
    return budget - positive(raw)      # str | int → int
```

- 반환형만 읽어도 예산 미설정(`None`)과 잔액 0을 구분할 수 있어 가독성이 높아집니다.
- `positive(raw)`가 `str`을 검증·변환해 `int`를 반환하므로 타입 계약과 실제 검증이 연결됩니다.
- `Repository.transactions() -> Iterator[Transaction]`은 한 번씩 순회하는 계약을 보여 주며, 리스트처럼 인덱싱하는 실수를 정적 검사 대상으로 만듭니다.
- 타입 힌트 자체는 실행 중 음수나 잘못된 날짜를 차단하지 않으므로 `positive`, `day`가 실제 값을 검사합니다.

**정적 검사 도구 활용 예시** (선택 개발 도구이며 런타임에는 필요 없음):

```sh
python -m pip install mypy        # 개발 환경에만 설치 (프로그램 실행에는 불필요)
python -m mypy budget_app
# 또는
pyright budget_app
```

예를 들어 `budget`의 `int | None`에서 `None` 확인 없이 뺄셈하거나, `positive(raw)` 대신 문자열 `raw`를 그대로 빼거나, `Iterator[Transaction]`을 `rows[0]`처럼 인덱싱하면 `mypy`/`pyright`가 실행 전에 지적합니다. 이 프로젝트의 실행 코드와 테스트는 표준 라이브러리만 사용합니다.

---

## 14. 테스트

```sh
python -m unittest -v
```

테스트는 임시 폴더에서 CLI를 별도 프로세스로 실행하며, 16개 테스트가 모두 통과합니다.

| 테스트 | 검증 내용 |
|---|---|
| `test_crud` | 추가·수정·삭제, 없는 id/0 금액/사용 중 카테고리 삭제 시 원본 파일 불변 |
| `test_search` | 기간·카테고리·타입·메모·태그 복합 검색과 최신순 |
| `test_summary` | 총수입/지출/잔액, 예산 사용률·초과 경고, 데이터 없는 달 |
| `test_csv` | export 조건 필수, 헤더·tags, import, 잘못된 행 추가 시 전체 롤백 |
| `test_csv_schema_rules` | 선택 열 생략(필수 4열만), 헤더만 있는 파일 `imported=0`, 모르는 열 거절 |
| `test_validation` | 잘못된 날짜·타입·카테고리·금액 거절 및 파일 불변 |
| `test_category` | 카테고리 추가·목록·삭제 |
| `test_category_in_use_is_blocked` | 사용 중 카테고리 삭제 차단·중복 추가 거절·파일 불변 |
| `test_restart_persistence_and_budget_flow` | 별도 프로세스 재시작 후 유지, `budgets.jsonl` 내용, 예산 덮어쓰기·초과 경고, 파일 4개 생성 |
| `test_newest_limit_matches_full_order` | `heapq` 유한 limit 결과가 전체 정렬 상위 K와 동일(동률 순서 포함) |
| `test_recurring_backup` | 반복 규칙 2월 말일 생성·재실행 중복 방지, 백업 ZIP 내용 일치 |
| `test_corruption` | 깨진 JSONL 행 추가 시 실패, 스키마 손상 행은 행 번호·백업 안내 포함 종료 코드 2 |
| `test_concurrent_change` | 잠금 보유 중 수정·삭제 거절 및 원본 보존, 해제 후 성공 |
| `test_codes_and_logs` | 종료 코드 0/2/3/4/130, CSV 헤더 오류 2, `-help` 0, `[로그]` stderr 출력, id 비노출 |
| `test_unexpected_error_code_and_direct_guarded` | 예상 밖 예외 시 코드 1, `[오류]`/`[힌트]`, `Traceback` 없음 |
| `test_restore_after_delete` | 삭제 전 백업 ZIP에서 거래 복구 확인 |

벤치마크는 테스트와 별도로 `python benchmarks/benchmark.py --rows 100000`으로 실행합니다.

---

## 15. AI 사전평가 보완 내역

2026-12-26 네이토 사전평가에서 **16 / 16 항목 PASS(100%)**를 받았고, 전체 피드백 원문은 [docs/naito-pre-eval.md](docs/naito-pre-eval.md)에 보관했습니다. 이 문서는 `python codyssey_naito.py 2-1 --output docs/naito-pre-eval.md`로 평가 결과를 구조화해 저장한 것입니다. 항목별 "부족한 점 → 보완"을 다음과 같이 코드·테스트·문서에 반영했습니다.

| # | 사전평가 부족한 점 | 보완 내용 | 반영 위치 |
|---|---|---|---|
| 1 | 대용량 성능 실측은 문서 위주 | 재현 가능한 벤치마크 스크립트 추가, 100,000건 실측 결과 기록, `newest(limit)`을 `heapq` O(limit)로 개선 | `benchmarks/benchmark.py`, 11절 |
| 2 | 재시작 유지 검증 설명 보강 | 별도 프로세스 저장→재조회 예시와 실제 JSONL 내용, 전용 테스트 추가 | 6절, `test_restart_persistence_and_budget_flow` |
| 3 | 사용 중 카테고리 삭제 거절 예시 | 실제 오류 출력·종료 코드 예제와 차단 사유 표 추가, 전용 테스트 추가 | 5.3절, `test_category_in_use_is_blocked` |
| 4 | 예산 저장 분기와 요약 출력 분리 설명 | `budget set` → `budgets.jsonl` → `budget get`/`summary` 읽기 흐름을 출력과 함께 정리, `budget get` 앞 공백 제거 | 5.4절, `cli.py` |
| 5 | CSV 컬럼 순서·필수/선택 구분 | 고정 헤더 한 줄(`date,type,category,amount,memo,tags`)과 필수/선택 표, 열 생략 규칙 테스트 추가 | 7.3절, `test_csv_schema_rules` |
| 6 | 오류 유형별 문구 예시 | 실제 실행에서 얻은 13가지 오류 메시지·종료 코드 표 추가 | 8.1절 |
| 7 | 종료 코드 표 세분화 | 0/1/2/3/4/130별 상황·해결·검증 테스트 매핑표 확장, 코드 1·130·CSV 오류 테스트 보강 | 8.2절, `test_codes_and_logs`, `test_unexpected_error_code_and_direct_guarded` |
| 8 | 모듈 책임 짧은 요약 | 프로젝트 트리와 모듈별 한 줄 역할·주요 책임 표 추가 | 3절 |
| 9 | Parser와 BudgetService 대비 한눈에 | 입력 경계 vs 업무 경계 비교표 추가 | 9.2절 |
| 10 | lock과 backup 흐름을 같은 그림으로 | Mermaid 흐름도와 단계별 보장/막는 문제 표, 복구 절차 정리 | 10절 |
| 11 | 메모리 절감 정량 예시 | 100,000건 스트리밍 0.146 MiB vs 전체 적재 43.978 MiB(약 301배, 43.8 MiB 절감) 실측 수치 기록 | 11.2절 |
| 12 | guarded/timed 적용 지점 구체화 | 감싸는 범위·포함/제외 작업·로그 형식·예외별 코드를 표와 호출 구조도로 정리 | 12절 |
| 13 | 정적 검사 도구 언급 | `mypy`/`pyright` 실행 예시와 잡아낼 수 있는 실수 설명, 런타임 표준 라이브러리 제약 명시 | 13절 |
| 14 | JSONL/CSV 선택 이유 짧은 요약 | "내부 저장 JSONL, 외부 교환 CSV" 한 문장 요약과 비교표 병치 | 문서 상단, 7.1절 |
| 15 | 대용량 개선 우선순위·적용 조건 | P0(완료)~P3 우선순위·적용 조건·기대 효과·비용 표 추가 | 11.4절 |
| 16 | CSV 실패 시 전체 취소 강조 | 부분 성공 없음·원본 바이트 유지·행 번호 오류·종료 코드 2를 강조 상자와 예시로 재명시 | 7.3절, 8.1절 |

이번 보완에서 함께 고친 코드:

- `service.newest`: 유한 `limit`에서 `heapq.nlargest`로 O(limit) 메모리 스트리밍(무제한은 기존 임시 SQLite 정렬 유지).
- `cli.py`: `budget get` 출력의 불필요한 앞 공백 제거.
- `storage.py`: JSONL 행의 스키마 오류도 행 번호·백업 안내를 포함한 `ValueError`(종료 코드 2)로 통일.
- `test_budget.py`: 11개 → 16개 테스트(영구 저장, 카테고리 차단, CSV 스키마, 정렬 동률, 종료 코드 1·130 등).
- `benchmarks/benchmark.py`, `docs/naito-pre-eval.md` 추가.

---

## 16. 알려진 한계와 설계 선택

| 한계 | 현재 동작 | 대안·적용 조건 |
|---|---|---|
| 영구 색인 없음 | `list`/`search`는 전체 N건을 검사 | 11.4절 P1/P2 참고 |
| `newest(all)` 정렬 비용 | 임시 SQLite로 O(M log M) 정렬 | 결과가 항상 최신 K건만 필요하면 `-limit` 사용 |
| 단일 장부 잠금 | `.budget.lock` 폴더 기반, 같은 장부에 한 프로세스만 | 다중 사용자·동시 쓰기가 필요하면 DB(P3) |
| 강제 종료 시 잔존 잠금 | `.budget.lock`이 남아 종료 코드 4 | 프로세스 종료 확인 후 폴더 수동 제거 |
| 백업 수동 | `backup` 명령을 직접 실행해야 함 | 자동 백업이 필요하면 래퍼 스크립트·스케줄러에서 호출 |
| CSV 중복 가져오기 | 같은 파일도 새 id로 추가 | 가져오기 전 중복 검사 규칙이 필요하면 별도 키 도입 |
| JSONL 전체 재작성 | `update`/`delete`/`import`는 O(N) 시간·새 파일 공간 | 부분 갱신이 잦으면 SQLite(P3) |
| 파일 하나 단위 원자성 | `os.replace`는 파일 하나에만 보장(4개 파일 동시 스냅샷 아님) | 다중 파일 일관성이 필요하면 세대 디렉터리·DB 트랜잭션 |
| 한글 폭 정렬 | `east_asian_width`로 동아시아 폭만 보정 | 이모지·결합 문자까지 완벽한 표 정렬은 외부 라이브러리 영역 |
