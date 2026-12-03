# 학습 안내: V4 확정 주문을 사업자·상품·일 단위 수요 kg로 집계하고 연속 날짜 표로 저장하는 전처리다.
# 학습 관점: 주문량과 소비량 구분 / 소속 결합 / 일별 합계 보존 / 무주문0 가정.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 180)
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트 최상위 폴더
BASE_DIR = Path(__file__).resolve().parent.parent

# Oracle V3 데이터 폴더
# 기존 주석에 V3라는 표현이 있지만 실제 읽는 경로는 oracle_v4다. 실행 경로를 기준으로 해석한다.
DATA_DIR = BASE_DIR / "data" / "oracle_v4"

# 분석에 필요한 4개 테이블 읽기
orders = pd.read_csv(DATA_DIR / "orders.csv")
order_items = pd.read_csv(DATA_DIR / "order_items.csv")
farms = pd.read_csv(DATA_DIR / "farms.csv")
products = pd.read_csv(DATA_DIR / "products.csv")

# 각 테이블의 크기와 컬럼명 확인
tables = {
    "orders": orders,
    "order_items": order_items,
    "farms": farms,
    "products": products
}

for name, df in tables.items():
    print("\n테이블:", name)
    print("데이터 크기:", df.shape)
    print("컬럼명:", df.columns.tolist())

    # 주문 정보와 주문 상세 정보 결합
# 주문1건과 여러 상세의 one_to_many 결합이다. 중복 주문 키는 예외로 막지만 inner 결합의 미대응 행은 제외된다.
merged = pd.merge(
    orders,
    order_items,
    on="order_id",
    how="inner",
    validate="one_to_many"
)

# 결합 결과 확인
print("\n주문 및 주문 상세 결합 결과")
print(merged.head())

print("결합 후 데이터 크기:", merged.shape)

# 농가 테이블에서 필요한 컬럼만 선택
# 농가 business_id와 상품 business_id를 구분해 결합 후 같은 소속인지 검사한다.
farm_info = farms[["farm_id", "business_id"]]

# 농가 번호를 기준으로 소속 사업자 정보 결합
merged = pd.merge(
    merged,
    farm_info,
    on="farm_id",
    how="inner",
    validate="many_to_one"
)

# 결합 결과 확인
print("\n농가 정보 결합 결과")
print(merged[["order_id", "farm_id", "business_id",
              "product_id", "ordered_qty_kg"]].head())

print("결합 후 데이터 크기:", merged.shape)

# 상품 테이블에서 필요한 컬럼만 선택
product_info = products[
    ["product_id", "business_id", "product_name"]
].rename(columns={
    "business_id": "product_business_id"
})

# 결합 전 행 수 저장
before_count = len(merged)

# 상품 정보 결합
merged = pd.merge(
    merged,
    product_info,
    on="product_id",
    how="left",
    validate="many_to_one"
)

# 결합 결과 확인
print("\n상품 정보 결합 결과")
print(merged[
          ["order_id", "farm_id", "business_id",
           "product_id", "product_business_id",
           "product_name", "ordered_qty_kg"]
      ].head())

print("결합 전 행 수:", before_count)
print("결합 후 데이터 크기:", merged.shape)

# 농가와 상품의 소속 사업자가 다른 데이터 찾기
mismatch = merged[
    merged["business_id"] != merged["product_business_id"]
    ]

print("\n사업자 불일치 건수:", len(mismatch))

# 사업자가 일치하지 않거나 상품 정보가 없으면 분석 중단
# 상품 미대응이나 소속 불일치는 ValueError로 중단해 다른 사업자 수량이 학습 입력에 섞이지 않게 한다.
if not mismatch.empty:
    print(mismatch)
    raise ValueError("사업자 불일치 또는 상품 정보 누락")

# 주문 상태별 데이터 건수 확인
print("\n주문 상태별 건수")
print(merged["order_status"].value_counts())

# 데이터 출처별 건수 확인
print("\n데이터 출처별 건수")
print(merged["data_source"].value_counts())

# 확정된 주문만 추출
# 확정 주문 ordered_qty_kg를 예측 대상 수요로 사용하며 실제 소비량·미확정 주문과 구분한다.
confirmed = merged[
    merged["order_status"] == "CONFIRMED"
    ].copy()

# 확정 주문 데이터 확인
print("\n확정 주문 데이터 크기:", confirmed.shape)

# 확정 주문량 합계
print(
    "전체 확정 주문량:",
    f"{confirmed['ordered_qty_kg'].sum():,.2f} kg"
)

# 날짜 변환 전 자료형 확인
print("\n날짜 변환 전 자료형:")
print(confirmed["ordered_at"].dtype)

# 문자열을 날짜형으로 변환
# errors=raise는 잘못된 날짜를 숨기지 않으며 normalize는 시각을 자정으로 맞춰 일별로 묶는다.
confirmed["ordered_at"] = pd.to_datetime(
    confirmed["ordered_at"],
    errors="raise"
)

# 시간 정보를 제외한 일별 집계용 날짜 생성
confirmed["date"] = confirmed["ordered_at"].dt.normalize()

# 날짜 변환 후 자료형 확인
print("\n날짜 변환 후 자료형:")
print(confirmed["ordered_at"].dtype)

# 전체 데이터 기간 확인
start_date = confirmed["date"].min()
end_date = confirmed["date"].max()

print("\n최초 주문일:", start_date.date())
print("최종 주문일:", end_date.date())

# 최초 날짜와 최종 날짜를 모두 포함한 기간 계산
total_days = (end_date - start_date).days + 1

print("전체 분석 기간:", total_days, "일")

# 실제 주문이 발생한 날짜 수
print("주문 발생 날짜 수:", confirmed["date"].nunique())

# 날짜 데이터 확인
print("\n날짜 변환 결과")
print(confirmed[
          ["ordered_at", "date", "business_id",
           "product_id", "ordered_qty_kg"]
      ].head())

# 사업자별, 상품별, 일별 주문량 합계
# 동일 사업자·상품·날짜의 상세 kg를 합산한다. 전후 총 kg 비교는 수량 보존 진단 출력이다.
daily_demand = confirmed.groupby(
    ["date", "business_id", "product_id"],
    as_index=False
)["ordered_qty_kg"].sum()

# 분석 목적에 맞게 컬럼명 변경
daily_demand = daily_demand.rename(columns={
    "ordered_qty_kg": "demand_kg"
})

# 사업자, 상품, 날짜 순으로 정렬
daily_demand = daily_demand.sort_values(
    ["business_id", "product_id", "date"]
).reset_index(drop=True)

# 집계 결과 확인
print("\n일별 주문량 집계 결과")
print(daily_demand.head(10))

print("\n집계 전 데이터 크기:", confirmed.shape)
print("집계 후 데이터 크기:", daily_demand.shape)

# 집계 전후 전체 주문량 비교
before_total = confirmed["ordered_qty_kg"].sum()
after_total = daily_demand["demand_kg"].sum()

print(f"\n집계 전 주문량: {before_total:,.2f} kg")
print(f"집계 후 주문량: {after_total:,.2f} kg")
print(f"수량 차이: {abs(before_total - after_total):,.2f} kg")

# 사업자별, 상품별 데이터 건수 확인
print("\n사업자별, 상품별 주문 발생 일수")
print(
    daily_demand.groupby(
        ["business_id", "product_id"]
    ).size()
)

# 전체 분석 기간의 연속된 날짜 생성
all_dates = pd.DataFrame({
    "date": pd.date_range(
        start=start_date,
        end=end_date,
        freq="D"
    )
})

# 사업자와 상품의 실제 소속 관계 추출
business_products = products[
    ["business_id", "product_id"]
].drop_duplicates()

# 모든 날짜와 사업자별 상품을 조합
# 날짜와 실제 소속 상품의 교차결합으로 무주문일도 담을 시계열 격자를 만든다.
full_grid = pd.merge(
    all_dates,
    business_products,
    how="cross"
)

# 실제 일별 주문량 결합
daily_full = pd.merge(
    full_grid,
    daily_demand,
    on=["date", "business_id", "product_id"],
    how="left",
    validate="one_to_one"
)

# 주문이 없는 날짜의 개수 확인
missing_count = daily_full["demand_kg"].isna().sum()

# 주문이 없는 날짜를 0으로 처리
# 이 연구 전처리는 빈 수요를 무주문0으로 해석한다. 실제 수집 결측을0으로 인증하는 기능은 아니다.
daily_full["demand_kg"] = daily_full["demand_kg"].fillna(0)

# 사업자, 상품, 날짜 순으로 정렬
daily_full = daily_full.sort_values(
    ["business_id", "product_id", "date"]
).reset_index(drop=True)

# 최종 결과 확인
print("\n전체 날짜 생성 결과")
print(daily_full.head(10))

print("\n추가된 날짜·상품 조합:", missing_count)
print("최종 데이터 크기:", daily_full.shape)

print("\n사업자별, 상품별 데이터 일수")
print(
    daily_full.groupby(
        ["business_id", "product_id"]
    ).size()
)

print(
    "\n최종 전체 주문량:",
    f"{daily_full['demand_kg'].sum():,.2f} kg"
)

# 분석용 데이터 저장 폴더 설정
OUTPUT_DIR = BASE_DIR / "data" / "processed_v4"

# 폴더가 없으면 자동으로 생성
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 저장할 파일 경로 설정
output_file = OUTPUT_DIR / "daily_demand_v4.csv"

# 전처리된 데이터를 CSV 파일로 저장
# utf-8-sig는 한글 표 도구 호환, index=False는 인덱스 제거, float_format은 저장 수량의 소수 둘째 자리 출력이다.
# 실행하면 전처리 CSV를 쓰므로 주석 검증에서는 이 모듈을 import/실행하지 않는다.
daily_full.to_csv(
    output_file,
    index=False,
    encoding="utf-8-sig",
    date_format="%Y-%m-%d",
    float_format="%.2f"
)

# 저장 결과 확인
saved_data = pd.read_csv(output_file)

print("\nAI 학습용 데이터 저장 완료")
print("저장 위치:", output_file)
print("저장된 데이터 크기:", saved_data.shape)
print("컬럼명:", saved_data.columns.tolist())

print(
    "저장된 전체 주문량:",
    f"{saved_data['demand_kg'].sum():,.2f} kg"
)