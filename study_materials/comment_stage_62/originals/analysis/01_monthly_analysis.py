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
cv = feed.std() / feed.mean() * 100

print("변동계수(%)")
print(cv.round(2))

# 평균 대비 소비량 비율 계산
concentrate = df["concentrate_feed_kg"] / df["concentrate_feed_kg"].mean() * 100
corn_silage = df["corn_silage_kg_as_fed"] / df["corn_silage_kg_as_fed"].mean() * 100

# 히스토그램 그리기
plt.hist(concentrate, bins=10, alpha=0.5, label="Concentrate")
plt.hist(corn_silage, bins=10, alpha=0.5, label="Corn Silage")

# 평균 기준선 표시
plt.axvline(100, color="black", linestyle="--")

plt.xlabel("Percentage of Mean (%)")
plt.ylabel("Frequency")
plt.legend()
plt.show()
