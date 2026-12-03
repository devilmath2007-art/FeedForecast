"""시험 복사본의 Uvicorn 실행과 파일 접근 감사. 기존 프로젝트 읽기를 차단한다."""
import asyncio,sys,os,json,threading
from pathlib import Path

async def main():
    root=Path(sys.argv[1]).resolve();original=Path(sys.argv[2]).resolve();port=int(sys.argv[3]);control=root/'.verification';stop=control/'stop.signal'
    original_key=os.path.normcase(str(original));root_key=os.path.normcase(str(root));access={};denied=[];writes=[]
    def key(path):
        if not isinstance(path,(str,bytes,os.PathLike)):return ''
        return os.path.normcase(os.path.abspath(os.fsdecode(path)))
    def under(p,parent):return p==parent or p.startswith(parent+os.sep)
    def audit(event,args):
        if event not in ['open','os.listdir','os.scandir','os.remove','os.rename','os.mkdir']:return
        p=key(args[0])
        if under(p,original_key):
            denied.append({'event':event,'path':p});raise PermissionError('original project access forbidden in isolated server')
        if under(p,root_key):
            access[p]=access.get(p,0)+1
            writing=(event=='open' and ((isinstance(args[1],str) and any(c in args[1] for c in 'wax+')) or (isinstance(args[2],int) and bool(args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))))) or event in ['os.remove','os.rename','os.mkdir']
            if writing and not under(p,key(control)):
                writes.append({'event':event,'path':p});raise PermissionError('runtime inputs/code are read only')
    sys.addaudithook(audit)
    sys.path.insert(0,str(root))
    import uvicorn
    from api.main import app
    from feedforecast import _legacy
    from unittest.mock import patch
    # sklearn import까지 첫 분석 요청에 남겨 실제 cold 요청 비용을 측정한다.
    original_operational=_legacy.operational;guards=[];guard_lock=threading.RLock()
    def guarded_operational():
        e=original_operational()
        with guard_lock:
            if not guards:
                for target,name in [(e.RandomForestClassifier,'fit'),(e.RandomForestRegressor,'fit'),(e,'train')]:
                    guard=patch.object(target,name,side_effect=AssertionError('stage43 real training forbidden'));guard.start();guards.append(guard)
        return e
    _legacy.operational=guarded_operational
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,workers=1,log_level='info'))
    task=asyncio.create_task(server.serve())
    while not server.started and not task.done():await asyncio.sleep(.02)
    if server.started:
        r=app.state.resources
        ready={'project_root':str(r.settings.project_root),'data_dir':str(r.settings.data_dir),'model_dir':str(r.settings.model_dir),'cwd':os.getcwd(),'python':sys.executable,'cached_models_before_first_analysis':r.service.models.loads,'data_loaded_before_first_analysis':r._bundle is not None,'operational_loaded_before_first_analysis':'operational' in _legacy._modules,'import_paths':list(sys.path)}
        (control/'ready.json').write_text(json.dumps(ready,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        while not task.done():
            if stop.exists():server.should_exit=True
            await asyncio.sleep(.1)
        await task
    finally:
        origins={name:str(getattr(module,'__file__','')) for name,module in sys.modules.items() if name.split('.')[0] in ['api','feedforecast']}
        (control/'file_access.json').write_text(json.dumps(dict(original_access_denied=denied,runtime_write_attempts=writes,trial_file_access=access,module_origins=origins,training_guard_count=len(guards),server_exit=not server.should_exit or not task.cancelled()),ensure_ascii=False,indent=2),encoding='utf-8')
        for g in reversed(guards):g.stop()

if __name__=='__main__':asyncio.run(main())
