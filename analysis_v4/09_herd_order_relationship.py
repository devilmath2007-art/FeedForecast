# 학습 안내: 농가 평균 두수와 주문 주기·주문량의 관계를 여러 선형회귀 설명변수로 비교한다.
# 학습 관점: OLS·훈련 R² / 마리×일→kg / 전체기간 탐색과 누수 한계.
# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from sklearn.linear_model import LinearRegression

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.options.display.float_format = "{:,.2f}".format

# 그래프 한글 설정
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# 데이터 경로
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "oracle_v4"

# 데이터 읽기
orders = pd.read_csv(DATA_DIR / "orders.csv")
items = pd.read_csv(DATA_DIR / "order_items.csv")
farms = pd.read_csv(DATA_DIR / "farms.csv")
products = pd.read_csv(DATA_DIR / "products.csv")

herd = pd.read_csv(
    BASE_DIR / "data" / "original" / "farm_monthly_herd.csv"
)

# 농가별 평균 사육 두수 계산
# 월별 두수의 전체 기간 평균을 쓰는 농가 횡단면 연구다. 평가 시점까지 알려진 두수만 사용하는 운영 예측은 아니다.
herd_stats = herd.groupby(
    "farm_id", as_index=False
).agg(
    head_mean=("head_count", "mean"),
    growing_mean=("growing", "mean"),
    early_mean=("early_fattening", "mean"),
    late_mean=("late_fattening", "mean")
)

# V3 농가명에서 기존 농가 코드 추출
farm_info = farms[
    ["farm_id", "farm_name", "business_id"]
].copy()

# 농가명 끝 F번호를 원본 코드와 연결하고 head_mean 미대응은 ValueError로 중단한다.
farm_info["farm_code"] = (
    farm_info["farm_name"].str.extract(r"(F\d+)$")
)

herd_stats = herd_stats.rename(
    columns={"farm_id": "farm_code"}
)

# 기존 농가 코드와 V3 농가 ID 연결
farm_info = farm_info.merge(
    herd_stats,
    on="farm_code",
    how="left",
    validate="one_to_one"
)

if farm_info["head_mean"].isna().any():
    raise ValueError("농가 코드 연결 오류")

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

# 평균 주문량과 주문 간격 계산
result = daily.groupby(
    keys, as_index=False
).agg(
    interval_mean=("interval", "mean"),
    qty_mean=("ordered_qty_kg", "mean")
)

# 농가별 사육 두수 연결
result = result.merge(
    farm_info,
    on="farm_id",
    validate="many_to_one"
)

# 상품 정보 연결
result = result.merge(
    products[["business_id", "product_id", "product_name"]],
    on=["business_id", "product_id"],
    validate="many_to_one"
)

# 새로운 설명변수 생성
# 평균 두수(마리)×평균 주문 간격(일)은 마리·일 노출량이다. kg를 이 값으로 나누면 kg/마리/일 환산량이다.
result["head_interval"] = (
        result["head_mean"] * result["interval_mean"]
)

result["growing_interval"] = (
        result["growing_mean"] * result["interval_mean"]
)

result["early_interval"] = (
        result["early_mean"] * result["interval_mean"]
)

result["late_interval"] = (
        result["late_mean"] * result["interval_mean"]
)

# 마리당 하루 환산 주문량
result["qty_per_head_day"] = (
        result["qty_mean"] / result["head_interval"]
)

# 주요 분석 결과 출력
print("\n농가별 사육 두수와 주문량")
print(result[
          [
              "farm_code",
              "product_name",
              "head_mean",
              "interval_mean",
              "qty_mean",
              "qty_per_head_day"
          ]
      ].to_string(index=False))

# 비교할 회귀 모델의 설명변수
# A는 주기, B는 두수, C는 두수×주기, D는 단계별 두수×주기로 설명변수 구성을 비교한다.
models = {
    "A": ["interval_mean"],
    "B": ["head_mean"],
    "C": ["head_interval"],
    "D": [
        "growing_interval",
        "early_interval",
        "late_interval"
    ]
}

# 상품별 모델 설명력 비교
scores = []

for name, group in result.groupby("product_name"):

    print(f"\n[{name}]")

    y = group["qty_mean"]

    for model_name, features in models.items():

        X = group[features]

        # 선형회귀 모델 학습
        model = LinearRegression()
        # LinearRegression은 잔차 제곱합을 최소화하는 선형계수를 학습한다. y는 평균 주문 kg, X는 선택한 농가 특성이다.
        # 같은 X,y의 score는 R²=1-SSE/SST라는 표본 내 설명력이다. 별도 미래 평가·인과 추정으로 해석하지 않는다.
        model.fit(X, y)

        # 결정계수 계산
        r2 = model.score(X, y)

        scores.append({
            "product_name": name,
            "model": model_name,
            "r2": r2
        })

        print(f"모델 {model_name}: R2 = {r2:.4f}")

        # 모델 C의 계수와 절편
        if model_name == "C":
            print(f"  기울기: {model.coef_[0]:.4f}")
            print(f"  절편: {model.intercept_:.4f}")

        # 신규 추가: 모델 D의 성장 단계별 회귀계수
        # 성장 단계×간격 계수는 kg/마리/일 차원의 선형 근사다. 절편·공선성이 있어 실제 급이 인과계수로 단정하지 않는다.
        if model_name == "D":
            print(f"  육성기 계수: {model.coef_[0]:.4f}")
            print(f"  비육 전기 계수: {model.coef_[1]:.4f}")
            print(f"  비육 후기 계수: {model.coef_[2]:.4f}")
            print(f"  절편: {model.intercept_:.4f}")

    print(
        "마리당 하루 평균 환산 주문량:",
        f"{group['qty_per_head_day'].mean():.4f} kg"
    )

# 결정계수 비교표
score_df = pd.DataFrame(scores)

comparison = score_df.pivot(
    index="product_name",
    columns="model",
    values="r2"
)

print("\n상품별 모델 결정계수 비교")
print(comparison.round(4))

# 결정계수 비교 그래프
comparison.plot(
    kind="bar",
    figsize=(12, 6)
)

plt.title("사육 두수 및 주문 간격을 이용한 모델 설명력 비교")
plt.xlabel("상품")
plt.ylabel("결정계수 R2")
plt.ylim(0, 1.05)
plt.xticks(rotation=0)
plt.grid(axis="y", alpha=0.3)
plt.legend(title="모델")
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'09_herd_order_relationship_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')