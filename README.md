# 콘솔 가계부

Python 3.10 이상과 표준 라이브러리만 사용합니다. 압축을 풀고 budget_app 폴더와 README.md가 함께 보이는 위치에서 실행하세요. 환경에 따라 python 대신 python3을 사용합니다.

## 예제 데이터로 확인하기

새 폴더에서 아래 명령을 순서대로 실행합니다. import는 매번 새 거래를 추가하므로 예제는 한 번만 가져오세요.

```sh
python -m budget_app -help
python -m budget_app import -from sample.csv
python -m budget_app budget set -month 2024-01 -amount 200000
python -m budget_app summary -month 2024-01 -top 3
python -m budget_app list -limit 3
```

총 수입 3000000원, 총 지출 215000원, 잔액 2785000원입니다. 사용률은 107.5%이며 15000원 초과 경고가 나옵니다. 지출 순위는 rent, transport, food입니다.

## 명령 안내

모든 명령과 하위 명령은 -help, --help, -h를 지원합니다. 긴 옵션은 -month와 --month 두 방식 모두 가능합니다. 기본 저장 위치는 실행 위치 기준 ./data입니다. 별도 장부는 매번 같은 경로를 지정하세요.

```sh
python -m budget_app -data-dir ./personal add
python -m budget_app -data-dir ./personal list
```

add는 날짜(2024-01-15), 타입(income 또는 expense), 등록한 카테고리(food), 양수 정수 금액(15000), 메모(점심), 태그(meal,work) 순으로 입력합니다. 선택 입력인 메모와 태그는 엔터로 건너뜁니다. 잘못된 값은 안내를 읽고 명령을 다시 실행하세요.

```sh
python -m budget_app category list
python -m budget_app category add
python -m budget_app category remove -name 교육
python -m budget_app add
python -m budget_app list -limit 10
python -m budget_app search -from 2024-01-01 -to 2024-01-31 -category food -type expense -q 점심 -tag meal
python -m budget_app update -id TX-ID -date 2024-01-16 -type expense -category food -amount 16000 -memo "저녁 식사" -tags meal,work
python -m budget_app delete -id TX-ID
python -m budget_app budget get -month 2024-01
python -m budget_app export -out january.csv -month 2024-01
python -m budget_app export -out week.csv -from 2024-01-01 -to 2024-01-07
python -m budget_app backup
```

- category add/remove는 이름을 생략하면 대화형입니다. 사용 중인 항목과 마지막 항목은 삭제할 수 없습니다.
- list는 기본 20개, search는 기본 전체입니다. 거래일 내림차순이며 같은 날짜는 나중에 등록한 거래가 먼저입니다. 검색 조건은 모두 선택이고 동시에 적용됩니다. 양 끝 날짜를 포함하며 메모는 대소문자 무시 부분 일치, 태그는 개별 값 일치입니다.
- TX-ID를 list에 표시된 전체 id로 바꾸세요. update는 옵션 전용이며 지정한 필드만 변경합니다. 메모와 태그는 빈 문자열로 지울 수 있습니다. delete는 즉시 반영됩니다.
- budget set은 동일 월의 기존 예산을 교체합니다. summary는 지출만 순위에 포함하며 기본 3개입니다.
- export는 월 또는 시작일과 종료일 한 쌍이 필요합니다. 둘 다 지정하면 교집합을 저장합니다. 기존 출력 파일을 교체하므로 새 경로를 권장합니다.

## CSV 교환 규격

내보내기 열 순서는 `date,type,category,amount,memo,tags`이며 앞 네 열은 필수, 마지막 두 열은 선택입니다. 가져오기는 헤더 이름으로 열을 찾습니다.

UTF-8, 첫 행 헤더 필수입니다. sample.csv를 참고하세요. 가져올 때 선택 열은 헤더에서 생략할 수 있습니다. 헤더에 있는 열은 값이 없어도 쉼표로 자리를 유지하세요.

|열|필수|값|
|---|---|---|
|date|예|YYYY-MM-DD 실제 날짜|
|type|예|income 또는 expense|
|category|예|등록된 이름|
|amount|예|구분 기호 없는 양수 정수|
|memo|아니요|문자열|
|tags|아니요|쉼표 구분 문자열|

쉼표가 있는 값은 큰따옴표로 감쌉니다. id는 가져올 때 새로 발급합니다. 한 행이라도 검증에 실패하면 해당 가져오기 전체를 취소합니다.

## 반복 거래와 백업

```sh
python -m budget_app recurring add
python -m budget_app recurring generate -month 2024-02
```

add와 같은 순서로 규칙을 등록한 뒤 원하는 월에 generate를 실행합니다. 시작 월 이후(시작 월 포함) 같은 일자에 생성하며 해당 일이 없으면 말일을 사용합니다. 규칙 id와 월로 거래 id를 만들어 재실행 시 기존 거래를 건너뜁니다. 생성 거래를 삭제한 뒤 다시 실행하면 재생성됩니다.

첫 실행 시 아래 UTF-8 JSONL 파일을 만듭니다. 각 줄은 독립된 JSON 객체입니다.

|파일|내용|
|---|---|
|data/transactions.jsonl|id와 CSV의 여섯 필드|
|data/categories.jsonl|name, 빈 파일은 food, transport, rent, etc, salary로 초기화|
|data/budgets.jsonl|month, amount|
|data/recurring.jsonl|거래와 같은 구조의 반복 규칙|

backup은 저장 폴더에 backup-날짜-시각-마이크로초.zip을 생성합니다. 복구하려면 새 폴더에 압축을 풀고 -data-dir로 그 폴더를 지정해 list로 확인하세요.

## 명령별 실행 결과와 영구 저장 확인

앞의 예제에서 import와 budget set을 마친 뒤 터미널을 닫고 같은 폴더에서 다시 실행합니다. 다른 위치에서 실행한다면 같은 장부의 절대 경로를 -data-dir로 지정합니다.

```text
$ python -m budget_app budget get -month 2024-01
 2024-01 예산 200000원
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

사용률은 총 지출 ÷ 예산 × 100입니다. 정확히 100%이면 경고가 없고, 예산 미설정 시 사용률을 생략합니다. 아래는 명령별 독립 예시입니다. 거래 ID는 짧게 표시했습니다.

|입력 (python -m budget_app 뒤)|결과 예시|
|---|---|
|add → 2024-01-15, expense, food, 15000, 점심, meal 순서로 한 줄씩 입력|[저장 완료] id=TX-…|
|list -limit 1|예제 파일의 최신 거래인 1월 15일 food 15000원 한 건|
|search -tag work -q 점심|메모가 ‘점심, 커피’인 거래 한 건|
|update -id TX-… -amount 9000|[수정 완료] id=TX-…|
|delete -id TX-…|[삭제 완료] id=TX-…|
|category add 교육 → category list → category remove 교육|목록에 교육이 나타나고 삭제 후 사라짐|
|budget set -month 2024-01 -amount 200000|[저장 완료] 2024-01 예산 200000원|
|import -from sample.csv|[완료] imported=4, skipped=0|
|export -month 2024-01 -out jan.csv|[완료] jan.csv (4 records)|
|recurring add → 1월 31일 월세 등록 후 recurring generate -month 2024-02|생성 건수: 1 (2월 29일)|
|backup|[백업 완료] data/backup-…zip|

### 카테고리 무결성과 가져오기 실패 정책

|충돌 사례|처리와 이유|
|---|---|
|food를 두 번 등록하거나 빈 이름 입력|등록 거절로 중복과 공백 이름 방지|
|기존 지출이 food를 참조하는데 삭제 요청|삭제 거절. 먼저 거래의 카테고리를 변경해야 과거 집계가 유지됨|
|월세 반복 규칙만 rent를 참조|아직 거래가 없어도 삭제 거절. 다음 달 생성 시 참조 오류 방지|
|마지막 카테고리 삭제|거절. 다음 실행에서 기본 목록으로 초기화되는 상황 방지|
|다른 명령 실행 중 삭제|잠금 충돌로 거절. 기존 명령이 끝난 뒤 참조 상태를 다시 검사|

CSV 가져오기는 **부분 성공을 허용하지 않습니다**. 예를 들어 99건이 정상이고 마지막 거래 금액이 0이면 앞의 99건도 반영되지 않습니다. 미등록 카테고리, 헤더 누락, 잘못된 인코딩, 열 개수 불일치도 전체 취소합니다. 헤더만 정상인 파일은 0건 성공입니다. 같은 파일을 재입력하면 새 ID가 발급되므로 성공 여부를 먼저 확인하세요.

## 모듈 구조와 클래스별 책임

```text
__main__.py → cli.py (Parser, main, execute, dispatch)
                ├─ service.py (BudgetService) → storage.py (Repository)
                └─ storage.py (장부 초기화, 잠금, 백업)
공통 데이터 모델 및 값 검증 → model.py (Transaction, day, positive)
```

|클래스|책임과 경계|분리 이유와 변경 사례|
|---|---|---|
|cli.Parser|명령과 옵션을 해석해 Namespace를 만든다. 금액 합산은 서비스에서 처리한다.|옵션 별칭을 추가할 때 거래 계산을 수정할 필요가 없다.|
|model.Transaction|한 거래의 필드와 유효성 규칙을 가진 불변 dataclass다. 등록 목록 조회는 서비스가 맡는다.|입력 경로가 CSV, 콘솔, 저장 파일 중 무엇이든 날짜와 금액 규칙을 재사용한다.|
|storage.Repository|파일 생성, 거래 순회, 안전한 교체와 백업을 맡는다. 지출 순위에는 관여하지 않는다.|임시 파일 기록 방법이 바뀌어도 예산 계산을 그대로 쓸 수 있다.|
|service.BudgetService|주입받은 Repository로 거래를 읽고 카테고리 참조, 검색, 예산, 집계 정책을 적용한다. CSV 변환도 여기서 조율한다.|여러 거래를 비교해야 하는 규칙을 한 거래의 모델에서 분리했다. 지출 순위 기준을 바꿔도 JSONL 구조가 유지된다.|

예를 들어 update에서 CLI는 전달된 필드만 추립니다. BudgetService.change는 ID를 찾고 dataclasses.replace로 새 Transaction을 만들어 값 검증을 거칩니다. 이후 서비스가 등록 카테고리인지 확인하고 Repository.save가 결과를 기록합니다. delete는 같은 경로에서 대상 행만 건너뜁니다.

## update/delete의 동시 수정 충돌과 백업 복구

**원자적 교체와 동시 접근 제어는 각각 다른 오류를 막습니다.** 두 프로세스가 같은 원본을 읽고 각각 수정과 삭제를 수행하면 마지막 파일 교체가 먼저 끝난 변경을 지울 수 있습니다. storage.ledger_lock은 장부 폴더 아래 .budget.lock 디렉터리를 mkdir로 선점합니다. 초기화부터 검증, 교체까지 잠금을 유지하며 두 번째 명령은 종료 코드 4로 중단됩니다. 첫 작업이 끝나면 list로 최신 ID와 금액을 확인하고 다시 요청하세요. 대화형 입력 중에는 조회와 백업도 대기 없이 거절됩니다.

Repository.save는 같은 폴더의 임시 파일에 한 행씩 기록합니다. 없는 ID, 검증 실패, 디스크 쓰기 실패가 발생하면 교체 전에 중단합니다. 정상 기록 후 flush와 fsync를 거쳐 os.replace로 교체합니다. 이 보장은 파일 하나에 적용되며 외부 편집기나 잠금을 무시하는 프로그램까지 막지 못합니다. 강제 종료 후 잠금이 남으면 해당 장부를 사용하는 프로세스가 모두 끝났는지 확인한 뒤에만 빈 .budget.lock 폴더를 제거하세요.

**잘못된 수정·삭제 복구 절차**

1. 중요한 update/delete 직전에 `python -m budget_app backup`을 실행하고 출력된 ZIP 경로를 보관합니다. 백업은 수동입니다.
2. 잘못된 ID를 삭제한 경우 추가 쓰기를 멈추고 현재 상태도 별도로 백업합니다.
3. 삭제 전 ZIP을 새 폴더에 풉니다. 아래 예시의 파일명을 실제 백업명으로 바꾸세요.
4. list와 summary로 원래 거래 ID와 잔액을 확인합니다. 복원 폴더를 이후 장부로 지정하면 원본과 비교할 수 있습니다. 백업 이후의 정상 거래는 별도로 대조해야 합니다.

```sh
python -m zipfile -e data/backup-20240131-153000-000001.zip restored
python -m budget_app -data-dir restored list
python -m budget_app -data-dir restored summary -month 2024-01
```

## 공통 기능을 데코레이터로 분리한 이유

`@guarded`는 main을 감싸서 파싱부터 파일 처리까지 발생한 예외를 stderr 안내와 종료 코드로 변환합니다. `@timed`는 파싱 후 execute를 감싸고 finally에서 성공과 실패 모두의 소요 시간을 측정합니다. 명령마다 try/except와 시간 측정을 복사할 때 생기는 누락을 막습니다. 두 데코레이터는 functools.wraps로 원래 함수의 이름과 설명을 유지합니다.

```sh
python -m budget_app summary -month 2024-01 -verbose
```

표준 출력에는 요약이, 표준 오류에는 예를 들어 `[로그] summary 성공 2.3ms`가 표시됩니다. 시간은 실행마다 다릅니다. 로그에는 메모·금액·태그를 넣지 않습니다. 이후 파일 로그가 필요하면 timed의 출력 부분만 로거로 교체할 수 있습니다. 파싱 실패는 execute에 진입하기 전이므로 시간 로그가 없습니다.

공통 검증은 day, positive와 Transaction에 두었습니다. CSV의 각 행처럼 CLI 밖에서도 실행해야 하며 오류가 난 행 번호는 호출부가 알고 있기 때문입니다. 같은 이유로 카테고리 존재 여부는 현재 장부에 접근하는 BudgetService.check에서 검사합니다.

|종료 코드|의미와 해결 방법|
|---|---|
|0|성공 또는 도움말|
|1|예상 밖 오류. 장부 보존 후 백업과 비교|
|2|입력·데이터 형식 오류. 날짜, 양수, ID, CSV 헤더 등 확인|
|3|파일 시스템 오류. 경로, 권한, 여유 공간 확인|
|4|장부 사용 중. 기존 작업 완료 후 재조회|
|130|입력 중단. 명령 재실행|

## 타입 힌트와 정적 검사

```python
from budget_app.model import positive
from budget_app.service import BudgetService

def remaining(service: BudgetService, raw: str) -> int | None:
    budget = service.budget("2024-01")  # int | None
    if budget is None:
        return None
    return budget - positive(raw)      # str | int → int
```

반환형만 읽어도 예산 미설정(None)과 잔액 0을 구분할 수 있어 가독성이 높아집니다. 정적 검사기는 None 확인 없이 뺄셈하거나 문자열 raw를 그대로 빼는 실수를 실행 전에 지적할 수 있습니다. 타입 힌트 자체는 실행 중 음수나 잘못된 날짜를 차단하지 않으므로 positive와 day가 실제 값을 검사합니다. Repository.transactions의 Iterator[Transaction]은 한 번씩 순회한다는 계약을 보여 주며 리스트처럼 인덱싱하는 실수도 정적 검사 대상입니다.

## JSONL과 CSV의 장단점 및 선택 근거

|비교 기준|JSONL|CSV|
|---|---|---|
|자료형|숫자와 문자열을 구분하고 행마다 키를 기록|기본적으로 문자열을 읽으므로 금액 변환이 필요|
|구조 변경|선택 키를 행별로 생략 가능. 모델도 새 키를 수용하도록 수정해야 함|공통 헤더와 열 개수를 함께 관리해야 함|
|크기와 호환성|키 반복으로 용량이 커질 수 있음|헤더 한 번으로 간결하며 스프레드시트에서 열기 쉬움|
|순차 처리|물리적 한 줄이 한 객체라 손상 위치 추적이 쉬움|순차 처리가 가능하나 인용된 줄바꿈과 쉼표는 csv 모듈로 해석해야 함|

내부 저장은 ID와 정수 금액을 보존하고 줄 단위로 검증하기 쉬운 JSONL을 선택했습니다. 외부 교환은 표 계산 도구와 호환되는 CSV를 선택했습니다. CSV에는 ID와 예산·규칙이 없어서 전체 장부 복구에는 JSONL 백업을 사용합니다.

## 스트리밍의 효과와 조회 병목

Repository.transactions는 yield로 한 건씩 반환합니다. search와 export는 결과를 순차 전달하고 summary는 지출 카테고리 수 K에 비례하는 집계 공간을 씁니다. import와 update/delete도 행 단위로 기록하지만 원본을 다시 쓰므로 기존 거래 N건에 대해 O(N) 시간과 새 파일 공간이 필요합니다.

최신순 list와 search는 입력 순서가 날짜순이라는 보장이 없어 전체 N건을 검사합니다. newest는 일치한 M건을 표준 sqlite3 임시 DB에 넣고 날짜와 삽입 순서로 정렬합니다. 전체 정렬 비용은 일반적으로 O(M log M)이며 임시 디스크 공간이 필요합니다. 연결이 닫히면 임시 DB도 없어집니다.

예를 들어 100만 건에서 최신 20건만 출력해도 현재는 100만 건을 검사합니다. 이는 연산량 예시입니다. 반복 조회가 많다면 날짜와 등록 순번을 내림차순으로 정렬한 영구 보조 색인을 검토할 수 있습니다. 날짜 범위 조회는 색인을 찾는 O(log N)과 결과 R건을 읽는 O(R)로 줄일 수 있습니다. 다만 수정·삭제 후 파일 위치가 바뀌므로 색인 재구축 비용과 원본 일치 여부를 관리해야 합니다. 현재 버전은 영구 색인을 유지하지 않습니다.

## 검증 방법

```sh
python -m unittest -v
```

테스트는 임시 폴더에서 CLI를 별도 프로세스로 실행합니다. test_concurrent_change는 잠금 중 수정·삭제가 원본을 보존하는지, test_restore_after_delete는 삭제 전 백업에서 거래가 복구되는지, test_codes_and_logs는 오류별 종료 코드와 로그 출력 위치를 확인합니다.
