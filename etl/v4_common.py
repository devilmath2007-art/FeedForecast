# 학습 안내: V4 성장 단계 배분과 원본 보존 검사를 위한 공통 도구를 제공한다.
# 학습 관점: 최대 잔여법 / 정수 0.01kg / 보존 해시.
"""V4 전용 공통 도구. V3 및 기존 분석은 수정하지 않는다."""
from pathlib import Path
import json, hashlib
from decimal import Decimal, ROUND_HALF_UP
# NumPy는 세 단계 수량 벡터 계산에, pandas는 표 입출력에, Decimal은 명시적인 십진 반올림에 사용한다.
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent.parent
V3=ROOT/'data/oracle_v3'; OUT=ROOT/'data/oracle_v4'; PROC=ROOT/'data/processed_v4'; REPORT=OUT/'reports'
SCHEMA=json.loads((ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8'))
STAGES=['GROWING','EARLY_FATTENING','LATE_FATTENING']; SUFFIX=['G','E','L']; LABEL=['육성기','비육 전기','비육 후기']
def read(name,folder=V3):return pd.read_csv(folder/(name+'.csv'),keep_default_na=False)
# 단일 kg 값을 절반 올림으로 0.01kg 정수화한다. cseries는 pandas의 수치 변환·round를 쓰는 별도 경로이므로 구현이 같은 것은 아니다.
def cents(x):return int((Decimal(str(x))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def cseries(s):return (pd.to_numeric(s)*100).round().astype('int64')
# 입력 total은 0.01kg 정수 총량, weights는 세 성장 단계의 상대 가중치다. 반환은 합계가 total과 같은 세 정수 수량이다.
def allocate(total,weights):
    # 최대 잔여법. 0가중치는 0으로 유지하고, 동률은 G/E/L 순이다.
    w=np.asarray(weights,dtype=float)
    if total==0:return np.zeros(3,dtype='int64')
    if w.sum()<=0:raise ValueError('양수 수량의 배분 근거 없음')
    # 이상 배분값=총량×가중치/가중치합을 먼저 내림하고, 남은 최소 단위를 소수 잔여가 큰 순서로 더한다. 독립 반올림으로 총량이 달라지는 문제를 피한다.
    exact=total*w/w.sum();result=np.floor(exact).astype('int64')
    for i in sorted(range(3),key=lambda i:-(exact[i]-result[i]))[:int(total-result.sum())]:result[i]+=1
    assert result.sum()==total and (result>=0).all()
    return result

def save(d,path,fmt='%.2f'):
    path.parent.mkdir(parents=True,exist_ok=True);d.to_csv(path,index=False,encoding='utf-8-sig',float_format=fmt)
# 스키마 컬럼 순서에 맞춘 CSV만 생성한다. 테이블·컬럼을 새로 정의하거나 실제 데이터베이스에 연결하는 함수는 아니다.
def table(t,d):
    f=pd.DataFrame(d).reindex(columns=SCHEMA[t]['columns']);save(f,OUT/(t+'.csv'));return f

# 기존 원본·분석·일부 ETL 코드의 바이트 해시를 모은다. 주석만 달라도 해시는 달라지므로 과거 보존 기록과 실행 코드 동일성은 별도 개념이다.
def protected():
    paths=[]
    for name in ['data/original','data/integrated','data/reference','data/oracle_v3','data/processed','analysis']:
        paths.extend(p for p in (ROOT/name).rglob('*') if p.is_file())
    paths+=list((ROOT/'data').glob('*.hwp'))+list(ROOT.glob('*V3.zip'))
    paths+=[p for p in (ROOT/'etl').glob('*') if p.is_file() and 'v4' not in p.name.lower()]
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

# 기존 기록이 있으면 현재 바이트 해시와 일치를 요구한다. 이번 작업에서는 이 함수를 실행하거나 과거 기준 해시를 갱신하지 않는다.
def protect():
    REPORT.mkdir(parents=True,exist_ok=True);p=REPORT/'protected_hashes.json';now=protected()
    if p.exists():assert now==json.loads(p.read_text(encoding='utf-8')),'기존 원본/코드/결과 변경 감지'
    else:p.write_text(json.dumps(now,ensure_ascii=False,indent=2),encoding='utf-8')
    return now
