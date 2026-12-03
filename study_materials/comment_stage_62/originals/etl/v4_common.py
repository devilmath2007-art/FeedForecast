"""V4 전용 공통 도구. V3 및 기존 분석은 수정하지 않는다."""
from pathlib import Path
import json, hashlib
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent.parent
V3=ROOT/'data/oracle_v3'; OUT=ROOT/'data/oracle_v4'; PROC=ROOT/'data/processed_v4'; REPORT=OUT/'reports'
SCHEMA=json.loads((ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8'))
STAGES=['GROWING','EARLY_FATTENING','LATE_FATTENING']; SUFFIX=['G','E','L']; LABEL=['육성기','비육 전기','비육 후기']
def read(name,folder=V3):return pd.read_csv(folder/(name+'.csv'),keep_default_na=False)
def cents(x):return int((Decimal(str(x))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def cseries(s):return (pd.to_numeric(s)*100).round().astype('int64')
def allocate(total,weights):
    # 최대 잔여법. 0가중치는 0으로 유지하고, 동률은 G/E/L 순이다.
    w=np.asarray(weights,dtype=float)
    if total==0:return np.zeros(3,dtype='int64')
    if w.sum()<=0:raise ValueError('양수 수량의 배분 근거 없음')
    exact=total*w/w.sum();result=np.floor(exact).astype('int64')
    for i in sorted(range(3),key=lambda i:-(exact[i]-result[i]))[:int(total-result.sum())]:result[i]+=1
    assert result.sum()==total and (result>=0).all()
    return result

def save(d,path,fmt='%.2f'):
    path.parent.mkdir(parents=True,exist_ok=True);d.to_csv(path,index=False,encoding='utf-8-sig',float_format=fmt)
def table(t,d):
    f=pd.DataFrame(d).reindex(columns=SCHEMA[t]['columns']);save(f,OUT/(t+'.csv'));return f

def protected():
    paths=[]
    for name in ['data/original','data/integrated','data/reference','data/oracle_v3','data/processed','analysis']:
        paths.extend(p for p in (ROOT/name).rglob('*') if p.is_file())
    paths+=list((ROOT/'data').glob('*.hwp'))+list(ROOT.glob('*V3.zip'))
    paths+=[p for p in (ROOT/'etl').glob('*') if p.is_file() and 'v4' not in p.name.lower()]
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

def protect():
    REPORT.mkdir(parents=True,exist_ok=True);p=REPORT/'protected_hashes.json';now=protected()
    if p.exists():assert now==json.loads(p.read_text(encoding='utf-8')),'기존 원본/코드/결과 변경 감지'
    else:p.write_text(json.dumps(now,ensure_ascii=False,indent=2),encoding='utf-8')
    return now
