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

# 원본 사육 두수 데이터 읽기
herd = pd.read_csv(
    BASE_DIR / "data" / "original" / "farm_monthly_herd.csv"
)

# 날짜형 변환
herd["month"] = pd.to_datetime(
    herd["month"], format="%Y-%m"
)

# 기본 데이터 확인
print("전체 데이터 크기:", herd.shape)
print("전체 농가 수:", herd["farm_id"].nunique())
print("전체 개월 수:", herd["month"].nunique())

# 농가별 월별 중복 데이터 확인
duplicates = herd.duplicated(
    ["farm_id", "month"]
).sum()

print("중복 데이터:", duplicates)

# 성장 단계별 두수 합계
herd["stage_total"] = (
    herd["growing"]
    + herd["early_fattening"]
    + herd["late_fattening"]
)

# 전체 사육 두수와 성장 단계별 합계 비교
mismatch = herd[
    herd["head_count"] != herd["stage_total"]
]

print("사육 두수 불일치:", len(mismatch))

# 농가별 기초 통계
statistics = herd.groupby(
    "farm_id", as_index=False
).agg(
    months=("month", "nunique"),
    head_mean=("head_count", "mean"),
    head_std=("head_count", "std"),
    head_min=("head_count", "min"),
    head_max=("head_count", "max"),
    growing_mean=("growing", "mean"),
    early_mean=("early_fattening", "mean"),
    late_mean=("late_fattening", "mean")
)

# 사육 두수 변동계수
statistics["cv"] = (
    statistics["head_std"]
    / statistics["head_mean"].replace(0, float("nan"))
) * 100

# 농가별 기초 통계 출력
print("\n농가별 사육 두수 통계")
print(statistics.to_string(index=False))

# 전체 농가 규모 확인
print("\n전체 농가 사육 규모")
print("최소 사육 두수:", herd["head_count"].min())
print("최대 사육 두수:", herd["head_count"].max())
print(f"평균 사육 두수: {herd['head_count'].mean():,.2f}")

# 농가별 월별 데이터 개수 확인
print("\n농가별 월별 데이터 수")
print(statistics["months"].value_counts())

# 평균 사육 두수가 많은 순서로 정렬
statistics = statistics.sort_values(
    "head_mean", ascending=False
)

# 농가별 평균 사육 두수 그래프
plt.figure(figsize=(15, 6))

plt.bar(
    statistics["farm_id"],
    statistics["head_mean"]
)

plt.title("농가별 평균 사육 두수")
plt.xlabel("농가 ID")
plt.ylabel("평균 사육 두수(마리)")
plt.xticks(rotation=45)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

# 농가별 성장 단계 구성 그래프
plt.figure(figsize=(15, 6))

plt.bar(
    statistics["farm_id"],
    statistics["growing_mean"],
    label="육성기"
)

plt.bar(
    statistics["farm_id"],
    statistics["early_mean"],
    bottom=statistics["growing_mean"],
    label="비육 전기"
)

plt.bar(
    statistics["farm_id"],
    statistics["late_mean"],
    bottom=(
        statistics["growing_mean"]
        + statistics["early_mean"]
    ),
    label="비육 후기"
)

plt.title("농가별 성장 단계별 평균 사육 두수")
plt.xlabel("농가 ID")
plt.ylabel("평균 사육 두수(마리)")
plt.xticks(rotation=45)
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()


# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.
_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'
_graph_dir.mkdir(parents=True,exist_ok=True)
for _n in plt.get_fignums():
    plt.figure(_n).savefig(_graph_dir/f'08_farm_herd_analysis_{_n:02d}.png',dpi=120,bbox_inches='tight')
plt.close('all')
