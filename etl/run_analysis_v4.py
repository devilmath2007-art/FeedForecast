"""기존 분석의 V4 사본만 순서대로 실행한다. 37단계 이후 기능은 없다."""
import os,subprocess,sys,time
from v4_common import *
from prepare_analysis_v4 import prepare

def main():
    prepare();logdir=PROC/'logs';logdir.mkdir(parents=True,exist_ok=True);rows=[]
    env=os.environ.copy();env['MPLBACKEND']='Agg';env['PYTHONIOENCODING']='utf-8'
    for path in sorted((ROOT/'analysis_v4').glob('*.py')):
        start=time.monotonic()
        with (logdir/(path.stem+'.txt')).open('w',encoding='utf-8') as log:
            result=subprocess.run([sys.executable,'-u',str(path)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        rows.append(dict(script=path.name,returncode=result.returncode,elapsed_seconds=round(time.monotonic()-start,2),status='PASS' if result.returncode==0 else 'FAIL'))
        save(pd.DataFrame(rows),PROC/'analysis_execution_v4.csv')
        print(json.dumps(rows[-1]),flush=True)
        if result.returncode:raise RuntimeError(f'{path.name} 실패: {logdir}')
    assert protected()==json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8'))

if __name__=='__main__':main()
