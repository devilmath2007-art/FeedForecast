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
def shift(values):
    return (pd.to_datetime(values, errors='raise') + pd.Timedelta(days=SHIFT_DAYS)).dt.strftime('%Y-%m-%d')
def cents(value):
    return int((Decimal(str(value))*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
def qty(values):
    return pd.Series(values).map(lambda x: cents(x)/100)
def load(name, folder='integrated'):
    return pd.read_csv(ROOT / 'data' / folder / (name+'.csv'), encoding='utf-8-sig')
def save(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding='utf-8-sig', float_format='%.2f')
def write_table(name, frame):
    # 누락 선택 컬럼/Oracle 기본값은 CSV에서 빈 값으로 표현한다.
    frame = frame.reindex(columns=SCHEMA[name]['columns'])
    for c in frame:
        if c == 'is_active': frame[c] = frame[c].fillna('Y')
    save(frame, OUT/(name+'.csv'))
    return frame
