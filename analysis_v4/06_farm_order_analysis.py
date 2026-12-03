# 학습 안내: 확정 주문을 농가·상품·주문일 사건으로 묶어 주문 간격과 주문량 통계를 비교한다.
# 학습 관점: 주문 kg·간격 일 / 표본표준편차·CV / 첫 간격 결측.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트 및 데이터 폴더
BASE_DIR = Path(__file__).resolve().parent.parent
# 기존 주석의 V3 표현과 달리 실제 경로는 oracle_v4다. pandas는 결합·집계, Path는 소스 기준 경로에 사용한다.
DATA_DIR = BASE_DIR / "data" / "oracle_v4"

# 원본 V3 데이터 읽기
orders = pd.read_csv(DATA_DIR / "orders.csv")
order_items = pd.read_csv(DATA_DIR / "order_items.csv")
farms = pd.read_csv(DATA_DIR / "farms.csv")
products = pd.read_csv(DATA_DIR / "products.csv")

# 주문과 주문 상세 결합
df = pd.merge(
    orders,
    order_items,
    on="order_id",
    validate="one_to_many"
)

# 확정 주문만 추출
df = df[
    df["order_status"] == "CONFIRMED"
    ].copy()

# 농가 정보 결합
df = pd.merge(
    df,
    farms[["farm_id", "business_id", "farm_name"]],
    on="farm_id",
    validate="many_to_one"
)

# 상품 정보 결합
df = pd.merge(
    df,
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    validate="many_to_one"
)

# 주문일을 날짜형으로 변환
df["date"] = pd.to_datetime(
    df["ordered_at"]
).dt.normalize()

# 농가별, 상품별, 날짜별 주문량 집계
# 같은 날 여러 번 주문한 경우 하나로 합산
# 같은 날 여러 상세의 kg를 더해 주문 사건을 날짜당 하나로 만든다. 소비량을 주문량으로 대체하지 않는다.
# 결합의 one_to_many/many_to_one은 키 중복 증폭을 막고 사업자·상품 복합 키로 상품 소속을 맞춘다.
farm_daily = df.groupby(
    [
        "business_id",
        "farm_id",
        "farm_name",
        "product_id",
        "product_name",
        "date"
    ],
    as_index=False
)["ordered_qty_kg"].sum()

# 농가, 상품, 날짜 순으로 정렬
farm_daily = farm_daily.sort_values(
    ["business_id", "farm_id", "product_id", "date"]
).reset_index(drop=True)

# 농가별, 상품별 이전 주문과의 날짜 차이 계산
# 날짜 정렬 후 같은 농가·상품 안에서 diff를 구해야 이전 주문과의 간격(일)이 된다.
# 첫 사건은 이전 날짜가 없어 결측이다. interval_count는 보통 order_days보다 하나 작다.
farm_daily["order_interval"] = (
    farm_daily.groupby(
        ["business_id", "farm_id", "product_id"]
    )["date"].diff().dt.days
)

# 주문 간격 및 주문량 확인
print("\n농가별 주문 간격 계산 결과")
print(
    farm_daily[
        [
            "farm_id",
            "product_name",
            "date",
            "ordered_qty_kg",
            "order_interval"
        ]
    ].head(20).to_string(index=False)
)

# 농가별, 상품별 기초 통계
# 간격 단위는 일, 주문량 단위는 kg다. std는 ddof=1의 표본표준편차이고 단일 관측에서는 결측이다.
farm_statistics = farm_daily.groupby(
    [
        "business_id",
        "farm_id",
        "farm_name",
        "product_id",
        "product_name"
    ],
    as_index=False
).agg(
    order_days=("date", "count"),
    interval_count=("order_interval", "count"),
    interval_mean=("order_interval", "mean"),
    interval_std=("order_interval", "std"),
    interval_min=("order_interval", "min"),
    interval_max=("order_interval", "max"),
    interval_median=("order_interval", "median"),
    qty_mean=("ordered_qty_kg", "mean"),
    qty_std=("ordered_qty_kg", "std"),
    qty_total=("ordered_qty_kg", "sum")
)

# 주문 간격 변동계수
# CV=표본표준편차/평균×100(%)으로 주기 변동과 물량 변동을 각각 상대 비교한다. 평균0을 막는 별도 조건은 없다.
farm_statistics["interval_cv"] = (
                                         farm_statistics["interval_std"]
                                         / farm_statistics["interval_mean"]
                                 ) * 100

# 주문량 변동계수
farm_statistics["qty_cv"] = (
                                    farm_statistics["qty_std"]
                                    / farm_statistics["qty_mean"]
                            ) * 100

# 분석 결과 출력
print("\n농가별, 상품별 주문 통계")
print(farm_statistics.to_string(index=False))

# 검증 결과
print("\n전체 농가 수:", df["farm_id"].nunique())
print("농가별 상품 조합 수:", len(farm_statistics))

print(
    "전체 주문량:",
    f"{farm_daily['ordered_qty_kg'].sum():,.2f} kg"
)