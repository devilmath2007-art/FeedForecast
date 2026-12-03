"""기존 검증 함수를 재사용한 46·47 최종 회귀. 원본 산출물에는 쓰지 않는다."""
import sys,json,csv,hashlib,shutil,socket,subprocess,time,uuid,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/final_validation_stage_46_47'
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests/stage42'))
import validate_http as http
http.OUT=OUT;http.CHECKS.clear();http.REG.clear();http.TIMES.clear()
CHECKS=http.CHECKS;REG=http.REG;TIMES=http.TIMES
def save(name,value):http.save(name,value)
def rows(name,data):http.table(name,data)
def check(name,value):http.check(name,value)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(args,cwd=ROOT):
    return subprocess.run([sys.executable,'-B','-X','utf8',*args],cwd=cwd,capture_output=True,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def main():
    # 이전 시험은 예비 결과이며 아래는 최종 코드 기준 실행이다.
    for stage,n in [('stage41',74),('stage42',35),('stage46_47',14)]:
        result=run(['-m','unittest','discover','-s','tests/'+stage,'-v']);save('final_unit_'+stage+'.log',result.stdout+result.stderr)
        check(stage+'_unit_tests',result.returncode==0 and f'Ran {n} tests' in result.stderr)
        print(stage,'PASS',n,flush=True)
    base=Path('C:/FeedForecast_Final_Test_46_47_'+uuid.uuid4().hex[:8]);base.mkdir()
    project=base/'Portable Project';project.mkdir();cwd=base/'External CWD';cwd.mkdir()
    previous=list(csv.DictReader((ROOT/'data/processed_v4/standalone_stage_43/copy_manifest_43.csv').open(encoding='utf-8-sig')))
    files={Path(r['relative_path']) for r in previous}
    files|={p.relative_to(ROOT) for folder in ['api','feedforecast'] for p in (ROOT/folder).glob('*.py')}
    manifest=[]
    for rel in sorted(files):
        source=ROOT/rel;target=project/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
        h=sha(source);check('copy_'+str(rel),sha(target)==h);manifest.append(dict(relative_path=str(rel),source_sha256=h,copy_absolute=str(target),bytes=target.stat().st_size))
    rows('runtime_copy_manifest.csv',manifest)
    control=project/'.verification';control.mkdir()
    shutil.copy2(ROOT/'tests/stage43/serve_isolated.py',control/'serve_isolated.py')
    shutil.copy2(Path(__file__).with_name('portable_probe.py'),control/'portable_probe.py')
    save('trial_location.json',dict(project=str(project),cwd=str(cwd),original=str(ROOT)))
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();url=f'http://127.0.0.1:{port}'
    log=(OUT/'isolated_http.log').open('w',encoding='utf-8');start=time.perf_counter()
    proc=subprocess.Popen([sys.executable,'-I','-B','-X','utf8',str(control/'serve_isolated.py'),str(project),str(ROOT),str(port)],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(400):
            if proc.poll() is not None:raise RuntimeError('server exited')
            if (control/'ready.json').exists():break
            time.sleep(.1)
        else:raise RuntimeError('server not ready')
        TIMES.append(dict(operation='server_start',seconds=time.perf_counter()-start,scope='new_process_until_ready'))
        ready=json.loads((control/'ready.json').read_text());save('server_ready.json',ready)
        check('cold_no_models',ready['cached_models_before_first_analysis']==0)
        check('cold_no_input',not ready['data_loaded_before_first_analysis'])
        check('cold_no_backend',not ready['operational_loaded_before_first_analysis'])
        check('external_cwd',Path(ready['cwd'])==cwd)
        code,_=http.request(url,'/health',label='health');check('GET_health',code==200)
        query=dict(detail='farm',scenarios=['BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY'])
        code,full=http.request(url,'/api/v1/analysis/run',query,'cold_full_HTTP');check('POST_full',code==200 and full['status']=='PARTIAL');save('cold_full_response.json',full)
        check('cold_54_models_loaded',full['api_timing']['new_model_objects_loaded']==54)
        code,warm=http.request(url,'/api/v1/analysis/run',query,'warm_full_HTTP');check('warm_full',code==200)
        check('warm_no_reload',warm['api_timing']['new_model_objects_loaded']==0)
        check('warm_identical_tables',all(http.same_values(full['data'][k],warm['data'][k]) for k in ['forecast','inventory','risk','purchase']))
        for label,r in [('cold',full),('warm',warm)]:
            check(label+'_elapsed_positive',r['elapsed_seconds']>0)
            pipeline=r['api_timing']['analysis_and_input_seconds']
            check(label+'_elapsed_within_pipeline',r['elapsed_seconds']<=pipeline)
            duration=next(x['seconds'] for x in TIMES if x['operation']==label+'_full_HTTP')
            check(label+'_pipeline_within_HTTP',pipeline<=duration)
            for key,v,scope in [('service',r['elapsed_seconds'],'service_input_and_computation'),('pipeline',pipeline,'input_service_and_render'),('json',r['json_conversion_seconds'],'render_to_dict')]:
                TIMES.append(dict(operation=label+'_'+key,seconds=v,scope=scope))
        for path in ['/api/v1/status','/api/v1/data/status','/api/v1/models/current','/openapi.json']:
            code,r=http.request(url,path,label=path);check('GET_'+path,code==200)
            if path=='/openapi.json':
                old=json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
                check('OpenAPI_contract_unchanged',old==r)
            else:save(path.rsplit('/',1)[1]+'_response.json',r)
        code,f=http.request(url,'/api/v1/forecast/demand',query,'demand_HTTP');check('POST_forecast',code==200);save('forecast_response.json',f)
        for endpoint in ['inventory/projection','inventory/risk','purchase/recommendation']:
            code,r=http.request(url,'/api/v1/'+endpoint,dict(query,reuse_saved_forecast=True),endpoint+'_reuse_HTTP')
            check('POST_'+endpoint,code==200);check(endpoint+'_saved',r['api_timing']['prediction_source']=='verified_saved_39_1');check(endpoint+'_elapsed_positive',r['elapsed_seconds']>0)
            save(endpoint.replace('/','_')+'_response.json',r)
        from test_api import evaluation_body
        code,r=http.request(url,'/api/v1/evaluation/forecast',evaluation_body(),'evaluation_HTTP');check('POST_evaluation',code==200 and r['data']['overall'][0]['MAE']==1.)
        save('evaluation_response.json',r)
        for body,expected in [({'horizon_days':8},422),({'business_id':999999},404),({'business_id':2,'product_id':1},400),({'forecast_base_date':'2026-11-20'},409),({'tables':{}},422)]:
            code,r=http.request(url,'/api/v1/forecast/demand',body);check('error_'+str(body),code==expected)
    finally:
        (control/'stop.signal').write_text('normal shutdown')
        try:proc.wait(timeout=25)
        except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
        log.close()
    check('server_normal_shutdown',proc.returncode==0)
    access=json.loads((control/'file_access.json').read_text(encoding='utf-8'));save('isolated_access_audit.json',access)
    check('no_original_access',not access['original_access_denied']);check('no_runtime_write',not access['runtime_write_attempts']);check('training_guards_active',access['training_guard_count']==3)
    # regression은 기존 함수 본문만 추출해 공유 비교기와 호출한다.
    import ast,types
    tree=ast.parse((ROOT/'tests/stage43/validate_standalone.py').read_text(encoding='utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='regression')
    ns=dict(ROOT=ROOT,Path=Path,json=json,http=http);exec(compile(ast.Module(body=[fn],type_ignores=[]),'stage43_regression_reuse','exec'),ns);ns['regression'](f,full)
    check('15_regression_tables',len(REG)==15)
    for row in manifest:check('runtime_unchanged_'+row['relative_path'],sha(Path(row['copy_absolute']))==row['source_sha256'])
    result=run(['-I',str(control/'portable_probe.py'),str(project),str(ROOT)],cwd=cwd)
    save('portable_probe.log',result.stdout+result.stderr);check('portable_probe_exit',result.returncode==0)
    probe=json.loads(result.stdout.strip().splitlines()[-1]);save('portable_probe_results.json',probe)
    for row in probe['checks']:check('portable_'+row['name'],row['status']=='PASS')
    rows('final_regression_results_46_47.csv',REG);rows('execution_times_46_47.csv',TIMES)
    save('validation_checks.json',dict(checks=CHECKS,passed=sum(x['status']=='PASS' for x in CHECKS),regression_tables=len(REG),actual_HTTP_endpoints=10,model_retraining=False,Oracle_connection=False))
    print('FINAL',len(CHECKS),'checks;',len(REG),'tables PASS',flush=True)
if __name__=='__main__':main()
