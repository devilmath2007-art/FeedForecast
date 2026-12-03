# 학습 안내: 통합 사업자 자료를 Oracle V3 사업자 CSV 컬럼에 맞춰 변환한다.
# 학습 관점: 문자열 사업자번호 / NULL과 기본값 / CSV 출력.
# pandas는 표의 컬럼 변환과 CSV 입출력, pathlib는 소스 위치 기준 경로 구성에 사용한다.
import pandas as pd
from pathlib import Path

# 프로젝트 최상위 폴더
BASE_DIR = Path(__file__).resolve().parent.parent

# 원본 CSV 파일 경로
input_path = BASE_DIR / "data" / "integrated" / "businesses.csv"

# 변환된 CSV 파일 저장 경로
output_path = BASE_DIR / "data" / "oracle_v3" / "businesses.csv"

# 원본 데이터 읽기
# 아래 처리는 모듈 최상위에 있어 파일 실행뿐 아니라 가져오기에서도 입출력이 일어난다. 이번 주석 작업에서는 실행하지 않는다.
df = pd.read_csv(input_path)

# Oracle 테이블 구조에 맞는 DataFrame 생성
result = pd.DataFrame()

# B001 → 1, B002 → 2, B003 → 3
# 원본의 B 접두어를 제거해 숫자 키로 변환한다. 이 키와 10자리 문자열 사업자번호는 역할이 다르다.
result["business_id"] = df["business_id"].str[1:].astype(int)

# 테스트용 가상 사업자번호 생성
# 자리수 10의 0 채움 형식은 숫자가 아닌 문자열이다. CSV 재조회 시에도 문자열 자료형을 지정해야 앞자리 0을 보존할 수 있다.
result["business_number"] = result["business_id"].apply(
    lambda x: f"{x:010d}"
)

# 기존 사업자명 유지
result["business_name"] = df["business_name"]

# 선택 입력 항목
# 근거 없는 연락처·주소를 0으로 만들지 않고 미입력 값으로 남긴다. 생성 시각 기본값의 실제 적용은 적재 방식에 달려 있다.
result["contact_number"] = None
result["address"] = None

# 사업자 활성 상태
result["is_active"] = "Y"

# 생성 시각은 Oracle 입력 시 기본값 적용 예정
result["created_at"] = None
result["updated_at"] = None

# Oracle용 CSV 파일 저장
result.to_csv(output_path, index=False, encoding="utf-8-sig")

# 결과 확인
print(result.to_string(index=False))
print("\n전체 데이터 크기:", result.shape)
print("저장 위치:", output_path)