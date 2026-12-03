"""웹 등록 자료와 기존43단계 실행 파일 목록을 재사용한 실제 복사본."""
import csv,json,shutil,subprocess,sys,uuid,hashlib,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_56'
sys.path.insert(0,str(R))
from feedforecast.web_result_store import WebResultStore
def start(project,cwd):
    control=project/'.verification'
    stop=control/'stop.signal'
    if stop.exists():stop.unlink() # 이 시험이 만든 제어 신호만 제거
    log=(control/'server.log').open('a',encoding='utf-8')
    p=subprocess.Popen([sys.executable,'-I','-B','-X','utf8',str(control/'serve_isolated.py'),str(project),str(R),'8126'],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    log.close();return p.pid
def main():
    base=Path('C:/FeedForecast_Web_Test_56_'+uuid.uuid4().hex[:8]);project=base/'Portable Web Project';cwd=base/'External CWD';project.mkdir(parents=True);cwd.mkdir()
    files=set()
    with (R/'data/processed_v4/standalone_stage_43/copy_manifest_43.csv').open(encoding='utf-8-sig') as f:
        files.update(Path(row['relative_path']) for row in csv.DictReader(f))
    for folder in ['api','feedforecast','web']:
        files.update(p.relative_to(R) for p in (R/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    store=WebResultStore(R);files.update(store.resolve(d).relative_to(R) for d in store.registry())
    files.update([Path('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json'),Path('data/processed_v4/inventory_stage_40/latest_run_v4.json'),Path('data/processed_v4/web_stage_52/view_lineage_52.json')])
    files.update(p.relative_to(R) for p in (R/'data/processed_v4/web_runs_stage_53').rglob('*') if p.is_file() and p.name!='.execution.lock')
    for a in store.json('web/catalog/archive_runs.json'):files.add(Path(a['metadata_path']))
    rows=[]
    for rel in sorted(files):
        p=R/rel;t=project/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,t)
        digest=hashlib.sha256(p.read_bytes()).hexdigest();assert digest==hashlib.sha256(t.read_bytes()).hexdigest()
        rows.append(dict(relative_path=rel.as_posix(),bytes=p.stat().st_size,sha256=digest))
    control=project/'.verification';control.mkdir();shutil.copy2(Path(__file__).with_name('serve_isolated.py'),control/'serve_isolated.py')
    with (O/'portable_copy_manifest_56.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    pid=start(project,cwd)
    info=dict(base=str(base),project=str(project),cwd=str(cwd),pid=pid,port=8126,files=len(rows),bytes=sum(r['bytes'] for r in rows),same_pc=True,new_environment=False)
    (O/'portable_state_56.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(info))
if __name__=='__main__':main()
