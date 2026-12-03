"""복사본 HTTP: 원 프로젝트 접근·외부 연결·학습·예측 재계산을 차단한다."""
import asyncio,sys,os,json
from pathlib import Path
async def main():
    root=Path(sys.argv[1]).resolve();original=Path(sys.argv[2]).resolve();port=int(sys.argv[3]);control=root/'.verification'
    denied=[];external=[];access=set();original_key=os.path.normcase(str(original))
    def audit(event,args):
        if event in ['open','os.listdir','os.scandir'] and isinstance(args[0],(str,bytes,os.PathLike)):
            p=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
            if p==original_key or p.startswith(original_key+os.sep):
                denied.append(dict(event=event,path=p));raise PermissionError('original project blocked')
            if p.startswith(os.path.normcase(str(root))+os.sep):access.add(p)
        if event=='socket.connect':
            address=args[1]
            if isinstance(address,tuple) and address[0] not in ['127.0.0.1','::1']:
                external.append(str(address));raise PermissionError('non-loopback network blocked')
    sys.addaudithook(audit);sys.path.insert(0,str(root))
    from unittest.mock import patch
    from feedforecast import AnalysisService
    from feedforecast import demand_forecast
    guards=[patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('no training')),patch.object(demand_forecast,'compute',side_effect=AssertionError('no prediction recomputation'))]
    for g in guards:g.start()
    import uvicorn
    from api.main import app
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,workers=1,log_level='warning'))
    task=asyncio.create_task(server.serve())
    while not server.started and not task.done():await asyncio.sleep(.05)
    (control/'ready.json').write_text(json.dumps(dict(root=str(root),cwd=os.getcwd(),executable=sys.executable,port=port,training_blocked=True,prediction_recomputation_blocked=True,external_network_blocked=True)),encoding='utf-8')
    try:
        while not task.done():
            if (control/'stop.signal').exists():server.should_exit=True
            await asyncio.sleep(.1)
        await task
    finally:
        (control/'access.json').write_text(json.dumps(dict(original_access_attempts=denied,external_network_attempts=external,accessed_copy_files=sorted(access),module_origins={n:getattr(m,'__file__',None) for n,m in sys.modules.items() if n.split('.')[0] in ['api','feedforecast']}),ensure_ascii=False,indent=2),encoding='utf-8')
        for g in reversed(guards):g.stop()
if __name__=='__main__':asyncio.run(main())
