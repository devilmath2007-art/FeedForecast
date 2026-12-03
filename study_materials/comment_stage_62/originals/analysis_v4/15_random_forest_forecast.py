# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from sklearn.ensemble import RandomForestRegressor

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.options.display.float_format = "{:,.2f}".format

# 그래프 한글 설정
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# 모델 설정
HORIZON = 7
N_ESTIMATORS = 100
RANDOM_STATE = 42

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

products = pd.read_csv(
    BASE_DIR / "data" / "oracle_v4" / "products.csv"
)
SAMPLE_PRODUCT_ID=int(products.loc[(products.business_id==1)&(products.product_code=="P002-G"),"product_id"].iloc[0])


# 이동평균 평가 결과 읽기
ma_metrics = pd.read_csv(
    DATA_DIR / "ma_forecast_metrics_v4.csv"
)

# 설명변수 목록
FEATURES = [
    "lag_1",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_30",
    "ma7",
    "ma14",
    "ma30",
    "std7",
    "std30",
    "day_of_week",
    "horizon_day"
]


# ---------------------------------------
# 1. 설명변수 생성 함수
# ---------------------------------------

def make_features(history, target_date, horizon_day):

    # history에는 예측 기준일까지의
    # 확인된 주문량만 들어 있음

    return {
        "lag_1": history[-1],
        "lag_3": history[-3],
        "lag_7": history[-7],
        "lag_14": history[-14],
        "lag_30": history[-30],

        "ma7": np.mean(history[-7:]),
        "ma14": np.mean(history[-14:]),
        "ma30": np.mean(history[-30:]),

        "std7": np.std(history[-7:]),
        "std30": np.std(history[-30:]),

        "day_of_week": target_date.weekday(),
        "horizon_day": horizon_day
    }


# 예측 결과 및 변수 중요도 저장
records = []
importance_records = []
model_records=[]

# ---------------------------------------
# 2. 사업자별, 상품별 모델 학습
# ---------------------------------------

for (business_id, product_id), train_group in train.groupby(
    ["business_id", "product_id"]
):

    train_group = train_group.sort_values("date")

    test_group = test[
        (test["business_id"] == business_id)
        & (test["product_id"] == product_id)
    ].sort_values("date")

    product_name = products.loc[
        (products["business_id"] == business_id)
        & (products["product_id"] == product_id),
        "product_name"
    ].iloc[0]

    print(
        f"\n모델 학습 중: 사업자 {business_id}"
        f" - {product_name}"
    )

    train_values = train_group["demand_kg"].to_numpy()
    train_dates = train_group["date"].tolist()

    training_rows = []
    training_targets = []

    # 최소 30일의 과거 기록을 확보한 후
    # 향후 7일의 학습용 데이터를 생성
    for i in range(30, len(train_values) - HORIZON + 1):

        history = train_values[:i]

        for h in range(HORIZON):

            features = make_features(
                history,
                train_dates[i + h],
                h + 1
            )

            training_rows.append(features)

            # 실제 주문량이 정답 데이터
            training_targets.append(
                train_values[i + h]
            )

    X_train = pd.DataFrame(
        training_rows,
        columns=FEATURES
    )

    y_train = np.array(training_targets)

    # Random Forest 회귀 모델 생성
    model = RandomForestRegressor(
        n_estimators=N_ESTIMATORS,
        max_depth=12,
        min_samples_leaf=5,
        random_state=RANDOM_STATE,
        n_jobs=-1
    )

    # 모델 학습
    model.fit(X_train, y_train)
    model_records.append(dict(business_id=business_id,product_id=product_id,training_rows=len(X_train),n_estimators=100,max_depth=12,min_samples_leaf=5,random_state=42,n_jobs=-1,features="|".join(FEATURES)))

    print("학습 데이터 크기:", X_train.shape)

    # 설명변수 중요도 저장
    for feature, importance in zip(
        FEATURES,
        model.feature_importances_
    ):

        importance_records.append({
            "business_id": business_id,
            "product_id": product_id,
            "product_name": product_name,
            "feature": feature,
            "importance": importance
        })

    # ---------------------------------------
    # 3. 평가 기간의 향후 7일 예측
    # ---------------------------------------

    history = train_values.tolist()

    actual_values = test_group["demand_kg"].to_numpy()
    test_dates = test_group["date"].tolist()

    # 각 기준일까지 관측한 실제값만 포함하여 동일한 특징을 일괄 계산한다.
    # 모델/평가 정의는 동일하며 predict 호출의 스레드 반복 비용만 줄인다.
    all_eval=[]
    for eval_i in range(len(test_group)-HORIZON+1):
        observed=train_values.tolist()+actual_values[:eval_i].tolist()
        for eval_h in range(HORIZON):
            all_eval.append(make_features(observed,test_dates[eval_i+eval_h],eval_h+1))
    all_predictions=model.predict(pd.DataFrame(all_eval,columns=FEATURES))

    for i in range(len(test_group) - HORIZON + 1):

        origin_date = (
            test_dates[i] - pd.Timedelta(days=1)
        )

        future_features = []

        # 같은 기준일에서 미래 7일 예측용
        # 설명변수를 각각 생성
        for h in range(HORIZON):

            features = make_features(
                history,
                test_dates[i + h],
                h + 1
            )

            future_features.append(features)

        X_future = pd.DataFrame(
            future_features,
            columns=FEATURES
        )

        # 향후 7일 주문량 직접 예측
        predictions = all_predictions[i*HORIZON:(i+1)*HORIZON]

        # 음수 주문량 방지
        predictions = np.maximum(predictions, 0)

        # 예측 결과 저장
        for h in range(HORIZON):

            records.append({
                "business_id": business_id,
                "product_id": product_id,
                "product_name": product_name,
                "model": "Random Forest",
                "origin_date": origin_date,
                "forecast_date": test_dates[i + h],
                "horizon_day": h + 1,
                "actual_kg": actual_values[i + h],
                "predicted_kg": predictions[h]
            })

        # 하루가 지난 후 확인된 실제값만 추가
        history.append(actual_values[i])

    print("학습 및 평가 완료")


# ---------------------------------------
# 4. 예측 오차 계산
# ---------------------------------------

result = pd.DataFrame(records)

result["error"] = (
    result["predicted_kg"]
    - result["actual_kg"]
)

result["absolute_error"] = result["error"].abs()
result["squared_error"] = result["error"] ** 2

keys = [
    "business_id",
    "product_id",
    "product_name",
    "model"
]

metrics = result.groupby(
    keys,
    as_index=False
).agg(
    MAE=("absolute_error", "mean"),
    MSE=("squared_error", "mean"),
    Bias=("error", "mean")
)

metrics["RMSE"] = np.sqrt(metrics["MSE"])
metrics = metrics.drop(columns="MSE")

# 7일 누적 주문량 평가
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
    keys,
    as_index=False
).agg(
    MAE_7days=("absolute_error", "mean")
)

metrics = metrics.merge(
    weekly_metrics,
    on=keys,
    validate="one_to_one"
)

metrics = metrics[
    keys + ["MAE", "RMSE", "MAE_7days", "Bias"]
]

print("\n[Random Forest 상품별 예측 성능]")
print(metrics.to_string(index=False))


# ---------------------------------------
# 5. 이동평균과 Random Forest 비교
# ---------------------------------------

all_metrics = pd.concat(
    [ma_metrics, metrics],
    ignore_index=True
)

summary = all_metrics.groupby("model").agg(
    MAE=("MAE", "mean"),
    RMSE=("RMSE", "mean"),
    MAE_7days=("MAE_7days", "mean"),
    Bias=("Bias", "mean")
).sort_values("MAE")

print("\n[전체 모델 예측 성능 비교]")
print(summary)

print("\n[평가 지표별 최저 오차 모델]")
print("일별 MAE:", summary["MAE"].idxmin())
print("일별 RMSE:", summary["RMSE"].idxmin())
print("7일 누적 MAE:", summary["MAE_7days"].idxmin())


# ---------------------------------------
# 6. 설명변수 중요도 분석
# ---------------------------------------

importance_df = pd.DataFrame(importance_records)

importance_summary = (
    importance_df.groupby("feature")["importance"]
    .mean()
    .sort_values(ascending=False)
)

print("\n[설명변수 중요도 평균]")
print((importance_summary * 100).round(2))


# ---------------------------------------
# 7. 예측 결과 검증
# ---------------------------------------

print("\n[예측 결과 검증]")
print("전체 예측 결과 행 수:", len(result))
print("사업자별 상품 수:", result["product_id"].nunique())
print("예측 기준일 수:", result["origin_date"].nunique())

assert (
    result["forecast_date"] > result["origin_date"]
).all()

expected_rows = len(products) * (test["date"].nunique()-HORIZON+1) * HORIZON

assert len(result) == expected_rows

assert not result.duplicated([
    "business_id",
    "product_id",
    "origin_date",
    "forecast_date"
]).any()

assert np.isfinite(result["predicted_kg"]).all()

print("예측 결과 검증: 정상")


# ---------------------------------------
# 8. 결과 저장
# ---------------------------------------

result.to_csv(
    DATA_DIR / "rf_forecast_results_v4.csv",
    index=False,
    encoding="utf-8-sig"
)

metrics.to_csv(
    DATA_DIR / "rf_forecast_metrics_v4.csv",
    index=False,
    encoding="utf-8-sig"
)

importance_df.to_csv(
    DATA_DIR / "rf_feature_importance_v4.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n예측 결과 및 평가 지표 저장 완료")


# ---------------------------------------
# 그래프 1. 일별 예측 오차 비교
# ---------------------------------------

summary[["MAE", "RMSE"]].plot(
    kind="bar",
    figsize=(12, 6)
)

plt.title("이동평균과 Random Forest 일별 예측 오차 비교")
plt.xlabel("예측 모델")
plt.ylabel("오차(kg)")
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()


# ---------------------------------------
# 그래프 2. 7일 누적 예측 오차
# ---------------------------------------

plt.figure(figsize=(12, 6))

plt.bar(
    summary.index,
    summary["MAE_7days"]
)

plt.title("모델별 7일 누적 예측 오차")
plt.xlabel("예측 모델")
plt.ylabel("7일 누적 MAE(kg)")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()


# ---------------------------------------
# 그래프 3. 설명변수 중요도
# ---------------------------------------

plt.figure(figsize=(11, 7))

importance_summary.sort_values().mul(100).plot(
    kind="barh"
)

plt.title("Random Forest 설명변수 중요도")
plt.xlabel("평균 중요도(%)")
plt.ylabel("설명변수")
plt.grid(axis="x", alpha=0.3)
plt.tight_layout()


# ---------------------------------------
# 그래프 4. 실제 주문량과 예측량
# ---------------------------------------

sample = result[
    (result["business_id"] == 1)
    & (result["product_id"] == SAMPLE_PRODUCT_ID)
    & (result["horizon_day"] == 1)
].sort_values("forecast_date").tail(60)

# 동일 날짜의 MA30 예측값 읽기
ma_results = pd.read_csv(
    DATA_DIR / "ma_forecast_results_v4.csv",
    parse_dates=["forecast_date"]
)

ma_sample = ma_results[
    (ma_results["business_id"] == 1)
    & (ma_results["product_id"] == SAMPLE_PRODUCT_ID)
    & (ma_results["horizon_day"] == 1)
    & (ma_results["model"] == "MA30")
    & (ma_results["forecast_date"].isin(
        sample["forecast_date"]
    ))
].sort_values("forecast_date")

plt.figure(figsize=(15, 6))

plt.bar(
    sample["forecast_date"],
    sample["actual_kg"],
    color="gray",
    alpha=0.35,
    label="실제 주문량"
)

plt.plot(
    sample["forecast_date"],
    sample["predicted_kg"],
    color="royalblue",
    linewidth=1.8,
    label="Random Forest"
)

plt.plot(
    ma_sample["forecast_date"],
    ma_sample["predicted_kg"],
    color="red",
    linewidth=1.8,
    label="MA30"
)

plt.title("사업자 1 육성기용 배합사료 - 예측 모델 비교")
plt.xlabel("날짜")
plt.ylabel("주문량(kg)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'15_random_forest_forecast_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')

pd.DataFrame(model_records).to_csv(DATA_DIR/"rf_model_specs_v4.csv",index=False,encoding="utf-8-sig")
