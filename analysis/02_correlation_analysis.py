# 학습 안내: 월 길이를 보정한 사료 소비량의 변동·상관·연도별 패턴을 비교한다.
# 학습 관점: 월 소비 kg→일평균 kg / CV·피어슨 상관 / 월·연도 피벗.
import pandas as pd
from pathlib import Path

# 출력 형식 설정
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 150)
pd.options.display.float_format = "{:,.2f}".format

# 프로젝트 최상위 폴더 경로
BASE_DIR = Path(__file__).resolve().parent.parent

# CSV 파일 읽기
file_path = BASE_DIR / "data" / "original" / "monthly_consumption.csv"
df = pd.read_csv(file_path)

# 문자열을 날짜형으로 변환
df["month"] = pd.to_datetime(df["month"])

# 해당 월의 전체 일수 계산
# 실제 달력 월의 일수를 사용해 월 합계를 하루 평균으로 나눈다. 윤년·월 길이 차이를 반영한다.
df["days"] = df["month"].dt.days_in_month

# 사료별 일평균 소비량 계산
df["daily_rice"] = df["rice_straw_kg"] / df["days"]
df["daily_concentrate"] = df["concentrate_feed_kg"] / df["days"]
df["daily_corn"] = df["corn_silage_kg_as_fed"] / df["days"]

# 처음 5개 행 출력
print(df[["month", "days", "daily_rice",
          "daily_concentrate", "daily_corn"]].head())

# 월별 소비량 데이터
monthly = df[["rice_straw_kg",
              "concentrate_feed_kg",
              "corn_silage_kg_as_fed"]]

# 일평균 소비량 데이터
daily = df[["daily_rice",
            "daily_concentrate",
            "daily_corn"]]

# 전처리 전후 변동계수 계산
# 월 합계와 일평균의 CV=표본표준편차/평균×100을 비교한다. 값 차이 일부는 월 길이의 영향이다.
monthly_cv = monthly.std() / monthly.mean() * 100
daily_cv = daily.std() / daily.mean() * 100

# 비교 결과를 하나의 표로 구성
# values를 사용해 열 이름 인덱스 대신 행 순서대로 연결한다. 사료 선택 순서와 지정한 한글 인덱스가 일치해야 한다.
result = pd.DataFrame({
    "월별 변동계수(%)": monthly_cv.values,
    "일평균 변동계수(%)": daily_cv.values
}, index=["볏짚", "배합사료", "옥수수 사일리지"])

print(result)

# 사료별 일평균 소비량의 상관계수 계산
# 기본 피어슨 r=cov(X,Y)/(sX·sY)는 선형 동반 변동을 -1~1로 요약한다.
# 결측은 변수쌍별 관측에서 제외되며 상관 자체가 급이 인과관계나 예측 성능을 입증하지 않는다.
correlation = daily.corr()

print("사료별 상관계수")
print(correlation)

# 연도와 월을 분리
df["year"] = df["month"].dt.year
df["month_num"] = df["month"].dt.month

# 연도별, 월별 배합사료 일평균 소비량 비교
# 월 번호를 행, 연도를 열로 배치하며 같은 셀에 여러 관측이 있으면 기본 평균으로 요약한다.
seasonal = df.pivot_table(
    index="month_num",
    columns="year",
    values="daily_concentrate"
)

print(seasonal)

# 연도별 배합사료 일평균 소비량의 기초 통계
# 일평균을 연도별로 다시 요약한다. 연도별 관측 월 수가 다를 수 있으며 CV의 평균0 방어는 없다.
yearly = df.groupby("year")["daily_concentrate"].agg(
    ["mean", "std", "min", "max"]
)

# 연도별 변동계수 계산
yearly["CV(%)"] = yearly["std"] / yearly["mean"] * 100

print(yearly)