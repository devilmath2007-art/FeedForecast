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

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "oracle_v4"

# V3 데이터 읽기
orders = pd.read_csv(DATA_DIR / "orders.csv")
items = pd.read_csv(DATA_DIR / "order_items.csv")
farms = pd.read_csv(DATA_DIR / "farms.csv")
products = pd.read_csv(DATA_DIR / "products.csv")

# 주문 정보 결합
df = orders.merge(
    items, on="order_id",
    validate="one_to_many"
)

# 확정 주문만 선택
df = df[df["order_status"] == "CONFIRMED"].copy()

# 농가 및 상품 정보 결합
df = df.merge(
    farms[["farm_id", "business_id", "farm_name"]],
    on="farm_id",
    validate="many_to_one"
)

df = df.merge(
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    validate="many_to_one"
)

# 날짜형 변환
df["date"] = pd.to_datetime(
    df["ordered_at"]
).dt.normalize()

# 농가별, 상품별 집계 기준
keys = [
    "business_id", "farm_id", "farm_name",
    "product_id", "product_name"
]

# 같은 날 주문한 수량 합산
daily = df.groupby(
    keys + ["date"],
    as_index=False
)["ordered_qty_kg"].sum()

# 날짜 순서대로 정렬
daily = daily.sort_values(
    keys + ["date"]
)

# 이전 주문과의 날짜 차이
daily["interval"] = (
    daily.groupby(keys)["date"].diff().dt.days
)

# 농가별, 상품별 평균 계산
result = daily.groupby(
    keys, as_index=False
).agg(
    interval_mean=("interval", "mean"),
    qty_mean=("ordered_qty_kg", "mean"),
    qty_total=("ordered_qty_kg", "sum")
)

# 주문 간격을 기준으로 하루 주문량 환산
result["daily_qty_est"] = (
    result["qty_mean"] / result["interval_mean"]
)

# 농가별 분석 결과
print("\n농가별 주문 간격 및 주문량")
print(result.to_string(index=False))

# 상품별 상관관계 분석
print("\n상품별 주문 간격과 평균 주문량의 상관계수")

for name, group in result.groupby("product_name"):

    correlation = group["interval_mean"].corr(
        group["qty_mean"]
    )

    print(
        f"{name}: {correlation:.4f}"
        f" (농가 수: {len(group)})"
    )

# 전체 주문량 검증
print(
    "\n전체 주문량:",
    f"{result['qty_total'].sum():,.2f} kg"
)

# 상품별 산점도
for name, group in result.groupby("product_name"):

    plt.figure(figsize=(10, 6))

    plt.scatter(
        group["interval_mean"],
        group["qty_mean"],
        s=65,
        alpha=0.7
    )

    plt.title(f"{name} - 주문 간격과 주문량의 관계")
    plt.xlabel("평균 주문 간격(일)")
    plt.ylabel("평균 주문량(kg)")
    plt.grid(alpha=0.3)
    plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'07_order_interval_quantity_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
