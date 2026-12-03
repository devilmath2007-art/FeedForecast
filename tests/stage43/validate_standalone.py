"""43단계 독립 복사/실제 HTTP/접근 감사/행별 회귀 검증. 설치·학습·DB 작업 없음."""
import ast,csv,difflib,hashlib,importlib.metadata as metadata,json,os,shutil,socket,subprocess,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/standalone_stage_43'
sys.path.insert(0,str(ROOT/'tests/stage42'))
import validate_http as http
http.TIMES.clear();http.CHECKS.clear();http.REG.clear()
CHECKS=http.CHECKS;TIMES=http.TIMES;REG=http.REG

def save(name,value):
    (OUT/name).write_text(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def rows(name,values):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]) if values else ['status']);w.writeheader();w.writerows(values)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check(name,value):http.check(name,value)
def run(args,*,cwd=None):
    return subprocess.run([sys.executable,'-I','-B','-X','utf8',*args],cwd=cwd or ROOT,capture_output=True,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def dependencies(model,project):
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    direct=['fastapi','uvicorn','pydantic','numpy','pandas','scikit-learn','joblib'];todo=list(direct);seen={};edges=[]
    while todo:
        name=canonicalize_name(todo.pop())
        if name in seen:continue
        seen[name]=metadata.version(name)
        for text in metadata.requires(name) or []:
            r=Requirement(text)
            if r.marker and not r.marker.evaluate({'extra':''}):continue
            target=canonicalize_name(r.name);edges.append(dict(parent=name,dependency=target,constraint=str(r.specifier),installed=metadata.version(target)))
            if target not in seen:todo.append(target)
    probe="import sys,json,importlib.metadata as m;sys.path.insert(0,sys.argv[1]);import uvicorn;c=uvicorn.Config('api.main:app');c.load();names=['httptools','websockets','wsproto'];print(json.dumps(dict(http_protocol=c.http_protocol_class.__module__,websocket_protocol=c.ws_protocol_class.__module__ if c.ws_protocol_class else None,loaded_optional_versions={n:m.version(n) for n in names if n in sys.modules})))"
    result=run(['-c',probe,str(project)]);check('protocol_dependency_probe',result.returncode==0);protocol=json.loads(result.stdout);save('optional_protocol_probe_43.json',protocol)
    save('dependency_evidence_43.json',dict(python=sys.version,executable=sys.executable,direct=direct,runtime_versions=seen,optional_auto_protocol_versions=protocol['loaded_optional_versions'],edges=edges,model_versions=model.get('versions'),model_python=model.get('python'),test_only={n:metadata.version(n) for n in ['httpx','packaging']},graph_report_only={n:metadata.version(n) for n in ['matplotlib']},new_environment_verified=False))
    save('standalone_requirements_43.txt','# 현재 Windows/Python3.12 검증 환경 기반 후보. 신규 환경 설치 미검증.\n# 직접 import + 기본 extra 없는 간접 의존성. 전체 pip freeze 아님.\n'+'\n'.join(f'{n}=={v}' for n,v in sorted(seen.items()))+'\n# 현재 Uvicorn auto 선택 프로토콜 재현용(기본 h11 대체 가능, WebSocket API 없음)\n'+'\n'.join(f'{n}=={v}' for n,v in sorted(protocol['loaded_optional_versions'].items()))+'\n')
    return seen

def copy_project():
    base=Path('C:/FeedForecast_Standalone_Test_43')
    if base.exists():base=base.with_name(base.name+'_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
    base.mkdir();project=base/'FeedForecast Portable Copy';project.mkdir();cwd=base/'External Working Directory';cwd.mkdir()
    pointer=json.loads((ROOT/'data/operational_models_v4_39_1/latest.json').read_text(encoding='utf-8'));version=pointer['version'];modelroot=Path('data/operational_models_v4_39_1');model=json.loads((ROOT/modelroot/version/'metadata.json').read_text(encoding='utf-8'))
    files={}
    def add(p,reason,required=True):files[Path(p)]=(reason,required)
    for folder in ['api','feedforecast']:
        for p in (ROOT/folder).glob('*.py'):
            optional_cli=folder=='feedforecast' and p.name in ['__main__.py','outputs.py']
            add(p.relative_to(ROOT),'선택: CLI/명시적 파일 출력' if optional_cli else '현재 서비스/HTTP 패키지',not optional_cli)
    add('run_api.py','기본 직접 실행 진입점')
    for n in ['operational_forecast_v4.py','16_additional_common.py','inventory_analysis_v4.py','model_stability_stats_40_4.py']:add(Path('analysis_v4')/n,'실제 호출/AST 순수 함수 정의')
    add('etl/oracle_v3_schema.json','22표 자료형/FK 검증')
    for p in (ROOT/'data/oracle_v4').glob('*.csv'):add(p.relative_to(ROOT),'현재 Oracle V4 입력')
    for p in ['data/oracle_v4/reports/reproducibility.json','data/oracle_v3/reports/date_checks.csv','data/oracle_v4/reports/reference/v2_inventory_policy.csv','data/oracle_v4/reports/reference/v3_supplier_product_policy.csv']:add(p,'자료 마감/해시/참고 정책 증빙')
    add(modelroot/'latest.json','활성 버전 포인터');add(modelroot/version/'metadata.json','현재 운영 모델 메타데이터')
    for entry in model['model_mapping']:
        for role in ['classifier','regressor']:add(modelroot/version/entry[role]['file'],'현재 운영 가중치')
    # 기본 10개 API에는 불필요하지만 기존 reuse_saved_forecast 옵션까지 보존하는 확장이다.
    p=Path('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json');saved=json.loads((ROOT/p).read_text(encoding='utf-8'));add(p,'선택: 저장39-1 예측 재사용',False)
    savedfolder=Path(saved['archive_directory']).relative_to(ROOT)
    for n in ['execution_39_1.json','future_farm_demand_forecast_39_1.csv','future_product_demand_forecast_39_1.csv','future_weekly_demand_forecast_39_1.csv']:add(savedfolder/n,'선택: 저장39-1 예측 재사용',False)
    manifest=[]
    for p,(reason,required) in sorted(files.items()):
        source=ROOT/p;target=project/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
        expected=digest(source);check('copy_'+str(p),digest(target)==expected)
        manifest.append(dict(relative_path=str(p),source_absolute=str(source),trial_absolute=str(target),bytes=source.stat().st_size,sha256=expected,required_default_API=required,reason=reason))
    rows('standalone_required_files_43.csv',[r for r in manifest if r['required_default_API']]);rows('copy_manifest_43.csv',manifest)
    baseline=json.loads((OUT/'preservation_before_43.json').read_text(encoding='utf-8'))
    optional=[]
    for p,h in baseline['sha256'].items():
        if Path(p) not in files:
            why='과거 연구/그래프/검증/이전 데이터·모델/IDE/문서: 현재10개 API 실행에서 미참조'
            optional.append(dict(relative_path=p,bytes=(ROOT/p).stat().st_size,sha256=h,reason=why))
    optional += [dict(relative_path=r['relative_path'],bytes=r['bytes'],sha256=r['sha256'],reason=r['reason']) for r in manifest if not r['required_default_API']]
    rows('standalone_optional_files_43.csv',optional)
    control=project/'.verification';control.mkdir();shutil.copy2(Path(__file__).with_name('serve_isolated.py'),control/'serve_isolated.py')
    deps=dependencies(model,project)
    return base,project,cwd,manifest,model,deps

def errors(project,cwd,model):
    # 시험 파일은 검사 전용 디렉터리에만 쓰며 복사한 가중치도 삭제/수정하지 않는다.
    script=r'''
import sys,json,tempfile,shutil,importlib.abc
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import Settings
root=Path(sys.argv[1]);cases=[]
def probe(name,settings,url='/api/v1/status',body=None,expected=503):
 with TestClient(create_app(settings),raise_server_exceptions=False) as c:
  alive=c.get('/health').status_code==200
  response=c.post(url,json=body) if body is not None else c.get(url)
  cases.append(dict(name=name,health_200=alive,http=response.status_code,expected=expected,passed=alive and response.status_code==expected and 'Traceback' not in response.text and str(root) not in response.text))
with tempfile.TemporaryDirectory(prefix='faults_',dir=root/'.verification') as d:
 d=Path(d);missing=d/'no_files'
 probe('data_missing',Settings(project_root=root,data_dir=missing))
 probe('wrong_project_root',Settings(project_root=missing))
 mr=d/'models';mr.mkdir();version=json.loads((root/'data/operational_models_v4_39_1/latest.json').read_text())['version'];folder=mr/version;folder.mkdir();(mr/'latest.json').write_text(json.dumps({'version':version}))
 probe('metadata_missing',Settings(project_root=root,model_dir=mr),'/api/v1/models/current')
 shutil.copy2(root/'data/operational_models_v4_39_1'/version/'metadata.json',folder/'metadata.json')
 probe('model_file_missing',Settings(project_root=root,model_dir=mr),'/api/v1/models/current')
 probe('wrong_model_version',Settings(project_root=root,model_version='NONEXISTENT'),'/api/v1/models/current')
 probe('wrong_request_date',Settings(project_root=root),'/api/v1/forecast/demand',{'forecast_base_date':'2026-11-20'},409)
 probe('unsupported_product',Settings(project_root=root),'/api/v1/forecast/demand',{'product_id':999999},404)
print(json.dumps(cases))
'''
    result=run(['-c',script,str(project)],cwd=cwd);save('fault_injection_process_43.log',result.stdout+result.stderr);check('fault_process_exit',result.returncode==0)
    outcomes=json.loads(result.stdout.strip().splitlines()[-1])
    for x in outcomes:check('fault_'+x['name'],x['passed'])
    hold=socket.socket();hold.bind(('127.0.0.1',0));hold.listen();port=hold.getsockname()[1]
    try:r=run(['-m','uvicorn','api.main:app','--app-dir',str(project),'--host','127.0.0.1','--port',str(port)],cwd=cwd)
    finally:hold.close()
    save('port_collision_43.log',r.stdout+r.stderr);check('occupied_port_rejected',r.returncode!=0 and ('10048' in r.stderr or 'address already in use' in r.stderr.lower() or 'bind on address' in r.stderr.lower()))
    blocked=r'''import sys,importlib.abc
sys.path.insert(0,sys.argv[1])
class Block(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname=='fastapi':raise ModuleNotFoundError('stage43 injected missing fastapi')
sys.meta_path.insert(0,Block())
import api.main
'''
    r=run(['-c',blocked,str(project)],cwd=cwd);save('missing_library_injection_43.log',r.stdout+r.stderr);check('missing_library_clear_failure',r.returncode!=0 and 'ModuleNotFoundError' in r.stderr)
    entry="import sys,runpy;from unittest.mock import patch;sys.path.insert(0,sys.argv[1]);\nwith patch('uvicorn.run') as f:runpy.run_path(sys.argv[1]+'/run_api.py',run_name='__main__');assert f.call_args.args==('api.main:app',);assert f.call_args.kwargs['host']=='127.0.0.1'"
    r=run(['-c',entry,str(project)],cwd=cwd);save('direct_entry_contract_43.log',r.stdout+r.stderr);check('run_api_entry_external_cwd',r.returncode==0)
    save('fault_results_43.json',outcomes)

def regression(f,full):
    oldf=Path(json.loads((ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))['archive_directory']);oldi=Path(json.loads((ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'))['folder'])
    for key,name,keys in [('farm','future_farm_demand_forecast_39_1.csv',['farm_id','product_id','forecast_date']),('product','future_product_demand_forecast_39_1.csv',['product_id','forecast_date']),('weekly','future_weekly_demand_forecast_39_1.csv',['product_id'])]:http.compare('forecast_'+key,f['data'][key],oldf/name,keys)
    inv=full['data']['inventory'];risk=full['data']['risk'];pur=full['data']['purchase']
    for label,records,name,keys in [('lot',inv['lot_balance'],'inventory_lot_balance_v4.csv',['lot_id']),('available',inv['available'],'inventory_available_stock_v4.csv',['product_id']),('pending_receipts',inv['expected_receipts'],'inventory_expected_receipts_v4.csv',['purchase_order_item_id']),('pending_orders',inv['pending_shipments'],'inventory_pending_shipments_v4.csv',['order_item_id']),('projection',inv['daily'],'inventory_all_scenario_projection_v4.csv',['scenario','product_id','analysis_date']),('risk_product',risk['product'],'inventory_risk_by_product_v4.csv',['scenario','product_id']),('risk_business',risk['business'],'inventory_risk_by_business_v4.csv',['scenario','business_id']),('risk_scenario',risk['scenarios'],'inventory_scenario_comparison_v4.csv',['scenario']),('recommendation',pur['recommendations'],'purchase_recommendation_v4.csv',['scenario','product_id']),('suppliers',pur['candidates'],'purchase_supplier_candidates_v4.csv',['supplier_product_id']),('purchase_projection',pur['projection_with_recommendation'],'purchase_recommendation_projection_v4.csv',['scenario','product_id','analysis_date']),('purchase_before_after',pur['comparison'],'purchase_recommendation_effect_v4.csv',['scenario','product_id'])]:http.compare(label,records,oldi/name,keys)

def main():
    base,project,cwd,manifest,model,deps=copy_project();save('trial_location_43.json',dict(base=str(base),project=str(project),cwd=str(cwd)))
    # 경로 수정 후 기존109개 테스트를 원본에서 재실행하되 보고서는43단계에만 쓴다.
    for stage,count in [('stage41',74),('stage42',35)]:
        result=subprocess.run([sys.executable,'-B','-X','utf8','-m','unittest','discover','-s','tests/'+stage,'-v'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8');save(stage+'_regression_43.log',result.stdout+result.stderr);check(stage+'_unchanged_tests',result.returncode==0 and f'Ran {count} tests' in result.stderr)
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();url=f'http://127.0.0.1:{port}';control=project/'.verification'
    log=(OUT/'standalone_uvicorn_43.log').open('w',encoding='utf-8');start=time.perf_counter();proc=subprocess.Popen([sys.executable,'-I','-B','-X','utf8',str(control/'serve_isolated.py'),str(project),str(ROOT),str(port)],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(400):
            if proc.poll() is not None:raise RuntimeError('독립 서버 시작 실패')
            if (control/'ready.json').exists():break
            time.sleep(.1)
        else:raise RuntimeError('독립 서버 준비 초과')
        TIMES.append(dict(operation='server_start',seconds=time.perf_counter()-start,scope='fresh_process_import_framework_lifespan_no_model_backend_preload'))
        ready=json.loads((control/'ready.json').read_text(encoding='utf-8'));save('server_ready_43.json',ready);check('cold_model_cache_zero',ready['cached_models_before_first_analysis']==0);check('cold_no_data_loaded',not ready['data_loaded_before_first_analysis']);check('cold_no_operational_backend_loaded',not ready['operational_loaded_before_first_analysis']);check('own_project_root',Path(ready['project_root'])==project);check('external_cwd',Path(ready['cwd'])==cwd)
        code,_=http.request(url,'/health',label='health_before_first_analysis');check('health',code==200)
        scenarios=['BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY'];query={'detail':'farm','scenarios':scenarios}
        # 어떤 데이터/모델 상태 조회보다 먼저 통합 분석을 실행한다.
        code,full=http.request(url,'/api/v1/analysis/run',query,'cold_first_full_HTTP');check('first_full',code==200 and full['status']=='PARTIAL');check('first_full_loaded_54',full['api_timing']['new_model_objects_loaded']==model['model_count']);save('cold_full_response_43.json',full)
        code,warm=http.request(url,'/api/v1/analysis/run',query,'second_full_HTTP');check('second_full',code==200);check('warm_model_reuse',warm['api_timing']['new_model_objects_loaded']==0);check('repeat_tables',all(http.same_values(full['data'][k],warm['data'][k]) for k in ['forecast','inventory','risk','purchase']))
        for path in ['/api/v1/status','/api/v1/data/status','/api/v1/models/current','/docs','/redoc','/openapi.json']:
            code,response=http.request(url,path,label=path);check(path,code==200)
            if path=='/openapi.json':check('10_existing_API_paths',len(response['paths'])==10)
        code,f=http.request(url,'/api/v1/forecast/demand',query,'warm_demand_HTTP');check('forecast',code==200);save('forecast_response_43.json',f)
        for endpoint in ['inventory/projection','inventory/risk','purchase/recommendation']:
            code,result=http.request(url,'/api/v1/'+endpoint,dict(query,reuse_saved_forecast=True),endpoint+'_copied_saved_reuse');check(endpoint,code==200);check(endpoint+'_own_saved_reuse',result['api_timing']['prediction_source']=='verified_saved_39_1')
        from test_api import evaluation_body
        code,e=http.request(url,'/api/v1/evaluation/forecast',evaluation_body(),'evaluation_HTTP');check('evaluation',code==200 and e['data']['overall'][0]['MAE']==1.)
        for label,response in [('cold',full),('warm',warm)]:
            TIMES.extend([dict(operation=label+'_model_resource_time',seconds=response['api_timing']['model_resource_seconds'],scope='hash_checks_and_model_load_pair_not_backend_import'),dict(operation=label+'_json_conversion',seconds=response['json_conversion_seconds'],scope='filter_and_AnalysisResult_to_dict_not_full_HTTP_encoding'),dict(operation=label+'_request_pipeline',seconds=response['api_timing']['analysis_and_input_seconds'],scope='Resources_execute_input_service_and_render_not_final_encoding')])
        TIMES.append(dict(operation='first_data_preparation',seconds=full['api_timing']['last_data_preparation_seconds'],scope='CSV_parse_types_fingerprint_during_first_full'))
        regression(f,full);check('final_qty_null',all(x['final_recommended_qty_kg'] is None for x in full['data']['purchase']['recommendations']))
    finally:
        (control/'stop.signal').write_text('normal shutdown',encoding='utf-8')
        try:proc.wait(timeout=25)
        except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
        log.close()
    check('graceful_shutdown',proc.returncode==0)
    access=json.loads((control/'file_access.json').read_text(encoding='utf-8'));save('file_access_evidence_43.json',access);check('no_original_access',not access['original_access_denied']);check('no_runtime_writes',not access['runtime_write_attempts']);check('training_guard_active',access['training_guard_count']==3)
    accessed={Path(p) for p in access['trial_file_access']};expectedmodels=[Path(r['trial_absolute']) for r in manifest if r['reason']=='현재 운영 가중치'];check('all_54_own_model_files_opened',all(p in accessed for p in expectedmodels));check('own_csv_22_opened',all(Path(r['trial_absolute']) in accessed for r in manifest if r['reason']=='현재 Oracle V4 입력'))
    for r in manifest:check('after_copy_unchanged_'+r['relative_path'],digest(Path(r['trial_absolute']))==r['sha256'])
    errors(project,cwd,model)
    baseline=json.loads((OUT/'preservation_before_43.json').read_text(encoding='utf-8'));changes=[];missing=[]
    for name,h in baseline['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif digest(p)!=h:changes.append(name)
    check('only_permitted_path_fix',changes==['feedforecast\\data_loader.py'] and not missing)
    before=(OUT/'source_before/data_loader.py').read_text(encoding='utf-8');after=(ROOT/'feedforecast/data_loader.py').read_text(encoding='utf-8');save('path_fix_43.diff',''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='before/feedforecast/data_loader.py',tofile='after/feedforecast/data_loader.py')))
    save('source_change_hashes_43.json',{'file':str(ROOT/'feedforecast/data_loader.py'),'before':baseline['sha256']['feedforecast\\data_loader.py'],'after':digest(ROOT/'feedforecast/data_loader.py'),'scope':'저장예측 pointer의 프로젝트 상대 실행 경로 결정만 수정'})
    preservation=dict(baseline_files=baseline['files'],unchanged=baseline['files']-len(changes),approved_path_only_changes=changes,unexpected_changes=[],missing=missing,status='PASS');save('preservation_after_43.json',preservation)
    summary=dict(project=str(project),external_cwd=str(cwd),port=port,required_files=sum(r['required_default_API'] for r in manifest),required_bytes=sum(r['bytes'] for r in manifest if r['required_default_API']),optional_support_files=sum(not r['required_default_API'] for r in manifest),copied_runtime_files=len(manifest),copied_runtime_bytes=sum(r['bytes'] for r in manifest),trial_all_files=sum(p.is_file() for p in base.rglob('*')),trial_all_bytes=sum(p.stat().st_size for p in base.rglob('*') if p.is_file()),checks=CHECKS,passed=len(CHECKS),regression_tables=len(REG),preservation=preservation,server_stopped=True,new_environment=False,other_computer=False,other_OS=False)
    save('standalone_http_results_43.json',summary);rows('standalone_regression_comparison_43.csv',REG);rows('standalone_execution_times_43.csv',TIMES)
    sys.path.insert(0,str(Path(__file__).parent));from write_reports import reports
    reports(summary,model,deps,manifest,TIMES)
    print(json.dumps({k:v for k,v in summary.items() if k!='checks'},ensure_ascii=False),flush=True)
    outputs=list(OUT.rglob('*'))+list(Path(__file__).parent.glob('*.py'));paths=sorted(p for p in outputs if p.is_file() and p.name!='standalone_output_manifest_43.csv');rows('standalone_output_manifest_43.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=digest(p)) for p in paths])

if __name__=='__main__':main()
