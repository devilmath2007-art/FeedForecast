# 05_demand_statistics 학습용 샘플

## 목적과 분석 순서

대상 파일은 `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` 하나다. 입력에 기록된 V4 일별 확정 주문 수요를 사업자·상품별로 요약해 규모·변동성·0kg 관측 비중을 비교한다. 기존 주석의 “AI 학습용 데이터”는 입력 자료 용도 설명이며 이 파일에서 모델 학습을 한다는 뜻이 아니다.

표시 설정 → 프로젝트 경로 → 일별 df와 products 읽기 → 상품명 결합 → groupby/agg → cv와 zero_rate → 콘솔 출력 순서다. 앞 단계의 변수를 다음 단계가 사용한다. 함수로 감싼 실행 진입점이나 if __name__ 조건이 없어 import 시에도 최상위 코드가 실행된다. 이 작업에서는 실행/import하지 않았다.

## 실제 라이브러리·함수 분류와 사용 목적

실제로 import한 것은 pandas와 pathlib.Path뿐이다. 아래는 수정 후 실제 소스의 줄 번호다. 검증용 ast/tokenize/compile은 대상 분석 파일의 라이브러리가 아니다.

|항목|분류|입력·반환 및 목적|실제 줄|
|---|---|---|---|
|pandas as pd|외부 라이브러리|CSV·결합·그룹 통계·표시|7|
|pathlib.Path|표준 라이브러리 클래스|소스 기준 경로 구성|9|
|pd.set_option|라이브러리 함수|옵션명·설정값 → None|14|
|str.format|메서드 참조|숫자 표시 함수로 지정; 이 줄에서 직접 호출하지 않음|18|
|Path / resolve / parent|생성자·메서드·속성|소스 경로 → Path; parent는 속성|23|
|pd.read_csv|라이브러리 함수|수요 CSV 경로·parse_dates → df|29|
|pd.read_csv|라이브러리 함수|상품 CSV 경로 → products|37|
|pd.merge|라이브러리 함수|두 표·복합 키·결합 규약 → 결합 df|46|
|DataFrame.groupby|표 메서드|그룹 키·as_index → DataFrameGroupBy|58|
|DataFrameGroupBy.agg|집계 메서드|이름 있는 집계 정의 → statistics|61|
|count/sum/mean/std/min/max/median|agg 집계 이름|유효 수요 관측의 기초 통계|63|
|lambda x: (x == 0).sum()|사용자 작성 익명 함수|그룹별 수요 Series → 0kg 관측 개수|78|
|Series.sum|익명 함수 내부 메서드|참/거짓 Series → 참 개수|78|
|DataFrame.to_string|표 메서드|index=False → 결과 문자열|100|
|print|내장 함수|제목/문자열 표 → 콘솔 출력·None|99|

.parent, 열 인덱싱과 벡터 나눗셈은 함수가 아닌 속성/연산이다. count 등 집계 이름의 각 원문 줄은 아래 전체 집계 블록과 전체 소스에 빠짐없이 수록했다. 출력 print 두 호출은 99·100줄이다.

## 주요 변수·단위

|변수/열|의미|단위/형태|
|---|---|---|
|BASE_DIR|프로젝트 폴더|Path, 수량 단위 없음|
|df|일별 수요와 결합한 상품명|DataFrame; demand_kg는 kg|
|products|V4 상품 마스터|DataFrame; ID는 식별값|
|statistics|사업자·상품·상품명별 요약 결과|DataFrame|
|days|결측 아닌 수요 관측 수 n|관측 개수; 날짜가 유일할 때 관측 일수|
|total/mean/std/min/max/median|누적량/일평균/표본표준편차/최소/최대/중앙값|kg|
|zero_days|실제로 0kg인 관측 수|관측 개수|
|cv/zero_rate|평균 대비 변동/0kg 관측 비중|%|
|lambda의 x|한 그룹의 demand_kg|Series, 원소 kg|

## 수학 공식과 계산 원리

유효 관측 x₁,…,xₙ(kg)에 대해 n=count, total=Σxᵢ, mean=x̄=Σxᵢ/n이다. std=s=√[Σ(xᵢ−x̄)²/(n−1)]는 기본 ddof=1을 사용하는 표본표준편차다. 표본분산 s²의 단위는 kg²이고 s는 kg다. 이 파일은 분산 열을 별도로 생성하지 않는다. n≤1이면 std는 결측이다.

min/max는 유효 관측 범위, median은 정렬한 중앙값(짝수 개면 가운데 두 값의 평균)이다. zero_days=Σ1[xᵢ=0], cv=100s/x̄, zero_rate=100·zero_days/n이다. count는 결측을 제외하고 실제0은 포함한다. 기본 sum은 빈/전부 결측 그룹에서0이 될 수 있으므로 total=0만으로 실제 무주문을 단정하면 안 된다. groupby는 기본적으로 결측 그룹 키를 제외한다.

평균0/아주 작은 평균에서 cv 해석은 불안정하며 기존 코드는 분모0·결측을 별도 처리하지 않는다. zero_rate의 days=0도 별도 방어가 없다. CSV를 재분석하지 않았으므로 이런 경계값의 실제 등장 여부를 이 작업만으로 단정하지 않는다.

설명용 가상 예시(프로젝트 실제 결과 아님): [0,10,20]kg면 n=3, total=30kg, mean=10kg, 표본분산=100kg², std=10kg, median=10kg, cv=100%, zero_days=1, zero_rate≈33.33%다. 공식 설명을 위한 수치이며 이번 분석 실행 결과가 아니다.

## 실제 호출부 전체 코드와 추가 주석

아래 블록은 검증된 실제 소스에서 직접 추출했다. 문장·매개변수·주석·들여쓰기를 생략/단순화하지 않았다. 줄 범위는 실행 코드 기준이며 바로 앞의 기존/새 주석도 함께 읽는다.

### 출력 형식과 표시 함수

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 11~18. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

pd.set_option(option, value)는 표시 옵션을 바꾸고 None을 반환한다. display.max_columns=None은 열 표시 제한 해제, display.width=200은 표시 폭이다. 문자열 .format은 이 대입문에서 호출되는 것이 아니라 pandas가 사용할 표시용 메서드 참조다. {:,.2f}는 쉼표/소수 둘째 자리 표시일 뿐 내부 수치를 바꾸지 않는다.

```python
# 출력 형식 설정
# 표시 설정은 읽기 편한 출력 형식을 정할 뿐 수요량이나 계산 중간값을 반올림하지 않는다.
# 열 표시 제한을 해제해 사업자·상품 식별정보와 통계 지표가 생략되지 않게 한다.
pd.set_option("display.max_columns", None)
# 표시 폭을 200으로 정한다. 실제 줄바꿈은 출력 함수와 실행 환경의 영향도 받는다.
pd.set_option("display.width", 200)
# format 메서드를 표시용 함수로 지정한다. 천 단위 쉼표와 소수 둘째 자리는 출력 형식이다.
pd.options.display.float_format = "{:,.2f}".format

```

### 프로젝트 경로

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 20~23. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

Path(__file__)는 현재 소스 파일 경로를 Path로 만들고 resolve()는 확정한 Path를 반환한다. parent는 함수가 아닌 상위 폴더 속성이다. 두 번의 parent로 프로젝트 루트를 얻는다. 실행 작업 폴더가 달라도 소스 위치에 따른 동일 경로 규약을 사용한다.

```python
# 프로젝트 최상위 폴더
# resolve()로 소스 경로를 확정하고 parent 두 번으로 소스 폴더의 상위 프로젝트 폴더를 찾는다.
# BASE_DIR은 Path이며 수량 단위가 없다. 특정 컴퓨터의 고정 경로를 코드에 적지 않는다.
BASE_DIR = Path(__file__).resolve().parent.parent

```

### 일별 수요 CSV

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 25~32. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

pd.read_csv(filepath_or_buffer, parse_dates=["date"])가 DataFrame을 반환해 df에 저장한다. 입력은 V4 일별 수요이고 demand_kg는 kg 단위다. 날짜 열을 읽지만 이 파일은 기간 필터·결측 보간·누락 날짜 생성을 하지 않는다. 명시적인 ID dtype도 없다. 파일/컬럼/날짜 형식 오류를 잡는 별도 except는 없다.

```python
# AI 학습용 데이터 읽기
# df는 일별 수요 표이며 demand_kg는 사업자·상품·관측일별 확정 주문 수요량(kg)이다.
# parse_dates는 date 열을 날짜 자료형으로 읽는다. 여기서 날짜 필터나 기간 재집계를 하지는 않는다.
# 없는 날짜를 새로 만들지 않으므로 아래 days를 달력 전체 일수와 혼동하지 않는다.
df = pd.read_csv(
    BASE_DIR / "data" / "processed_v4" / "daily_demand_v4.csv",
    parse_dates=["date"]
)

```

### 상품 CSV

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 34~39. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

pd.read_csv가 V4 상품 마스터 DataFrame을 반환해 products에 저장한다. 다음 결합에서 사업자 ID·상품 ID·상품명 열만 선택한다. 열 선택은 함수 호출이 아닌 DataFrame 인덱싱이다.

```python
# 상품 정보 읽기
# products는 V4 상품 마스터 표로, 상품명은 결과를 읽기 위한 설명 정보다.
# V4 수요와 V4 상품 정보를 함께 사용하며 다른 버전의 자료를 자동 혼합하지 않는다.
products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v4" / "products.csv"
)

```

### 상품명 결합과 검증

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 41~52. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

pd.merge의 left는 df, right는 선택한 상품 설명 표다. on은 두 ID, how="left"는 수요 행 유지, validate="many_to_one"은 오른쪽 키 중복 거부다. 반환된 새 DataFrame을 df에 다시 저장한다. many_to_one이 중복 수량 증폭을 막지만 미대응 키 자체를 거부하지는 않는다. 미대응 상품명은 결측이며 이후 기본 groupby가 이를 제외할 수 있다. 예외 발생 시 프로그램이 중단되는 원래 동작을 유지한다.

```python
# 상품명 결합
# 사업자와 상품 ID를 복합 키로 사용해 다른 사업자의 상품 설명이 섞이지 않게 한다.
# left 결합은 수요 행을 기준으로 상품명을 붙이며 대응하지 않는 상품명은 결측으로 남긴다.
# many_to_one은 상품 마스터 키 중복으로 수요 행과 수량이 증폭되는 것을 거부한다.
# 결합 검증 예외를 잡는 별도 처리가 없어 잘못된 결합 상태로 다음 집계를 계속하지 않는다.
df = pd.merge(
    df,
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    how="left",
    validate="many_to_one"
)

```

### 사업자·상품별 전체 집계

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 54~79. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

df.groupby(by=[세 키], as_index=False)는 DataFrameGroupBy를 만든다. 이어지는 agg(**named_aggregations)는 이름 있는 집계 결과 DataFrame을 반환한다. 이름=(원본 열, 집계 이름 또는 함수) 구조다. count/sum/mean/std/min/max/median은 집계 이름 문자열이며 따로 import한 함수가 아니다. zero_days에는 사용자 작성 lambda를 넘긴다. 반환된 표가 statistics다.

```python
# 사업자별, 상품별 기초 통계 계산
# statistics는 입력의 전체 기간을 사업자·상품·상품명 조합별로 요약한 표다.
# as_index=False는 그룹 키를 일반 열로 남겨 결과에서 소속과 상품을 함께 확인하게 한다.
# 기본 groupby는 결측 그룹 키를 제외하므로 상품명 결합 실패 행도 집계에서 빠질 수 있다.
statistics = df.groupby(
    ["business_id", "product_id", "product_name"],
    as_index=False
).agg(
    # count는 demand_kg가 결측이 아닌 관측 수 n이다. 실제 0kg는 포함하며 날짜 중복은 검사하지 않는다.
    days=("demand_kg", "count"),
    # total은 유효 일별 수요를 더한 누적 주문량(kg)이며 포장 중량을 곱하거나 나누지 않는다.
    total=("demand_kg", "sum"),
    # mean은 유효 수요 합계 / 유효 관측 수 n으로 구하는 일평균 수요(kg)다.
    mean=("demand_kg", "mean"),
    # std의 기본 ddof=1은 표본표준편차를 뜻한다. 편차 제곱합을 n-1로 나눈 뒤 제곱근을 취하며 단위는 kg다.
    # 유효 관측이 한 개뿐이면 n-1이 0이므로 표준편차는 결측값으로 남는다.
    std=("demand_kg", "std"),
    # min과 max는 관측된 하루 수요의 최솟값과 최댓값(kg)으로 수요 범위를 보여 준다.
    min=("demand_kg", "min"),
    max=("demand_kg", "max"),
    # median은 정렬한 관측 수요의 중앙값(kg)이며 짝수 개이면 가운데 두 값의 평균이다.
    median=("demand_kg", "median"),
    # 익명 함수의 입력 x는 한 그룹의 수요 Series이고 반환값은 실제 0kg 관측의 개수다.
    # x == 0의 참 값을 합산한다. 수집되지 않은 값을 0kg로 채우는 계산은 아니다.
    zero_days=("demand_kg", lambda x: (x == 0).sum())
)

```

### 변동계수

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 81~87. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

statistics의 std와 mean Series를 같은 행끼리 나눈 후100을 곱해 cv 열에 저장한다. 직접적인 함수 호출은 아니다. 평균 규모가 다른 상품의 상대 변동을 비교한다. 평균 0/결측의 별도 방어 조건은 없으며 결측·무한대 가능성을 원래대로 유지한다.

```python
# 변동계수 계산 (%)
# cv = 표본표준편차 / 평균 × 100으로 평균 대비 변동 크기를 비교하며 단위는 %다.
# 평균 규모가 다른 상품의 상대 변동 비교에 쓰지만 평균이 0이거나 작으면 해석에 주의해야 한다.
# 평균 0과 결측을 막는 별도 조건문은 없으므로 기존 연산의 결측값·무한대 가능성을 그대로 둔다.
statistics["cv"] = (
                           statistics["std"] / statistics["mean"]
                   ) * 100

```

### 0kg 관측 비율

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 89~94. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

zero_days / days ×100을 zero_rate 열에 저장한다. days는 demand_kg의 유효 관측 수이지 날짜 간격이 아니다. 중복 날짜가 있으면 이를 관측 일수로 해석하는 데 한계가 있다. 분모 0을 별도로 처리하지 않는다.

```python
# 주문이 없는 날짜의 비율 (%)
# zero_rate = 실제 0kg 관측 수 / 유효 수요 관측 수 × 100으로 무주문 관측의 비중(%)을 구한다.
# days가 0인 경우를 따로 처리하지 않는다. 결측과 0kg는 같은 의미가 아니다.
statistics["zero_rate"] = (
                                  statistics["zero_days"] / statistics["days"]
                          ) * 100

```

### 콘솔 결과

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py` · 실행 코드 줄 96~100. 바로 앞 설명 주석을 포함한 완전한 해당 문장/블록이다.

DataFrame.to_string(index=False)는 행 번호 없는 문자열 표를 반환한다. print는 제목과 문자열을 콘솔에 출력하고 None을 반환한다. 최종 statistics를 return하거나 CSV로 저장하는 함수는 없다. 따라서 이 작업은 해당 모듈을 import하지 않고 구문 분석/컴파일만 수행한다.

```python
# 분석 결과 출력
# to_string(index=False)은 계산과 무관한 행 번호를 숨긴 문자열 표를 만든다.
# print는 콘솔에 제목과 표를 출력하고 None을 반환한다. 통계 결과를 파일에 쓰거나 모델로 전달하지 않는다.
print("\n사업자별, 상품별 기초 통계")
print(statistics.to_string(index=False))
```

## 사용자 정의 함수와 호출 관계

이 파일에는 이름 있는 def/async def 함수와 클래스가 없다. 새 함수를 만들지 않았다. 사용자 작성 익명 함수는 78줄의 lambda 하나다. 다음은 추가한 주석과 **원래 집계 인수 한 줄 전체**다. 독립 실행 문장이 아니며 위 groupby/agg 전체 블록 안에서 사용된다.

```python
    # 익명 함수의 입력 x는 한 그룹의 수요 Series이고 반환값은 실제 0kg 관측의 개수다.
    # x == 0의 참 값을 합산한다. 수집되지 않은 값을 0kg로 채우는 계산은 아니다.
    zero_days=("demand_kg", lambda x: (x == 0).sum())

```

입력 x는 그룹의 수요 Series, x==0은 참/거짓 Series, .sum()의 반환은 실제0 관측 개수다. agg에 함수를 전달하면 pandas가 각 그룹의 x로 호출해 zero_days 열을 모은다.

호출 관계: 최상위 → read_csv 두 번 → merge → groupby → agg → 집계 이름들과 lambda → Boolean Series.sum → cv/zero_rate 열 연산 → to_string → print. Path/resolve와 표시 옵션은 앞단을 준비한다. 최종 statistics는 최상위 변수이며 API 반환값이 아니다.

## 함수 밖 주요 분석 코드: 수정 후 실제 파일 전체

아래는 실제 파일 전체이며 행 번호 접두사를 붙이거나 코드를 생략하지 않았다.

```python
# 학습 안내: V4 일별 확정 주문 수요를 사업자·상품별로 요약하는 기술통계 분석 파일이다.
# 실행 흐름은 출력 설정 → 경로 결정 → CSV 읽기 → 상품명 결합 → 그룹 통계 → 비율 계산 → 콘솔 출력이다.
# 모델 학습·예측·결과 파일 저장은 하지 않으며 입력에 기록된 전체 관측기간의 수요를 설명한다.
# 실행 진입점 조건이 없어 이 파일을 실행하거나 import하면 아래 최상위 코드가 순서대로 수행된다.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
# pandas는 CSV를 표로 읽고 결합·그룹 집계·결과 표시를 하기 위해 사용한다.
import pandas as pd
# Path는 현재 작업 폴더와 무관하게 이 소스의 위치에서 자료 경로를 찾기 위해 사용한다.
from pathlib import Path

# 출력 형식 설정
# 표시 설정은 읽기 편한 출력 형식을 정할 뿐 수요량이나 계산 중간값을 반올림하지 않는다.
# 열 표시 제한을 해제해 사업자·상품 식별정보와 통계 지표가 생략되지 않게 한다.
pd.set_option("display.max_columns", None)
# 표시 폭을 200으로 정한다. 실제 줄바꿈은 출력 함수와 실행 환경의 영향도 받는다.
pd.set_option("display.width", 200)
# format 메서드를 표시용 함수로 지정한다. 천 단위 쉼표와 소수 둘째 자리는 출력 형식이다.
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트 최상위 폴더
# resolve()로 소스 경로를 확정하고 parent 두 번으로 소스 폴더의 상위 프로젝트 폴더를 찾는다.
# BASE_DIR은 Path이며 수량 단위가 없다. 특정 컴퓨터의 고정 경로를 코드에 적지 않는다.
BASE_DIR = Path(__file__).resolve().parent.parent

# AI 학습용 데이터 읽기
# df는 일별 수요 표이며 demand_kg는 사업자·상품·관측일별 확정 주문 수요량(kg)이다.
# parse_dates는 date 열을 날짜 자료형으로 읽는다. 여기서 날짜 필터나 기간 재집계를 하지는 않는다.
# 없는 날짜를 새로 만들지 않으므로 아래 days를 달력 전체 일수와 혼동하지 않는다.
df = pd.read_csv(
    BASE_DIR / "data" / "processed_v4" / "daily_demand_v4.csv",
    parse_dates=["date"]
)

# 상품 정보 읽기
# products는 V4 상품 마스터 표로, 상품명은 결과를 읽기 위한 설명 정보다.
# V4 수요와 V4 상품 정보를 함께 사용하며 다른 버전의 자료를 자동 혼합하지 않는다.
products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v4" / "products.csv"
)

# 상품명 결합
# 사업자와 상품 ID를 복합 키로 사용해 다른 사업자의 상품 설명이 섞이지 않게 한다.
# left 결합은 수요 행을 기준으로 상품명을 붙이며 대응하지 않는 상품명은 결측으로 남긴다.
# many_to_one은 상품 마스터 키 중복으로 수요 행과 수량이 증폭되는 것을 거부한다.
# 결합 검증 예외를 잡는 별도 처리가 없어 잘못된 결합 상태로 다음 집계를 계속하지 않는다.
df = pd.merge(
    df,
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    how="left",
    validate="many_to_one"
)

# 사업자별, 상품별 기초 통계 계산
# statistics는 입력의 전체 기간을 사업자·상품·상품명 조합별로 요약한 표다.
# as_index=False는 그룹 키를 일반 열로 남겨 결과에서 소속과 상품을 함께 확인하게 한다.
# 기본 groupby는 결측 그룹 키를 제외하므로 상품명 결합 실패 행도 집계에서 빠질 수 있다.
statistics = df.groupby(
    ["business_id", "product_id", "product_name"],
    as_index=False
).agg(
    # count는 demand_kg가 결측이 아닌 관측 수 n이다. 실제 0kg는 포함하며 날짜 중복은 검사하지 않는다.
    days=("demand_kg", "count"),
    # total은 유효 일별 수요를 더한 누적 주문량(kg)이며 포장 중량을 곱하거나 나누지 않는다.
    total=("demand_kg", "sum"),
    # mean은 유효 수요 합계 / 유효 관측 수 n으로 구하는 일평균 수요(kg)다.
    mean=("demand_kg", "mean"),
    # std의 기본 ddof=1은 표본표준편차를 뜻한다. 편차 제곱합을 n-1로 나눈 뒤 제곱근을 취하며 단위는 kg다.
    # 유효 관측이 한 개뿐이면 n-1이 0이므로 표준편차는 결측값으로 남는다.
    std=("demand_kg", "std"),
    # min과 max는 관측된 하루 수요의 최솟값과 최댓값(kg)으로 수요 범위를 보여 준다.
    min=("demand_kg", "min"),
    max=("demand_kg", "max"),
    # median은 정렬한 관측 수요의 중앙값(kg)이며 짝수 개이면 가운데 두 값의 평균이다.
    median=("demand_kg", "median"),
    # 익명 함수의 입력 x는 한 그룹의 수요 Series이고 반환값은 실제 0kg 관측의 개수다.
    # x == 0의 참 값을 합산한다. 수집되지 않은 값을 0kg로 채우는 계산은 아니다.
    zero_days=("demand_kg", lambda x: (x == 0).sum())
)

# 변동계수 계산 (%)
# cv = 표본표준편차 / 평균 × 100으로 평균 대비 변동 크기를 비교하며 단위는 %다.
# 평균 규모가 다른 상품의 상대 변동 비교에 쓰지만 평균이 0이거나 작으면 해석에 주의해야 한다.
# 평균 0과 결측을 막는 별도 조건문은 없으므로 기존 연산의 결측값·무한대 가능성을 그대로 둔다.
statistics["cv"] = (
                           statistics["std"] / statistics["mean"]
                   ) * 100

# 주문이 없는 날짜의 비율 (%)
# zero_rate = 실제 0kg 관측 수 / 유효 수요 관측 수 × 100으로 무주문 관측의 비중(%)을 구한다.
# days가 0인 경우를 따로 처리하지 않는다. 결측과 0kg는 같은 의미가 아니다.
statistics["zero_rate"] = (
                                  statistics["zero_days"] / statistics["days"]
                          ) * 100

# 분석 결과 출력
# to_string(index=False)은 계산과 무관한 행 번호를 숨긴 문자열 표를 만든다.
# print는 콘솔에 제목과 표를 출력하고 None을 반환한다. 통계 결과를 파일에 쓰거나 모델로 전달하지 않는다.
print("\n사업자별, 상품별 기초 통계")
print(statistics.to_string(index=False))
```

## 기존 동작·한계 및 파일 연결

이 파일은 입력 날짜 중복/연속성/완료일을 새로 검증하지 않는다. 날짜를 읽지만 기간 선택·예측·모델 학습은 하지 않는다. ID dtype 추론, 상품명 결합 실패 시 그룹 제외, 평균0/NULL 처리 등 기존 특성도 수정하지 않았다. 데이터 인증이나 현장 예측 성능 검증을 대신하지 않는다.

실제 소스: `C:\PythonStudy\FeedForecast\analysis_v4\05_demand_statistics.py`. 동일 바이트 사본: `C:\PythonStudy\FeedForecast\study_materials\sample\05_demand_statistics_commented.py`. 검증 보고서: `C:\PythonStudy\FeedForecast\study_materials\sample\validation_report.md`. Python 파일은 UTF-8/BOM 없음·CRLF·마지막 개행 없음 그대로다. Markdown 비교에서만 CRLF→LF를 허용하고 공백/들여쓰기/문자열 차이는 허용하지 않는다. 다른 Python 파일과 전체 교재 작업은 시작하지 않았다.
