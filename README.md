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

backup은 저장 폴더에 backup-날짜-시각-마이크로초.zip을 생성합니다. 복구하려면 새 폴더에 압축을 풀고 -data-dir로 그 폴더를 지정해 list로 확인하세요. 한 저장 폴더에는 한 번에 하나의 명령만 쓰세요. 동시 쓰기 잠금은 제공하지 않습니다.

## 설계와 테스트

- model.py의 Transaction은 불변 dataclass입니다. positive(value: str | int) -> int는 입력 문자열과 저장된 정수를 검증해 계산에 사용할 정수로 변환합니다.
- storage.py의 Repository.transactions()는 Iterator[Transaction]을 반환합니다. yield로 한 건씩 전달해 전체 거래 목록을 메모리에 유지하지 않습니다. 변경 시 같은 디렉터리의 임시 파일에 순차 기록하고 fsync 후 os.replace로 교체합니다. 추가도 전체 파일을 순회하므로 거래 수에 비례해 시간이 걸립니다.
- service.py에서 조건 필터와 월 합계는 순차 처리합니다. 최신순 정렬은 표준 sqlite3의 임시 DB를 사용하고 결과를 한 행씩 반환합니다. 종료 시 임시 DB는 삭제됩니다. 대량 조회 시 임시 디스크 공간이 필요합니다.
- cli.py의 guarded 데코레이터가 오류 안내와 종료 코드를 한곳에서 처리합니다. 성공은 0, 오류는 1입니다. 도움말은 0으로 종료됩니다.

```sh
python -m unittest -v
```

테스트는 임시 폴더에서 CLI를 별도 프로세스로 실행해 영구 저장과 오류 시 원본 보존을 검사합니다.
