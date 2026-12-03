# 학습 안내: 원본 월별 사료 소비량의 분포·결측·상대 변동을 살펴보는 초기 탐색 분석이다.
# 학습 관점: 월별 소비 kg / 표본표준편차와 CV / 평균 대비 소비 비율 / pandas·matplotlib.
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt

# 출력할 열의 생략 방지
pd.set_option("display.max_columns", None)

# 출력 화면의 가로 너비 설정
pd.set_option("display.width", 150)

# 천 단위 쉼표 및 소수점 둘째 자리까지 표시
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트의 최상위 폴더 위치
BASE_DIR = Path(__file__).resolve().parent.parent

# 분석할 CSV 파일 위치
file_path = BASE_DIR / "data" / "original" / "monthly_consumption.csv"

# CSV 파일을 DataFrame으로 읽기
# CSV는 DataFrame으로 읽으며 실제 결측 수와 자료형을 출력해 통계 해석의 전제를 확인한다.
# 날짜 연속성·수집 완료 여부를 확정하는 별도 검증은 이 파일에 없다.
df = pd.read_csv(file_path)

# 처음 5개 행 출력
print(df.head())

# 전체 행과 열의 개수 확인
print(df.shape)

# 데이터 항목별 자료형 확인
print(df.dtypes)

# 데이터 항목별 결측값 개수 확인
print(df.isnull().sum())

# 사료 소비량의 기초 통계량 확인
print(df.describe())

# 사료 종류별 숫자 데이터 선택
feed = df[["rice_straw_kg",
           "concentrate_feed_kg",
           "corn_silage_kg_as_fed"]]

# 변동계수 계산
# CV=표본표준편차/평균×100(%)이다. std의 기본 ddof=1이며 사료별 평균 규모 차이를 나눠 상대 변동을 비교한다.
# mean/std는 결측을 건너뛰므로 실제 관측 수를 함께 봐야 하며 평균0에 대한 별도 방어는 없다.
cv = feed.std() / feed.mean() * 100

print("변동계수(%)")
print(cv.round(2))

# 평균 대비 소비량 비율 계산
# 각 월의 소비 kg를 해당 사료의 전체 월평균 kg로 나눠100을 곱한다. 100은 그 사료 평균 수준이다.
# 기간 전체 평균을 쓰는 탐색 지표이며 미래 예측의 시점별 설명변수로 계산한 것은 아니다.
concentrate = df["concentrate_feed_kg"] / df["concentrate_feed_kg"].mean() * 100
corn_silage = df["corn_silage_kg_as_fed"] / df["corn_silage_kg_as_fed"].mean() * 100

# 히스토그램 그리기
# bins=10은 구간 수, alpha는 겹친 두 분포의 투명도다. 세로축은 관측 빈도이지 소비량 kg가 아니다.
# axvline(100)은 평균 대비100% 기준이며 두 사료의 실제 kg가 같다는 의미는 아니다.
plt.hist(concentrate, bins=10, alpha=0.5, label="Concentrate")
plt.hist(corn_silage, bins=10, alpha=0.5, label="Corn Silage")

# 평균 기준선 표시
plt.axvline(100, color="black", linestyle="--")

plt.xlabel("Percentage of Mean (%)")
plt.ylabel("Frequency")
plt.legend()
plt.show()
