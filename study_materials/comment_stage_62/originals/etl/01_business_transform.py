import pandas as pd
from pathlib import Path

# 프로젝트 최상위 폴더
BASE_DIR = Path(__file__).resolve().parent.parent

# 원본 CSV 파일 경로
input_path = BASE_DIR / "data" / "integrated" / "businesses.csv"

# 변환된 CSV 파일 저장 경로
output_path = BASE_DIR / "data" / "oracle_v3" / "businesses.csv"

# 원본 데이터 읽기
df = pd.read_csv(input_path)

# Oracle 테이블 구조에 맞는 DataFrame 생성
result = pd.DataFrame()

# B001 → 1, B002 → 2, B003 → 3
result["business_id"] = df["business_id"].str[1:].astype(int)

# 테스트용 가상 사업자번호 생성
result["business_number"] = result["business_id"].apply(
    lambda x: f"{x:010d}"
)

# 기존 사업자명 유지
result["business_name"] = df["business_name"]

# 선택 입력 항목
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