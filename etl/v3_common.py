# 학습 안내: V3 변환의 날짜 이동·수량 반올림·스키마 순서 CSV 출력을 공유한다.
# 학습 관점: 1,421일 이동 / 십진 반올림 / 컬럼 순서.
"""Oracle V3 공통 설정. 원본을 읽기만 하며 업무 날짜만 이동한다."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import json
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'oracle_v3'
REPORT = OUT / 'reports'
SHIFT_DAYS = 1421
START = '2021-11-22'
END = '2026-11-21'
SCHEMA = json.loads((Path(__file__).parent / 'oracle_v3_schema.json').read_text(encoding='utf-8'))
# 날짜열을 파싱한 뒤 모든 값에 같은 1,421일을 더한다. 날짜 간 간격을 보존하는 이동이며 월별 합계는 별도로 재집계해야 한다.
def shift(values):
    return (pd.to_datetime(values, errors='raise') + pd.Timedelta(days=SHIFT_DAYS)).dt.strftime('%Y-%m-%d')
# kg를 0.01kg 단위 정수로 바꾼다. 문자열에서 Decimal을 생성하고 절반 올림을 명시하여 십진 소수점 정책을 고정한다.
def cents(value):
    return int((Decimal(str(value))*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
# 수량 목록을 0.01kg 정수로 반올림한 뒤 다시 kg 단위 Series로 반환한다. 포장 중량을 곱하는 환산 함수가 아니다.
def qty(values):
    return pd.Series(values).map(lambda x: cents(x)/100)
# 입력은 파일 기본명과 자료 폴더명, 반환값은 CSV 표다. 이 역사적 로더는 자료형 추론을 사용하므로 모든 식별자를 문자열로 보존하는 로더와 구분한다.
def load(name, folder='integrated'):
    return pd.read_csv(ROOT / 'data' / folder / (name+'.csv'), encoding='utf-8-sig')
# 출력 폴더를 만들고 한글 호환 BOM 및 소수 둘째 자리 표시 형식으로 CSV를 저장한다. 표시 형식과 내부 계산 정밀도는 다르다.
def save(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding='utf-8-sig', float_format='%.2f')
# 설계 스키마 순서로 컬럼을 재배열해 빈 테이블에도 헤더를 제공하고 변환 표를 반환한다. Oracle에 직접 적재하지 않는다.
def write_table(name, frame):
    # 누락 선택 컬럼/Oracle 기본값은 CSV에서 빈 값으로 표현한다.
    frame = frame.reindex(columns=SCHEMA[name]['columns'])
    for c in frame:
        if c == 'is_active': frame[c] = frame[c].fillna('Y')
    save(frame, OUT/(name+'.csv'))
    return frame
