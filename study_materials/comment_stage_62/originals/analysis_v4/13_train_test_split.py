# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
pd.options.display.float_format = "{:,.2f}".format

# 학습 데이터 비율
TRAIN_RATIO = 0.8

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed_v4"

# 전처리 완료된 데이터 읽기
df = pd.read_csv(
    DATA_DIR / "daily_demand_v4.csv",
    parse_dates=["date"]
)

# 날짜 및 사업자, 상품 순으로 정렬
df = df.sort_values(
    ["date", "business_id", "product_id"]
).reset_index(drop=True)

# 날짜별 중복 데이터 검사
keys = ["date", "business_id", "product_id"]

if df.duplicated(keys).any():
    raise ValueError("중복 데이터 발견")

# 전체 날짜 추출
dates = df["date"].drop_duplicates().sort_values()

# 날짜 누락 검사
expected_dates = pd.date_range(
    dates.min(), dates.max(), freq="D"
)

if not pd.DatetimeIndex(dates).equals(expected_dates):
    raise ValueError("분석 기간에 누락된 날짜 발견")

# 상품별 전체 기간 검사
group_days = df.groupby(
    ["business_id", "product_id"]
)["date"].nunique()

if len(group_days) != len(pd.read_csv(BASE_DIR / "data" / "oracle_v4" / "products.csv")) or not group_days.eq(len(dates)).all():
    raise ValueError("상품별 데이터 기간 불일치")

# 전체 분석 일수
total_days = len(dates)

# 학습 일수 계산
train_days = int(total_days * TRAIN_RATIO)

# 학습 데이터 마지막 날짜
cutoff_date = dates.iloc[train_days - 1]

# 날짜를 기준으로 학습 및 평가 데이터 분리
train = df[
    df["date"] <= cutoff_date
].copy()

test = df[
    df["date"] > cutoff_date
].copy()

# 전체 데이터 확인
print("\n[전체 데이터]")
print("전체 행 수:", len(df))
print("전체 일수:", total_days)
print("시작일:", df["date"].min().date())
print("종료일:", df["date"].max().date())

# 학습 데이터 확인
print("\n[학습 데이터]")
print("행 수:", len(train))
print("일수:", train["date"].nunique())
print("시작일:", train["date"].min().date())
print("종료일:", train["date"].max().date())

# 평가 데이터 확인
print("\n[평가 데이터]")
print("행 수:", len(test))
print("일수:", test["date"].nunique())
print("시작일:", test["date"].min().date())
print("종료일:", test["date"].max().date())

# 데이터 분리 검증
print("\n[데이터 분리 검증]")

overlap = set(train["date"]) & set(test["date"])

print("중복 날짜 수:", len(overlap))

assert len(overlap) == 0
assert len(train) + len(test) == len(df)
assert train["date"].max() < test["date"].min()

print("전체 행 수 일치:", len(train) + len(test) == len(df))

# 상품별 학습 데이터 수
print("\n[상품별 학습 데이터 일수]")

print(
    train.groupby(
        ["business_id", "product_id"]
    )["date"].nunique()
)

# 상품별 평가 데이터 수
print("\n[상품별 평가 데이터 일수]")

print(
    test.groupby(
        ["business_id", "product_id"]
    )["date"].nunique()
)

# 상품별 평균 주문량 비교
comparison = pd.concat(
    [
        train.groupby(
            ["business_id", "product_id"]
        )["demand_kg"].mean().rename("train_mean"),

        test.groupby(
            ["business_id", "product_id"]
        )["demand_kg"].mean().rename("test_mean")
    ],
    axis=1
)

# 학습 기간 대비 평가 기간의 주문량 변화율
comparison["change_rate"] = (
    (comparison["test_mean"] - comparison["train_mean"])
    / comparison["train_mean"].replace(0, float("nan"))
) * 100

print("\n[학습 기간과 평가 기간 평균 주문량 비교]")
print(comparison)

# 분리한 데이터를 별도 CSV 파일로 저장
train_path = DATA_DIR / "train_demand_v4.csv"
test_path = DATA_DIR / "test_demand_v4.csv"

train.to_csv(
    train_path,
    index=False,
    encoding="utf-8-sig"
)

test.to_csv(
    test_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n[파일 저장 완료]")
print("학습 데이터:", train_path)
print("평가 데이터:", test_path)

print("\n학습 및 평가 데이터 분리 완료")
