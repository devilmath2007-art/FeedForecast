"""Actual BAT lifecycle tests; AI study/training is not replayed."""
import json,os,subprocess,sys,time,uuid,shutil,urllib.request,socket,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/launcher_stage_57'
EVIDENCE=[]
def save(): (O/'launcher_checks_57.json').write_text(json.dumps(EVIDENCE,ensure_ascii=False,indent=2),encoding='utf-8')
def check(name,ok,**detail):
    EVIDENCE.append(dict(name=name,passed=bool(ok),**detail));save();assert ok,name
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def bat(project,action,env=None,cwd=None):
    environment=dict(os.environ,FEEDFORECAST_NO_PAUSE='1');environment.pop('FEEDFORECAST_PYTHON',None)
    if env:environment.update(env)
    t=time.perf_counter()
    # /s quoting supports a BAT filename containing spaces; cwd is deliberately external.
    command='"'+os.environ['COMSPEC']+'" /d /s /c ""'+str(project/('FeedForecast_'+action+'.bat'))+'""'
    p=subprocess.run(command,cwd=cwd or R.parent,env=environment,capture_output=True,encoding='utf-8',errors='replace',timeout=180,creationflags=subprocess.CREATE_NO_WINDOW)
    log=O/(action.lower()+'_'+uuid.uuid4().hex[:8]+'.log');log.write_text(p.stdout+p.stderr,encoding='utf-8')
    return p.returncode,p.stdout+p.stderr,time.perf_counter()-t,str(log)
def fixture(listen=False):
    base=O/('fixture_'+uuid.uuid4().hex[:8]);base.mkdir();ready=base/'ready';stop=base/'stop'
    code="import pathlib,socket,time,sys; p=pathlib.Path(sys.argv[1]); s=socket.socket(); "
    code+=("s.bind(('127.0.0.1',8000));s.listen(); " if listen else '')
    code+="(p/'ready').write_text('ready');\nwhile not (p/'stop').exists():time.sleep(.05)\ns.close()"
    proc=subprocess.Popen([sys.executable,'-B','-c',code,str(base)],creationflags=subprocess.CREATE_NO_WINDOW)
    deadline=time.monotonic()+5
    while not ready.exists() and time.monotonic()<deadline:time.sleep(.05)
    assert ready.exists();return proc,stop
def json_http(path,body=None):
    data=None if body is None else json.dumps(body).encode();req=urllib.request.Request('http://127.0.0.1:8000'+path,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as f:return json.load(f)
def main():
    state=read(R/'.feedforecast_runtime/state.json');original=state.copy()
    check('root_BAT_actual_start_and_readiness',state['state']=='RUNNING' and json_http('/health')['status']=='OK',pid=state['pid'],token=state['token'])
    # One extra launch already tested interactively; repeat here records exact PID/token invariance.
    code,text,seconds,log=bat(R,'Start');after=read(R/'.feedforecast_runtime/state.json')
    check('duplicate_no_second_server',code==0 and after['pid']==state['pid'] and after['token']==state['token'],seconds=seconds,log=log)
    unrelated,finish=fixture()
    try:
        code,text,seconds,log=bat(R,'Stop')
        check('root_BAT_graceful_stop',code==0 and read(R/'.feedforecast_runtime/state.json')['state']=='STOPPED',seconds=seconds,log=log)
        check('other_Python_survived_Stop',unrelated.poll() is None,pid=unrelated.pid)
        # A stale/reused PID must never be acted on. Only this new launcher's runtime file is a fixture.
        saved=(R/'.feedforecast_runtime/state.json').read_bytes();fake=read(R/'.feedforecast_runtime/state.json');fake['pid']=unrelated.pid;fake['identity']['created_ticks']+=1
        (R/'.feedforecast_runtime/state.json').write_text(json.dumps(fake),encoding='utf-8')
        try:
            code,text,seconds,log=bat(R,'Stop');check('stale_PID_rejected',code==0 and unrelated.poll() is None,log=log)
        finally:(R/'.feedforecast_runtime/state.json').write_bytes(saved)
    finally:finish.write_text('stop');unrelated.wait(timeout=5)
    listener,finish=fixture(True)
    try:
        code,text,seconds,log=bat(R,'Start');check('port_conflict_no_kill',code!=0 and '8000' in text and listener.poll() is None,seconds=seconds,log=log)
        code,text,seconds,log=bat(R,'Stop');check('unmanaged_listener_not_stopped',listener.poll() is None,log=log)
    finally:finish.write_text('stop');listener.wait(timeout=5)
    code,text,seconds,log=bat(R,'Start',{'FEEDFORECAST_PYTHON':str(O/'No Such Python.exe')})
    check('missing_Python_clear_error',code!=0 and 'FEEDFORECAST_PYTHON' in text,log=log)
    plain=shutil.which('python')
    code,text,seconds,log=bat(R,'Start',{'FEEDFORECAST_PYTHON':plain})
    check('missing_libraries_clear_error_no_install',code!=0 and ('Environment unavailable' in text or 'probe failed' in text),python=plain,seconds=seconds,log=log)
    # Reuse stage56's actual independent copy, preserving its old studies/results.
    previous=read(R/'data/processed_v4/web_stage_56/portable_state_56.json');project=Path(previous['project']);cwd=Path(previous['cwd'])
    files=['FeedForecast_Start.bat','FeedForecast_Stop.bat','README_KR.md','launcher/launcher.py','launcher/server_runner.py','launcher/FeedForecast.ps1','data/processed_v4/web_stage_56/launch_requirements_56.json']
    for name in files:
        target=project/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/name,target)
    code,text,seconds,log=bat(project,'Start',cwd=cwd)
    check('space_path_external_cwd_start',code==0 and read(project/'.feedforecast_runtime/state.json')['state']=='RUNNING',project=str(project),cwd=str(cwd),seconds=seconds,log=log)
    # Stop from the original project must not stop the copied project's server.
    copied=read(project/'.feedforecast_runtime/state.json');code,text,seconds,log=bat(R,'Stop')
    check('different_project_server_protected',json_http('/health')['status']=='OK' and read(project/'.feedforecast_runtime/state.json')['pid']==copied['pid'],log=log)
    job=json_http('/web-api/execution/runs',{'operations':['data_check'],'forecast_base_date':'2026-11-21'})
    jobfile=project/'data/processed_v4/web_runs_stage_53'/job['run_id']/'job.json'
    deadline=time.monotonic()+5
    while read(jobfile)['state']=='QUEUED' and time.monotonic()<deadline:time.sleep(.05)
    before=read(jobfile);check('real_analysis_running_before_stop',before['state']=='RUNNING',run_id=job['run_id'])
    code,text,seconds,log=bat(project,'Stop',cwd=cwd);final=read(jobfile);state=read(project/'.feedforecast_runtime/state.json')
    check('active_analysis_safe_completion',code==0 and final['state']=='COMPLETED' and bool(final['tables']) and state['state']=='STOPPED',seconds=seconds,analysis_seconds=final['elapsed_seconds'],run_id=job['run_id'],log=log)
    check('active_analysis_detected',job['run_id'] in text or job['run_id'] in (project/'.feedforecast_runtime/server.log').read_text(encoding='utf-8'),log=log)
    for table in final['tables']:check('completed_result_integrity_'+table['id'],hashlib.sha256((project/table['path']).read_bytes()).hexdigest()==table['sha256'])
    (O/'copy_launch_state_57.json').write_text(json.dumps(dict(project=str(project),cwd=str(cwd),state=state,job=final),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(passed=True,checks=len(EVIDENCE))))
if __name__=='__main__':main()
