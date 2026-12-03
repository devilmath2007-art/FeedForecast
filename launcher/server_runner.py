"""Supervise the unchanged run_api.main with Uvicorn's graceful shutdown."""
import asyncio,json,sys,time,argparse,contextlib
from pathlib import Path
from launcher import ROOT,RUNTIME,atomic,identity,file_lock,read

def main():
    p=argparse.ArgumentParser();p.add_argument('--token',required=True);token=p.parse_args().token
    if not __import__('re').fullmatch('[a-f0-9]{32}',token):raise ValueError('invalid session token')
    sys.path.insert(0,str(ROOT));import uvicorn,run_api
    state=dict(project_root=str(ROOT),token=token,pid=__import__('os').getpid(),identity=identity(__import__('os').getpid()),python_executable=sys.executable,state='STARTING',active_analysis=None,started_at=time.time())
    def save(status,**kwargs):state.update(state=status,**kwargs);atomic(RUNTIME/'state.json',state)
    async def serve(*args,**kwargs):
        server=uvicorn.Server(uvicorn.Config(*args,**kwargs));task=asyncio.create_task(server.serve());stopping=False
        try:
            while not task.done():
                if server.started and state['state']=='STARTING':save('RUNNING')
                flag=RUNTIME/(token+'.stop.json')
                if flag.exists() and not stopping:
                    try:valid=read(flag).get('token')==token
                    except (OSError,ValueError):valid=False
                    if valid:
                        stopping=True
                        # Stop accepting connections. Uvicorn drains in-flight HTTP;
                        # the existing lifespan waits for WebJobs' executor to finish.
                        # Uvicorn wraps ASGI apps; import the actual existing app state.
                        from api.main import app
                        manager=getattr(app.state,'web_jobs',None)
                        active=getattr(manager,'active',None)
                        save('STOPPING',active_analysis=active);print('정상 종료 요청: 진행 중 분석/저장 완료 대기',active,flush=True);server.should_exit=True
                await asyncio.sleep(.1)
            await task
            if not server.started:save('FAILED',error='포트 바인딩 또는 서버 시작 실패')
            else:save('STOPPED',active_analysis=None,stopped_at=time.time())
        except BaseException as e:
            save('FAILED',error=str(e));raise
    def supervised_run(*args,**kwargs):return asyncio.run(serve(*args,**kwargs))
    with file_lock(RUNTIME/'server.lock'):
        save('STARTING')
        uvicorn.run=supervised_run
        run_api.main()
if __name__=='__main__':main()
