# 학습 안내: 선택 사업자·상품의 일별 주문 시계열과7/30 관측 이동평균을 탐색한다.
# 학습 관점: 후행 이동평균 / 관측 창·결측 / 예측과 기술통계 구분.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
pd.options.display.float_format = "{:,.2f}".format

# 그래프 한글 설정
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# 분석 대상 선택
BUSINESS_ID = 1
PRODUCT_CODE = "P002-G"
RECENT_DAYS = 90

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent

# 전처리 완료된 일별 주문량 데이터 읽기
df = pd.read_csv(
    BASE_DIR / "data" / "processed_v4" / "daily_demand_v4.csv",
    parse_dates=["date"]
)

# 상품 정보 읽기
products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v4" / "products.csv"
)

# 상품 ID는 지정한 사업자·상품 코드에서 찾는다. 매칭이 없으면 iloc[0]에서 예외가 나며 임의 다른 상품을 쓰지 않는다.
PRODUCT_ID=int(products.loc[(products.business_id==BUSINESS_ID)&(products.product_code==PRODUCT_CODE),"product_id"].iloc[0])

# 선택한 사업자와 상품의 데이터 추출
target = df[
    (df["business_id"] == BUSINESS_ID)
    & (df["product_id"] == PRODUCT_ID)
].copy()

if target.empty:
    raise ValueError("사업자와 상품 정보를 확인하세요.")

# 상품명 확인
product_name = products.loc[
    (products["business_id"] == BUSINESS_ID)
    & (products["product_id"] == PRODUCT_ID),
    "product_name"
].iloc[0]

# 날짜 순서대로 정렬
target = target.sort_values("date").reset_index(drop=True)

# 7일 이동평균
# rolling(7).mean은 현재 관측을 포함한 최근7개 행의 평균(kg)이다. 날짜 연속성이 있어야7일 평균으로 해석할 수 있다.
# 기본 최소 관측 수가 창 길이여서 초기 구간은 NaN이다. 추세 평활용이며 여기서는 미래 예측을 평가하지 않는다.
target["ma7"] = target["demand_kg"].rolling(7).mean()

# 30일 이동평균
target["ma30"] = target["demand_kg"].rolling(30).mean()

# 분석 대상 확인
print("\n분석 대상")
print("사업자:", BUSINESS_ID)
print("상품:", product_name)
print("전체 데이터 수:", len(target))
print("분석 시작일:", target["date"].min().date())
print("분석 종료일:", target["date"].max().date())

# 일별 주문량과 이동평균 기초 통계
print("\n이동평균 기초 통계")

statistics = target[
    ["demand_kg", "ma7", "ma30"]
].agg(["count", "mean", "std", "min", "max"]).T

# 표본표준편차/평균×100(%)이다. 이동평균은 평활로 분산이 줄 수 있지만 서로 다른 유효 관측 수를 확인해야 한다.
statistics["cv"] = (
    statistics["std"] / statistics["mean"]
) * 100

print(statistics)

# 최근 10일 데이터
print("\n최근 10일 주문량 및 이동평균")
print(target[
    ["date", "demand_kg", "ma7", "ma30"]
].tail(10).to_string(index=False))

# ---------------------------------------
# 그래프 1. 전체 5년 시계열
# ---------------------------------------

plt.figure(figsize=(15, 6))

plt.plot(
    target["date"],
    target["demand_kg"],
    label="일별 주문량",
    color="gray",
    alpha=0.25
)

plt.plot(
    target["date"],
    target["ma7"],
    label="7일 이동평균",
    color="royalblue",
    alpha=0.8
)

plt.plot(
    target["date"],
    target["ma30"],
    label="30일 이동평균",
    color="red",
    linewidth=2
)

plt.title(
    f"사업자 {BUSINESS_ID} - {product_name} 전체 주문량"
)

plt.xlabel("날짜")
plt.ylabel("주문량(kg)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 2. 최근 90일 시계열
# ---------------------------------------

# 최근 표시구간을 잘라도 이동평균은 전체 과거에서 먼저 계산해 구간 앞의 관측 이력을 잃지 않는다.
recent = target.tail(RECENT_DAYS)

plt.figure(figsize=(15, 6))

plt.bar(
    recent["date"],
    recent["demand_kg"],
    label="일별 주문량",
    color="gray",
    alpha=0.35
)

plt.plot(
    recent["date"],
    recent["ma7"],
    label="7일 이동평균",
    color="royalblue",
    linewidth=2
)

plt.plot(
    recent["date"],
    recent["ma30"],
    label="30일 이동평균",
    color="red",
    linewidth=2
)

plt.title(
    f"사업자 {BUSINESS_ID} - {product_name} 최근 {RECENT_DAYS}일"
)

plt.xlabel("날짜")
plt.ylabel("주문량(kg)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'12_demand_time_series_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
