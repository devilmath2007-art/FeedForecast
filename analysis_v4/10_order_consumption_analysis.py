# 학습 안내: 같은 기간의 농가·상품별 확정 주문과 실제 기록 소비를 비교하고 주기 기반 물량 근사를 점검한다.
# 학습 관점: 주문 kg와 소비 kg / kg/일×일 / 상관·MAE.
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

consumption = pd.read_csv(
    DATA_DIR / "farm_daily_consumptions.csv",
    parse_dates=["usage_date"]
)

# 주문과 주문 상세 결합
df = orders.merge(
    items,
    on="order_id",
    validate="one_to_many"
)

# 확정 주문만 선택
df = df[df["order_status"] == "CONFIRMED"].copy()

# 날짜형 변환
df["date"] = pd.to_datetime(
    df["ordered_at"]
).dt.normalize()

# 분석 기간 설정
start_date = df["date"].min()
end_date = df["date"].max()
# 최초~최종 확정 주문일을 양끝 포함한 기간으로 삼는다. 주문이 없는 날도 일평균 주문의 분모에 포함한다.
total_days = (end_date - start_date).days + 1

keys = ["farm_id", "product_id"]

# 농가별 상품별 일별 주문량 집계
daily = df.groupby(
    keys + ["date"],
    as_index=False
)["ordered_qty_kg"].sum()

daily = daily.sort_values(keys + ["date"])

# 주문 간격 계산
daily["interval"] = (
    daily.groupby(keys)["date"].diff().dt.days
)

# 농가별 주문 통계
order_stats = daily.groupby(
    keys,
    as_index=False
).agg(
    interval_mean=("interval", "mean"),
    qty_mean=("ordered_qty_kg", "mean"),
    order_total=("ordered_qty_kg", "sum")
)

# 전체 기간 기준 하루 평균 주문량
order_stats["daily_order_mean"] = (
    order_stats["order_total"] / total_days
)

# 소비량 데이터의 분석 기간 일치
consumption = consumption[
    consumption["usage_date"].between(
        start_date, end_date
    )
].copy()

# 소비량 중복 데이터 확인
# 소비의 농가·상품·일 키 중복은 소비량 합계를 증폭시키므로 예외로 거부한다.
if consumption.duplicated(
    keys + ["usage_date"]
).any():
    raise ValueError("소비량 중복 데이터 발견")

# 농가별 상품별 소비량 집계
consumption_stats = consumption.groupby(
    keys,
    as_index=False
).agg(
    consumption_days=("usage_date", "nunique"),
    consumption_total=("consumed_kg", "sum"),
    daily_consumption_mean=("consumed_kg", "mean")
)

# 주문량과 소비량 결합
result = order_stats.merge(
    consumption_stats,
    on=keys,
    how="left",
    validate="one_to_one"
)

# 소비량 데이터 누락 확인
# 선택된 각 조합의 소비 관측 일수가 분석기간과 같아야 한다. 누락을0소비로 채우지 않는다.
if not result["consumption_days"].eq(total_days).all():
    raise ValueError("소비량 데이터 기간 불일치")

# 농가 정보 결합
result = result.merge(
    farms[["farm_id", "business_id", "farm_name"]],
    on="farm_id",
    validate="many_to_one"
)

# 상품 정보 결합
result = result.merge(
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    validate="many_to_one"
)

# 주문량과 소비량의 차이
# 주문 합계-소비 합계(kg)는 두 흐름의 차이이며 초기 재고·출고 이력 없이 실제 재고 잔량으로 볼 수 없다.
result["difference_kg"] = (
    result["order_total"]
    - result["consumption_total"]
)

# 소비량 대비 주문량 차이 비율
# 소비 대비 차이%=100×차이/소비합계다. 소비0을 NaN으로 바꿔 분모0을 피한다.
result["difference_rate"] = (
    result["difference_kg"]
    / result["consumption_total"].replace(0, float("nan"))
) * 100

# 하루 소비량과 주문 간격으로 1회 주문량 추정
# kg/일 소비평균×평균 간격 일로1회 주문 kg를 근사한다. 미래 실제 주문을 맞히는 별도 백테스트는 아니다.
result["expected_order_qty"] = (
    result["daily_consumption_mean"]
    * result["interval_mean"]
)

# 실제 평균 주문량과 추정 주문량의 차이
result["order_error"] = (
    result["qty_mean"]
    - result["expected_order_qty"]
)

# 농가별 분석 결과
columns = [
    "farm_id",
    "product_name",
    "interval_mean",
    "daily_order_mean",
    "daily_consumption_mean",
    "qty_mean",
    "expected_order_qty",
    "difference_rate"
]

print("\n농가별 주문량과 소비량 비교")
print(result[columns].to_string(index=False))

# 상품별 상관관계와 주문량 추정 오차
print("\n상품별 분석 결과")

for name, group in result.groupby("product_name"):

    r = group["daily_order_mean"].corr(
        group["daily_consumption_mean"]
    )

    # MAE=평균 |실제 평균 주문량-근사 주문량|로 농가별 오차 크기를 kg로 요약한다.
    mae = group["order_error"].abs().mean()

    print(f"\n[{name}]")
    print(f"주문량과 소비량 상관계수: {r:.6f}")
    print(f"1회 평균 주문량 추정 MAE: {mae:,.2f} kg")

    print(
        f"전체 주문량: "
        f"{group['order_total'].sum():,.2f} kg"
    )

    print(
        f"전체 소비량: "
        f"{group['consumption_total'].sum():,.2f} kg"
    )

# 전체 수량 검증
print("\n전체 데이터 검증")
print("전체 농가 수:", result["farm_id"].nunique())
print("농가별 상품 조합 수:", len(result))
print("전체 소비량 데이터:", len(consumption))
print("전체 분석 일수:", total_days)

print(
    f"전체 주문량: "
    f"{result['order_total'].sum():,.2f} kg"
)

print(
    f"전체 소비량: "
    f"{result['consumption_total'].sum():,.2f} kg"
)

print(
    f"주문량과 소비량 차이: "
    f"{result['difference_kg'].sum():,.2f} kg"
)

# 상품별 주문량과 소비량 산점도
for name, group in result.groupby("product_name"):

    x = group["daily_consumption_mean"]
    y = group["daily_order_mean"]

    limit = max(x.max(), y.max()) * 1.05

    plt.figure(figsize=(9, 7))

    plt.scatter(x, y, s=65, alpha=0.7)

    # 주문량과 소비량이 동일한 기준선
    plt.plot(
        [0, limit],
        [0, limit],
        color="red",
        linestyle="--",
        label="주문량 = 소비량"
    )

    plt.xlim(0, limit)
    plt.ylim(0, limit)
    # 축 비율을 같게 해 y=x 기준선에서 주문/소비 일평균의 차이가 시각적으로 왜곡되지 않게 한다.
    plt.gca().set_aspect("equal", adjustable="box")

    plt.title(f"{name} - 일평균 소비량과 주문량")
    plt.xlabel("하루 평균 소비량(kg)")
    plt.ylabel("하루 평균 주문량(kg)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'10_order_consumption_analysis_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
