# 학습 안내: 확정 주문의 요일 효과와 농가·일 단위 동시 주문 상품 구성을 분석한다.
# 학습 관점: 요일 노출일수 보정 / 농가·일 사건 / 상품 조합 빈도.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.options.display.float_format = "{:,.2f}".format

# 그래프 한글 설정
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "oracle_v4"

# V3 데이터 읽기
orders = pd.read_csv(DATA_DIR / "orders.csv")
items = pd.read_csv(DATA_DIR / "order_items.csv")
farms = pd.read_csv(DATA_DIR / "farms.csv")
products = pd.read_csv(DATA_DIR / "products.csv")

# 주문과 주문 상세 결합
df = orders.merge(
    items,
    on="order_id",
    validate="one_to_many"
)

# 확정 주문만 선택
df = df[df["order_status"] == "CONFIRMED"].copy()

# 농가 정보 결합
df = df.merge(
    farms[["farm_id", "business_id", "farm_name"]],
    on="farm_id",
    validate="many_to_one"
)

# 상품 정보 결합
df = df.merge(
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    validate="many_to_one"
)

# 날짜형 변환
df["date"] = pd.to_datetime(
    df["ordered_at"]
).dt.normalize()

# 요일 번호와 한글 요일명
weekday_names = [
    "월", "화", "수", "목", "금", "토", "일"
]

df["weekday"] = df["date"].dt.day_of_week

# 분석 기간의 전체 날짜 생성
all_dates = pd.date_range(
    df["date"].min(),
    df["date"].max(),
    freq="D"
)

# 실제 요일별 날짜 수
# 관측기간에 각 요일이 실제 몇 번 있었는지 세어 기간 끝부분의 요일 수 차이를 보정한다.
calendar_counts = (
    pd.Series(all_dates.day_of_week)
    .value_counts()
    .sort_index()
)

# ---------------------------------------
# 1. 요일별 주문 분석
# ---------------------------------------

# order_id nunique는 상세 행 중복을 주문 건수로 중복 계상하지 않는다. total_qty는 주문 kg 합계다.
weekday_stats = df.groupby("weekday").agg(
    order_count=("order_id", "nunique"),
    total_qty=("ordered_qty_kg", "sum")
).reindex(range(7), fill_value=0)

weekday_stats["calendar_days"] = calendar_counts

# 요일별 날짜 수 차이를 보정한 평균
# 요일별 주문 건수/해당 요일 달력 일수는 하루 평균 건수이며 주문이 발생한 날만 나누는 평균과 다르다.
weekday_stats["avg_daily_orders"] = (
    weekday_stats["order_count"]
    / weekday_stats["calendar_days"]
)

weekday_stats["avg_daily_qty"] = (
    weekday_stats["total_qty"]
    / weekday_stats["calendar_days"]
)

weekday_stats.index = weekday_names

print("\n요일별 전체 주문 통계")
print(weekday_stats)

# ---------------------------------------
# 2. 상품별 요일별 주문량 분석
# ---------------------------------------

product_weekday = df.pivot_table(
    index="weekday",
    columns="product_name",
    values="ordered_qty_kg",
    aggfunc="sum",
    fill_value=0
).reindex(range(7), fill_value=0)

# 요일별 하루 평균 주문량
# 행 축 axis=0으로 같은 요일의 노출 일수에 맞춰 kg를 나눈다. 이 표의 열은 상품명 기준이다.
product_weekday = product_weekday.div(
    calendar_counts,
    axis=0
)

product_weekday.index = weekday_names

print("\n상품별 요일별 하루 평균 주문량(kg)")
print(product_weekday)

# ---------------------------------------
# 3. 농가별 상품 동시 주문 분석
# ---------------------------------------

# 동일 농가가 같은 날짜에 주문한 상품 수
farm_day = df.groupby(
    ["farm_id", "date"],
    as_index=False
).agg(
    product_count=("product_id", "nunique"),
    total_qty=("ordered_qty_kg", "sum")
)

# 주문 상품 수별 발생 건수
simultaneous = (
    farm_day["product_count"]
    .value_counts()
    .reindex(range(1, int(farm_day["product_count"].max())+1), fill_value=0)
)

# 분모는 전체 달력 일수가 아니라 주문이 발생한 농가·일 사건 수다. rate는 그중 상품 종류 수별 비중(%)이다.
simultaneous_stats = pd.DataFrame({
    "days": simultaneous,
    "rate": simultaneous / len(farm_day) * 100
})

print("\n같은 날 주문한 상품 종류 수")
print(simultaneous_stats)

# 두 종류 이상을 주문한 농가별 날짜 수
multi_days = (
    farm_day["product_count"] >= 2
).sum()

print("\n전체 농가별 주문 발생 일수:", len(farm_day))
print("두 종류 이상 동시 주문 일수:", multi_days)

print(
    f"동시 주문 비율: "
    f"{multi_days / len(farm_day) * 100:.2f}%"
)

# ---------------------------------------
# 4. 상품 조합별 주문 분석
# ---------------------------------------

# lambda는 같은 농가·일의 상품명을 집합으로 중복 제거하고 정렬·결합해 비교 가능한 조합 문자열을 만든다.
combinations = df.groupby(
    ["farm_id", "date"]
)["product_name"].agg(
    lambda x: " + ".join(sorted(set(x)))
)

combination_counts = combinations.value_counts()

print("\n상품 조합별 주문 발생 횟수")
print(combination_counts.to_string())

# ---------------------------------------
# 5. 농가별 동시 주문 비율
# ---------------------------------------

farm_day["multi_order"] = (
    farm_day["product_count"] >= 2
)

farm_stats = farm_day.groupby(
    "farm_id", as_index=False
).agg(
    order_days=("date", "count"),
    multi_days=("multi_order", "sum")
)

# 농가별 두 종류 이상 주문 사건/전체 주문 사건×100(%)이다. 성장 단계 상품 분할이 동시 주문 비중에 영향을 줄 수 있다.
farm_stats["multi_rate"] = (
    farm_stats["multi_days"]
    / farm_stats["order_days"]
) * 100

farm_stats = farm_stats.merge(
    farms[["farm_id", "farm_name"]],
    on="farm_id",
    validate="one_to_one"
)

farm_stats = farm_stats.sort_values(
    "multi_rate", ascending=False
)

print("\n농가별 동시 주문 비율")
print(farm_stats.to_string(index=False))

# 전체 주문량 검증
print(
    "\n전체 주문량:",
    f"{df['ordered_qty_kg'].sum():,.2f} kg"
)

# ---------------------------------------
# 그래프 1. 요일별 평균 주문 건수
# ---------------------------------------

plt.figure(figsize=(10, 5))

plt.bar(
    weekday_stats.index,
    weekday_stats["avg_daily_orders"]
)

plt.title("요일별 하루 평균 주문 건수")
plt.xlabel("요일")
plt.ylabel("평균 주문 건수")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 2. 상품별 요일별 주문량
# ---------------------------------------

product_weekday.plot(
    kind="bar",
    figsize=(12, 6)
)

plt.title("상품별 요일별 하루 평균 주문량")
plt.xlabel("요일")
plt.ylabel("평균 주문량(kg)")
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 3. 동시 주문 상품 수
# ---------------------------------------

plt.figure(figsize=(8, 5))

plt.bar(
    [f"{n}종" for n in simultaneous.index],
    simultaneous.values
)

plt.title("같은 날 주문한 상품 종류 수")
plt.xlabel("상품 종류 수")
plt.ylabel("농가별 주문 발생 일수")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 4. 농가별 동시 주문 비율
# ---------------------------------------

plt.figure(figsize=(15, 6))

plt.bar(
    farm_stats["farm_name"].str.extract(
        r"(F\d+)$"
    )[0],
    farm_stats["multi_rate"]
)

plt.title("농가별 두 종류 이상 동시 주문 비율")
plt.xlabel("농가")
plt.ylabel("동시 주문 비율(%)")
plt.xticks(rotation=45)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'11_order_pattern_analysis_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
