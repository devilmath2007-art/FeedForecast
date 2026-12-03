# 학습 안내: 고정 과거평균과 MA7/14/30을 같은7일 이동 원점 조건에서 비교한다.
# 학습 관점: 순차 백테스트 / 미래 입력 누수 차단 / MAE·RMSE·Bias·7일합 오차.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.options.display.float_format = "{:,.2f}".format

# 그래프 한글 설정
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# 예측 설정
HORIZON = 7
WINDOWS = [7, 14, 30]

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed_v4"

# 학습 및 평가 데이터 읽기
train = pd.read_csv(
    DATA_DIR / "train_demand_v4.csv",
    parse_dates=["date"]
)

test = pd.read_csv(
    DATA_DIR / "test_demand_v4.csv",
    parse_dates=["date"]
)

# 상품 정보 읽기
products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v4" / "products.csv"
)
SAMPLE_PRODUCT_ID=int(products.loc[(products.business_id==1)&(products.product_code=="P002-G"),"product_id"].iloc[0])


# 예측 결과 저장용 리스트
records = []

# 사업자별, 상품별로 독립적으로 예측
for (business_id, product_id), train_group in train.groupby(
    ["business_id", "product_id"]
):

    test_group = test[
        (test["business_id"] == business_id)
        & (test["product_id"] == product_id)
    ].copy()

    # 날짜 순서대로 정렬
    train_group = train_group.sort_values("date")
    test_group = test_group.sort_values("date")

    # 최초 예측에 사용할 과거 주문량
    # 최초 입력은 학습기간 주문 kg만이다. Historical Mean은 이 전체 평균을 평가 중 고정한다.
    history = train_group["demand_kg"].tolist()

    # 학습 기간 전체 평균: 평가 중 변경하지 않음
    historical_mean = np.mean(history)

    # 평가 데이터
    actual_values = test_group["demand_kg"].to_numpy()
    test_dates = test_group["date"].tolist()

    # 상품명 확인
    product_name = products.loc[
        (products["business_id"] == business_id)
        & (products["product_id"] == product_id),
        "product_name"
    ].iloc[0]

    # 7일 전체의 실제값이 존재하는 구간만 평가
    # 완전한 향후7일 실제값이 있는 원점만 평가한다. 한 원점에서 MA값은 고정해7개 날짜에 동일하게 예측한다.
    # origin_date는 첫 대상일의 전날이다. 평가 구간의 미래 실제값을 해당 원점 입력에 더하지 않는다.
    for i in range(len(test_group) - HORIZON + 1):

        # 예측 기준일
        origin_date = test_dates[i] - pd.Timedelta(days=1)

        # 예측 기준일까지의 데이터만 사용
        forecasts = {
            "Historical Mean": historical_mean
        }

        # 최근 7일, 14일, 30일 평균
        for window in WINDOWS:
            forecasts[f"MA{window}"] = np.mean(
                history[-window:]
            )

        # 각 모델의 향후 7일 예측값 기록
        for model_name, predicted in forecasts.items():

            for h in range(HORIZON):

                records.append({
                    "business_id": business_id,
                    "product_id": product_id,
                    "product_name": product_name,
                    "model": model_name,
                    "origin_date": origin_date,
                    "forecast_date": test_dates[i + h],
                    "horizon_day": h + 1,
                    "actual_kg": actual_values[i + h],
                    "predicted_kg": predicted
                })

        # 하루가 지난 뒤 확인된 실제 주문량 추가
        # 다음 예측부터 사용할 수 있음
        # 이번 원점 예측을 모두 기록한 뒤 당일 실제값 하나만 추가한다. 다음 원점에서만 새 관측을 사용할 수 있다.
        history.append(actual_values[i])

# 전체 예측 결과를 DataFrame으로 변환
result = pd.DataFrame(records)

# 오차 계산: 예측값 - 실제값
# 오차=예측-실제(kg)다. Bias 양수는 과대, 음수는 과소 추정 방향을 뜻한다.
result["error"] = (
    result["predicted_kg"]
    - result["actual_kg"]
)

result["absolute_error"] = result["error"].abs()
result["squared_error"] = result["error"] ** 2

# ---------------------------------------
# 1. 일별 예측 성능 평가
# ---------------------------------------

keys = [
    "business_id",
    "product_id",
    "product_name",
    "model"
]

metrics = result.groupby(
    keys, as_index=False
).agg(
    MAE=("absolute_error", "mean"),
    MSE=("squared_error", "mean"),
    Bias=("error", "mean")
)

# RMSE: 평균 제곱 오차의 제곱근
# MAE=평균|오차|, RMSE=√평균오차², Bias=평균오차다. RMSE는 큰 오차에 더 민감하며 단위는 모두 kg다.
metrics["RMSE"] = np.sqrt(metrics["MSE"])
metrics = metrics.drop(columns="MSE")

# ---------------------------------------
# 2. 7일 누적 주문량 평가
# ---------------------------------------

# 7일 MAE는 원점별 |예측7일합-실제7일합|의 평균이다. 일별 절대오차의 합과 같지 않아 상쇄가 가능하다.
weekly = result.groupby(
    keys + ["origin_date"],
    as_index=False
).agg(
    actual_total=("actual_kg", "sum"),
    predicted_total=("predicted_kg", "sum")
)

weekly["absolute_error"] = (
    weekly["predicted_total"]
    - weekly["actual_total"]
).abs()

weekly_metrics = weekly.groupby(
    keys, as_index=False
).agg(
    MAE_7days=("absolute_error", "mean")
)

# 일별 평가 결과와 7일 누적 평가 결과 결합
metrics = metrics.merge(
    weekly_metrics,
    on=keys,
    validate="one_to_one"
)

metrics = metrics[
    keys + ["MAE", "RMSE", "MAE_7days", "Bias"]
]

# ---------------------------------------
# 3. 상품별 예측 성능 출력
# ---------------------------------------

print("\n[상품별 모델 예측 성능]")
print(metrics.to_string(index=False))

# 상품별 점수를 동일한 비중으로 평균
# 상품별 지표를 동등 비중으로 평균한 macro 결과다. 전체 행을 모아 계산한 micro 지표와 구분한다.
summary = metrics.groupby("model").agg(
    MAE=("MAE", "mean"),
    RMSE=("RMSE", "mean"),
    MAE_7days=("MAE_7days", "mean"),
    Bias=("Bias", "mean")
)

summary = summary.sort_values("MAE")

print("\n[모델별 전체 평균 성능]")
print(summary)

# 평가 기준별 가장 낮은 오차를 기록한 모델
print("\n[평가 지표별 최저 오차 모델]")
print("일별 MAE:", summary["MAE"].idxmin())
print("일별 RMSE:", summary["RMSE"].idxmin())
print("7일 누적 MAE:", summary["MAE_7days"].idxmin())

# ---------------------------------------
# 4. 예측 결과 검증
# ---------------------------------------

print("\n[예측 결과 검증]")
print("전체 예측 결과 행 수:", len(result))
print("모델 수:", result["model"].nunique())
print("예측 기준일 수:", result["origin_date"].nunique())
print("예측 기간:", HORIZON, "일")

print(
    "최초 예측 기준일:",
    result["origin_date"].min().date()
)

print(
    "최종 예측 대상일:",
    result["forecast_date"].max().date()
)

# 예측 날짜가 예측 기준일 이후인지 검사
assert (
    result["forecast_date"] > result["origin_date"]
).all()

print("예측 기준일 검증: 정상")

# ---------------------------------------
# 5. 결과 저장
# ---------------------------------------

result_path = DATA_DIR / "ma_forecast_results_v4.csv"
metrics_path = DATA_DIR / "ma_forecast_metrics_v4.csv"

result.to_csv(
    result_path,
    index=False,
    encoding="utf-8-sig"
)

metrics.to_csv(
    metrics_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n[결과 저장 완료]")
print(result_path)
print(metrics_path)

# ---------------------------------------
# 그래프 1. 일별 예측 오차 비교
# ---------------------------------------

summary[["MAE", "RMSE"]].plot(
    kind="bar",
    figsize=(11, 6)
)

plt.title("이동평균 모델별 일별 예측 오차")
plt.xlabel("예측 모델")
plt.ylabel("오차(kg)")
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 2. 7일 누적 예측 오차
# ---------------------------------------

plt.figure(figsize=(11, 6))

plt.bar(
    summary.index,
    summary["MAE_7days"]
)

plt.title("이동평균 모델별 7일 누적 예측 오차")
plt.xlabel("예측 모델")
plt.ylabel("7일 누적 MAE(kg)")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# ---------------------------------------
# 그래프 3. 사업자 1 육성기용 배합사료 예측 결과
# ---------------------------------------

# 1일 후 예측값만 선택하여 날짜별로 비교
sample = result[
    (result["business_id"] == 1)
    & (result["product_id"] == SAMPLE_PRODUCT_ID)
    & (result["horizon_day"] == 1)
].copy()

sample = sample.sort_values("forecast_date")

recent_dates = sorted(
    sample["forecast_date"].unique()
)[-60:]

sample = sample[
    sample["forecast_date"].isin(recent_dates)
]

plt.figure(figsize=(15, 6))

actual = sample.drop_duplicates("forecast_date")

plt.bar(
    actual["forecast_date"],
    actual["actual_kg"],
    color="gray",
    alpha=0.35,
    label="실제 주문량"
)

for model_name, group in sample.groupby("model"):

    plt.plot(
        group["forecast_date"],
        group["predicted_kg"],
        label=model_name,
        linewidth=1.8
    )

plt.title("사업자 1 육성기용 배합사료 - 1일 후 주문량 예측 비교")
plt.xlabel("날짜")
plt.ylabel("주문량(kg)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'14_moving_average_forecast_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
