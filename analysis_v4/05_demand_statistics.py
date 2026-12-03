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