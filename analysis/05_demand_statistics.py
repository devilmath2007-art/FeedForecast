import pandas as pd
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트 최상위 폴더
BASE_DIR = Path(__file__).resolve().parent.parent

# AI 학습용 데이터 읽기
df = pd.read_csv(
    BASE_DIR / "data" / "processed" / "daily_demand_v3.csv",
    parse_dates=["date"]
)

# 상품 정보 읽기
products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v3" / "products.csv"
)

# 상품명 결합
df = pd.merge(
    df,
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    how="left",
    validate="many_to_one"
)

# 사업자별, 상품별 기초 통계 계산
statistics = df.groupby(
    ["business_id", "product_id", "product_name"],
    as_index=False
).agg(
    days=("demand_kg", "count"),
    total=("demand_kg", "sum"),
    mean=("demand_kg", "mean"),
    std=("demand_kg", "std"),
    min=("demand_kg", "min"),
    max=("demand_kg", "max"),
    median=("demand_kg", "median"),
    zero_days=("demand_kg", lambda x: (x == 0).sum())
)

# 변동계수 계산 (%)
statistics["cv"] = (
                           statistics["std"] / statistics["mean"]
                   ) * 100

# 주문이 없는 날짜의 비율 (%)
statistics["zero_rate"] = (
                                  statistics["zero_days"] / statistics["days"]
                          ) * 100

# 분석 결과 출력
print("\n사업자별, 상품별 기초 통계")
print(statistics.to_string(index=False))