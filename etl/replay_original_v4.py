"""원본 생성 스크립트의 난수 순서를 유지한 읽기 전용 재현.
원본 write/locate 함수만 메모리 수집 및 기존 reference 경로로 바꾼다.
"""
import contextlib, io, re
from v4_common import *

def replay():
    source=ROOT/'data/original/generate.py';code=source.read_text(encoding='utf-8-sig')
    a=code.index('def locate(name):');b=code.index('def read(path):',a)
    code=code[:a]+"def locate(name):\n    return ROOT/'data/reference'/name\n"+code[b:]
    a=code.index('def write(name, header, rows):');b=code.index('raw=read(',a)
    code=code[:a]+"def write(name, header, rows):\n    collected[name]=pd.DataFrame(list(rows),columns=header)\n"+code[b:]
    replacements={
     'date=dt.date(m.year,m.month,d); q=np.zeros(3)':'date=dt.date(m.year,m.month,d); q=np.zeros(3); components=np.zeros((3,3))',
     'if counts[i]:q+=profiles[s][rng.integers(len(profiles[s]),size=counts[i])].sum(axis=0)':'if counts[i]:\n                    components[i]=profiles[s][rng.integers(len(profiles[s]),size=counts[i])].sum(axis=0); q+=components[i]',
     'q[1]*=factor[m]':'q[1]*=factor[m]; components[:,1]*=factor[m]',
     'q*=np.clip(rng.normal(1,.035,3),.88,1.12)':'noise=np.clip(rng.normal(1,.035,3),.88,1.12); q*=noise; components*=noise\n            for j in range(3): raw_stage[(date.isoformat(),f,ids[j])]=components[:,j].copy()'}
    for old,new in replacements.items():
        assert code.count(old)==1,old;code=code.replace(old,new)
    namespace={'__file__':str(source),'ROOT':ROOT,'pd':pd,'collected':{},'raw_stage':{}}
    with contextlib.redirect_stdout(io.StringIO()):exec(compile(code,str(source)+' [read-only replay]','exec'),namespace)
    checks=[]
    for name in ['farm_daily_consumption.csv','farm_monthly_herd.csv','farm_orders.csv','farms.csv','stage_profiles.csv']:
        expected=pd.read_csv(ROOT/'data/original'/name);actual=namespace['collected'][name]
        pd.testing.assert_frame_equal(expected,actual,check_dtype=False,check_exact=True)
        checks.append(dict(file=name,rows=len(expected),status='PASS',method='원본 난수/샘플링/계산 순서 재현; 원본 쓰기 없음'))
    herd=namespace['collected']['farm_monthly_herd.csv']
    assert len(herd)==1800 and herd.farm_id.nunique()==30 and herd.month.nunique()==60
    assert herd.head_count.eq(herd[['growing','early_fattening','late_fattening']].sum(axis=1)).all()
    save(pd.DataFrame(checks),PROC/'replay_validation_v4.csv')
    means=namespace['means'];coeff=pd.DataFrame(means,columns=['P001','P002','P003']);coeff.insert(0,'feeding_stage',STAGES)
    save(coeff,REPORT/'stage_coefficients.csv','%.12f')
    return namespace['raw_stage']

if __name__=='__main__':
    protect();print('replay entries:',len(replay()))
