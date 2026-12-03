"""Windows BAT control plane. No installation, model training, or force-kill."""
import argparse,ast,contextlib,ctypes,ctypes.wintypes as wt,importlib,importlib.metadata as md
import json,os,platform,re,socket,subprocess,sys,time,urllib.request,urllib.error,uuid,webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUNTIME=ROOT/'.feedforecast_runtime'

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def atomic(path,data):
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)

def identity(pid):
    """PID reuse protection, from the kernel rather than a status JSON claim."""
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenProcess.restype=wt.HANDLE
    kernel.CloseHandle.argtypes=[wt.HANDLE]
    kernel.GetProcessTimes.argtypes=[wt.HANDLE,*([ctypes.POINTER(wt.FILETIME)]*4)]
    kernel.QueryFullProcessImageNameW.argtypes=[wt.HANDLE,wt.DWORD,wt.LPWSTR,ctypes.POINTER(wt.DWORD)]
    h=kernel.OpenProcess(0x1000,False,int(pid))
    if not h:return None
    try:
        created,ended,k,u=(wt.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(h,ctypes.byref(created),ctypes.byref(ended),ctypes.byref(k),ctypes.byref(u)):return None
        # A handle to a terminated process may still exist until its parent reaps it.
        if ended.dwLowDateTime or ended.dwHighDateTime:return None
        buf=ctypes.create_unicode_buffer(32768);size=wt.DWORD(len(buf))
        if not kernel.QueryFullProcessImageNameW(h,0,buf,ctypes.byref(size)):return None
        return dict(pid=int(pid),created_ticks=(created.dwHighDateTime<<32)|created.dwLowDateTime,executable=str(Path(buf.value).resolve()))
    finally:kernel.CloseHandle(h)

def owned(state):
    try:
        if Path(state['project_root']).resolve()!=ROOT or not re.fullmatch('[a-f0-9]{32}',state['token']):return False
        now=identity(state['pid'])
        return bool(now and now['created_ticks']==state['identity']['created_ticks'] and os.path.normcase(now['executable'])==os.path.normcase(state['identity']['executable']))
    except (KeyError,TypeError,ValueError,OSError):return False

def config():
    values={}
    for node in ast.parse((ROOT/'api/config.py').read_text(encoding='utf-8-sig')).body:
        if isinstance(node,ast.Assign):
            for n in node.targets:
                if isinstance(n,ast.Name) and n.id in ['HOST','PORT']:values[n.id]=ast.literal_eval(node.value)
    if values.get('HOST')!='127.0.0.1' or not isinstance(values.get('PORT'),int) or not 1<=values['PORT']<=65535:raise RuntimeError('지원하는 로컬 HOST/PORT 설정이 아닙니다.')
    return values['HOST'],values['PORT']

@contextlib.contextmanager
def file_lock(path):
    import msvcrt
    path.parent.mkdir(parents=True,exist_ok=True)
    f=path.open('a+b');f.seek(0,2)
    if f.tell()==0:f.write(b'0');f.flush()
    f.seek(0)
    try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        f.close();raise RuntimeError('실행/종료 요청이 이미 처리 중입니다. 잠시 후 다시 실행하세요.') from None
    try:yield
    finally:
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1);f.close()

def probe():
    errors=[];versions={};expected=read(ROOT/'data/processed_v4/web_stage_56/launch_requirements_56.json')
    if sys.version_info[:2]!=(3,12) or sys.maxsize<=2**32:errors.append('저장 모델 기준 Python 3.12 64-bit가 필요합니다.')
    modules={'fastapi':'fastapi','uvicorn':'uvicorn','pydantic':'pydantic','numpy':'numpy','pandas':'pandas','scikit-learn':'sklearn','joblib':'joblib','tzdata':'tzdata'}
    for name,module in modules.items():
        try:versions[name]=md.version(name);importlib.import_module(module)
        except Exception as e:errors.append(name+': 설치/로드 확인 실패 ('+str(e)+')')
    for name in ['numpy','pandas','scikit-learn','joblib']:
        if name in versions and versions[name]!=expected['versions'][name]:errors.append(f"{name}: 저장 모델 검증 버전 {expected['versions'][name]} 필요, 현재 {versions[name]}")
    for name in ['fastapi','uvicorn','pydantic']:
        if name in versions:
            def parts(v):return tuple(int(x) for x in __import__('re').findall(r'\d+',v)[:3])
            if parts(versions[name])<parts(expected['versions'][name]) or parts(versions[name])[0]!=parts(expected['versions'][name])[0]:errors.append(f'{name}: 검증 기준보다 낮거나 주 버전이 다릅니다 ({versions[name]}).')
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo('Asia/Seoul')
    except Exception as e:errors.append('Asia/Seoul 시간대 확인 실패: '+str(e))
    print(json.dumps(dict(ok=not errors,python=sys.executable,python_version=platform.python_version(),versions=versions,errors=errors),ensure_ascii=False))
    return 0 if not errors else 1

def request_stop(state):
    if not owned(state):raise RuntimeError('서버 PID/생성 시각/프로젝트가 일치하지 않습니다. 다른 프로세스는 종료하지 않습니다.')
    atomic(RUNTIME/(state['token']+'.stop.json'),dict(token=state['token'],requested_at=time.time()))

def fetch(path,timeout=30):
    host,port=config()
    # Ignore system proxy settings for local control traffic.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f'http://{host}:{port}'+path,timeout=timeout) as f:return json.load(f)

def open_browser(url):
    try:
        if not webbrowser.open(url,new=2):raise RuntimeError('기본 브라우저 열기 실패')
        print('브라우저 열기 요청 완료: '+url)
    except Exception as e:print('브라우저 자동 열기 실패. 직접 접속하세요: '+url+' ('+str(e)+')')

def start():
    host,port=config();url=f'http://{host}:{port}/'
    with file_lock(RUNTIME/'control.lock'):
        state=read(RUNTIME/'state.json') if (RUNTIME/'state.json').exists() else {}
        if owned(state):
            if state.get('state')=='RUNNING':
                print('FeedForecast 서버가 이미 실행 중입니다. 중복 실행하지 않습니다. '+url)
                open_browser(url);return 0
            raise RuntimeError('기존 FeedForecast 서버가 시작/종료 처리 중입니다. 완료 후 다시 요청하세요.')
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex((host,port))==0:raise RuntimeError(f'포트 {port}가 사용 중입니다. 다른 프로그램 또는 직접 실행한 run_api.py를 확인하세요. 기존 프로세스를 종료하지 않았습니다.')
        token=uuid.uuid4().hex;logpath=RUNTIME/'server.log'
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
        with logpath.open('a',encoding='utf-8') as log:
            child=subprocess.Popen([sys.executable,'-B','-X','utf8',str(ROOT/'launcher/server_runner.py'),'--token',token],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print(f'FeedForecast 시작 중 (PID {child.pid}). 준비 상태를 확인합니다...',flush=True)
        deadline=time.monotonic()+90;state={}
        try:
            while time.monotonic()<deadline:
                if child.poll() is not None:raise RuntimeError('서버가 준비되기 전에 종료되었습니다. '+str(logpath))
                try:state=read(RUNTIME/'state.json')
                except (FileNotFoundError,ValueError):time.sleep(.1);continue
                if state.get('token')==token and state.get('state')=='RUNNING' and owned(state):
                    if fetch('/health').get('application')!='FeedForecast AI Analysis API':raise RuntimeError('서버 응답 식별 불일치')
                    fetch('/web-api/config');fetch('/api/v1/status')
                    # Readiness can take time; a separate Stop request must not be bypassed.
                    state=read(RUNTIME/'state.json')
                    if state['token']!=token or state['state']!='RUNNING' or not owned(state):raise RuntimeError('준비 확인 중 종료 요청 또는 서버 상태 변경')
                    print('서버·웹 자료·분석 준비 상태 정상. '+url,flush=True);open_browser(url);return 0
                time.sleep(.1)
            raise RuntimeError('90초 내 서버 준비를 확인하지 못했습니다. '+str(logpath))
        except Exception:
            if state.get('token')==token and owned(state):request_stop(state)
            raise

def stop():
    # No package imports or environment probe are needed to stop a tracked server.
    with file_lock(RUNTIME/'control.lock'):
        if not (RUNTIME/'state.json').exists():print('BAT로 실행한 FeedForecast 서버 기록이 없습니다. IntelliJ 직접 실행은 해당 콘솔에서 Ctrl+C로 종료하세요.');return 0
        state=read(RUNTIME/'state.json')
        if not owned(state):print('이 프로젝트의 실행 중인 관리 서버가 없습니다. 다른 Python 프로세스는 종료하지 않습니다.');return 0
        request_stop(state);print('FeedForecast에 정상 종료를 요청했습니다. 진행 중인 요청·분석·결과 저장이 끝날 때까지 기다립니다.',flush=True)
    deadline=time.monotonic()+120;last=None
    while owned(state) and time.monotonic()<deadline:
        current=read(RUNTIME/'state.json');active=current.get('active_analysis')
        if active and active!=last:print('분석 완료 대기: '+str(active),flush=True);last=active
        time.sleep(.2)
    if owned(state):print('분석/저장 또는 서버 종료가 계속 진행 중입니다. 강제 종료하지 않았습니다. 잠시 후 종료 BAT를 다시 실행해 확인하세요.');return 2
    current=read(RUNTIME/'state.json')
    if current.get('state')!='STOPPED':raise RuntimeError('프로세스가 종료되었지만 정상 종료 기록이 없습니다. server.log와 분석 이력을 확인하세요.')
    print('FeedForecast 정상 종료 완료. 다른 Python 프로그램은 종료하지 않았습니다.');return 0

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['probe','start','stop']);args=p.parse_args()
    try:return {'probe':probe,'start':start,'stop':stop}[args.action]()
    except Exception as e:print('오류: '+str(e),flush=True);return 1
if __name__=='__main__':sys.exit(main())
