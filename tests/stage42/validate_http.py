"""실제 로컬 소켓 HTTP 검증/회귀/시간/기존 74개 테스트 및 보존 증빙 생성."""
import csv,json,sys,time,hashlib,socket,subprocess,urllib.request,urllib.error,uuid
import math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
OUT=ROOT/'data/processed_v4/fastapi_stage_42'
CHECKS=[];TIMES=[];REG=[]

def save(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2) if not isinstance(data,str) else data,encoding='utf-8')
def table(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['status']);w.writeheader();w.writerows(rows)
def check(name,condition):
    CHECKS.append(dict(name=name,status='PASS' if condition else 'FAIL'))
    if not condition:raise AssertionError(name)
def same_values(a,b):
    """원본 CSV 회귀와 같은 절대오차를 적용하고 날짜/상태/키는 정확히 비교한다."""
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same_values(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same_values(x,y) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool) and not isinstance(b,bool):return math.isclose(a,b,rel_tol=0,abs_tol=1e-7)
    return a==b
def request(base,path,body=None,label=None):
    start=time.perf_counter();r=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'},method='POST' if body is not None else 'GET')
    try:
        with urllib.request.urlopen(r,timeout=180) as response:code=response.status;raw=response.read()
    except urllib.error.HTTPError as e:code=e.code;raw=e.read()
    elapsed=time.perf_counter()-start
    if label:TIMES.append(dict(operation=label,seconds=elapsed,scope='actual_local_HTTP_including_body_read'));print(label,code,round(elapsed,3),flush=True)
    if path in ['/docs','/redoc']:return code,raw.decode()
    return code,json.loads(raw)
def compare(label,records,path,keys):
    import pandas as pd,numpy as np
    a=pd.DataFrame(records);b=pd.read_csv(path);a=a.sort_values(keys).reset_index(drop=True);b=b.sort_values(keys).reset_index(drop=True)
    check(label+'_rows',len(a)==len(b));cols=[col for col in a if col in b];maximum=0.
    for c in cols:
        x=a[c];y=b[c]
        if any(word in c for word in ['_date','_at','expires_on','manufactured_on','first_safety_breach']) or c.endswith(('_from','_to')):
            x=pd.to_datetime(x);y=pd.to_datetime(y);ok=((x==y)|(x.isna()&y.isna())).all()
        elif pd.api.types.is_numeric_dtype(y) and not pd.api.types.is_bool_dtype(y):
            x=pd.to_numeric(x).to_numpy(float);y=y.to_numpy(float);ok=np.allclose(x,y,rtol=0,atol=1e-7,equal_nan=True);diff=np.abs(x-y);maximum=max(maximum,float(np.nanmax(diff)) if np.isfinite(diff).any() else 0.)
        else:ok=((x==y)|(x.isna()&y.isna())).all()
        check(label+'_'+c,bool(ok))
    REG.append(dict(dataset=label,rows=len(a),columns=len(cols),maximum_absolute_difference=maximum,tolerance=1e-7,status='PASS'))

def unit_tests():
    counts={}
    for stage,expected in [('stage41',74),('stage42',35)]:
        if '--reuse-unit-evidence' in sys.argv:
            path=OUT/('stage42_tests_final_42.txt' if stage=='stage42' else 'stage41_tests_42.txt')
            evidence=path.read_text(encoding='utf-8');check(stage+'_unittest',f'Ran {expected} tests' in evidence and evidence.rstrip().endswith('OK'));counts[stage]=expected;continue
        p=subprocess.run([sys.executable,'-B','-X','utf8','-m','unittest','discover','-s','tests/'+stage,'-v'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
        save(stage+'_tests_42.txt',p.stdout+p.stderr);check(stage+'_unittest',p.returncode==0);counts[stage]=expected
        if stage=='stage42':save('stage42_tests_final_42.txt',p.stdout+p.stderr)
    return counts

def main():
    OUT.mkdir(exist_ok=True);counts=unit_tests()
    sock=socket.socket();occupied=False
    try:sock.bind(('127.0.0.1',8000));port=8000
    except OSError:
        occupied=True;sock.close();sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    finally:sock.close()
    stop=OUT/('stop_'+uuid.uuid4().hex+'.signal');base=f'http://127.0.0.1:{port}'
    log=(OUT/'uvicorn_validation_42.log').open('w',encoding='utf-8');started=time.perf_counter()
    proc=subprocess.Popen([sys.executable,'-B','-X','utf8',str(ROOT/'tests/stage42/serve_for_validation.py'),str(port),str(stop)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    stopped=False
    try:
        for _ in range(200):
            if proc.poll() is not None:raise RuntimeError('검증 서버 시작 실패: uvicorn 로그 확인')
            try:
                if request(base,'/health')[0]==200:break
            except OSError:pass
            time.sleep(.1)
        else:raise RuntimeError('서버 준비 시간 초과')
        TIMES.append(dict(operation='server_start_until_health',seconds=time.perf_counter()-started,scope='subprocess_start_includes_validation_training_guards_import'))
        for path in ['/health','/openapi.json','/docs','/redoc','/api/v1/models/current','/api/v1/data/status','/api/v1/status']:
            code,d=request(base,path,label=path);check(path,code==200)
            if path.startswith('/api/'):save(path.rsplit('/',1)[1]+'_response_42.json',d)
        all_scenarios=['BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']
        query={'detail':'farm','scenarios':all_scenarios}
        code,f=request(base,'/api/v1/forecast/demand',query,'first_demand');check('first_demand_success',code==200);save('forecast_response_42.json',f)
        TIMES.extend([dict(operation='initial_data_preparation',seconds=f['api_timing']['last_data_preparation_seconds'],scope='load_csv_parse_convert_fingerprint_no_network'),dict(operation='initial_model_resources',seconds=f['api_timing']['model_resource_seconds'],scope='54_model_objects_hash_check_and_load_pair_total')])
        code,f2=request(base,'/api/v1/forecast/demand',query,'warm_demand');check('warm_demand_success',code==200);check('warm_no_model_reload',f2['api_timing']['new_model_objects_loaded']==0);check('demand_repeat_within_precision',same_values(f['data'],f2['data']))
        code,full=request(base,'/api/v1/analysis/run',query,'first_full');check('first_full_partial',code==200 and full['status']=='PARTIAL');save('full_response_42.json',full)
        code,full2=request(base,'/api/v1/analysis/run',query,'subsequent_full');check('subsequent_full_partial',code==200 and full2['status']=='PARTIAL');check('full_repeat_tables_within_precision',all(same_values(full['data'][k],full2['data'][k]) for k in ['forecast','inventory','risk','purchase']))
        for label,obj in [('first_demand',f),('warm_demand',f2),('first_full',full),('subsequent_full',full2)]:
            TIMES.append(dict(operation=label+'_JSON_conversion',seconds=obj['json_conversion_seconds'],scope='response_selection_and_AnalysisResult_to_dict'))
        for endpoint in ['inventory/projection','inventory/risk','purchase/recommendation']:
            q=dict(query,reuse_saved_forecast=True);code,d=request(base,'/api/v1/'+endpoint,q,endpoint+'_saved_reuse');check(endpoint+'_success',code==200);check(endpoint+'_saved_reuse',d['api_timing']['prediction_source']=='verified_saved_39_1');save(endpoint.replace('/','_')+'_response_42.json',d)
        from test_api import evaluation_body
        code,d=request(base,'/api/v1/evaluation/forecast',evaluation_body(),'evaluation');check('evaluation_MAE',code==200 and d['data']['overall'][0]['MAE']==1.);save('evaluation_response_42.json',d)
        code,d=request(base,'/api/v1/evaluation/forecast',evaluation_body(True),'evaluation_zero_actual');check('WAPE_null',code==200 and d['data']['overall'][0]['WAPE'] is None)
        for body,http in [({'horizon_days':9},422),({'forecast_base_date':'2026-11-20'},409),({'forecast_base_date':'2026-11-22'},409),({'business_id':999999},404),({'model_path':'C:/arbitrary.joblib'},422)]:
            code,d=request(base,'/api/v1/forecast/demand',body);check('http_error_'+str(body),code==http);check('safe_error_'+str(body),'C:\\' not in json.dumps(d) and 'Traceback' not in json.dumps(d));save('error_response_42.json',d)
        # 기본적인 두 요청 격리. 저장 예측 재사용이며 HTTP 부하 시험은 아니다.
        def scoped(b):return request(base,'/api/v1/forecast/demand',{'business_id':b,'reuse_saved_forecast':True,'detail':'farm'})
        with ThreadPoolExecutor(max_workers=2) as pool:scoped_results=list(pool.map(scoped,[1,2]))
        for b,(code,d) in zip([1,2],scoped_results):check('concurrent_scope_'+str(b),code==200 and {r['business_id'] for r in d['data']['product']}=={b} and {r['business_id'] for r in d['data']['farm']}=={b})
        oldf=Path(json.loads((ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))['archive_directory'])
        oldi=Path(json.loads((ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'))['folder'])
        for key,name,keys in [('farm','future_farm_demand_forecast_39_1.csv',['farm_id','product_id','forecast_date']),('product','future_product_demand_forecast_39_1.csv',['product_id','forecast_date']),('weekly','future_weekly_demand_forecast_39_1.csv',['product_id'])]:compare('forecast_'+key,f['data'][key],oldf/name,keys)
        inv=full['data']['inventory'];risk=full['data']['risk'];pur=full['data']['purchase']
        for label,records,name,keys in [
          ('lot',inv['lot_balance'],'inventory_lot_balance_v4.csv',['lot_id']),('available',inv['available'],'inventory_available_stock_v4.csv',['product_id']),('pending_receipts',inv['expected_receipts'],'inventory_expected_receipts_v4.csv',['purchase_order_item_id']),('pending_orders',inv['pending_shipments'],'inventory_pending_shipments_v4.csv',['order_item_id']),('projection',inv['daily'],'inventory_all_scenario_projection_v4.csv',['scenario','product_id','analysis_date']),('risk_product',risk['product'],'inventory_risk_by_product_v4.csv',['scenario','product_id']),('risk_business',risk['business'],'inventory_risk_by_business_v4.csv',['scenario','business_id']),('risk_scenario',risk['scenarios'],'inventory_scenario_comparison_v4.csv',['scenario']),('recommendation',pur['recommendations'],'purchase_recommendation_v4.csv',['scenario','product_id']),('suppliers',pur['candidates'],'purchase_supplier_candidates_v4.csv',['supplier_product_id']),('purchase_projection',pur['projection_with_recommendation'],'purchase_recommendation_projection_v4.csv',['scenario','product_id','analysis_date']),('purchase_before_after',pur['comparison'],'purchase_recommendation_effect_v4.csv',['scenario','product_id'])]:compare(label,records,oldi/name,keys)
        check('partial_final_quantity_null',all(x['final_recommended_qty_kg'] is None for x in pur['recommendations']))
        check('date_rules',f['training_to']<f['forecast_base_date']<f['forecast_start']);check('original_7day_total',abs(f['data']['total_predicted_kg']-sum(x['predicted_kg'] for x in f['data']['product']))<1e-7)
    finally:
        stop.write_text('normal shutdown requested by stage42 validation',encoding='utf-8')
        try:proc.wait(timeout=20);stopped=proc.returncode==0
        except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
        log.close()
    check('owned_server_normal_shutdown',stopped)
    try:request(base,'/health');closed=False
    except OSError:closed=True
    check('owned_server_port_closed',closed)
    baseline=json.loads((OUT/'preservation_before_42.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for name,h in baseline['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif hashlib.sha256(p.read_bytes()).hexdigest()!=h:changed.append(name)
    preservation={'files':baseline['files'],'changed':changed,'missing':missing,'status':'PASS' if not changed and not missing else 'FAIL'};check('preservation',preservation['status']=='PASS');save('preservation_after_42.json',preservation)
    summary=dict(unit_tests=counts,http_checks=len(CHECKS),passed=sum(x['status']=='PASS' for x in CHECKS),checks=CHECKS,port=port,port_8000_occupied=occupied,actual_uvicorn_HTTP=True,server_shutdown=stopped,preservation=preservation)
    save('fastapi_http_test_results_42.json',summary);table('fastapi_regression_comparison_42.csv',REG);table('fastapi_execution_times_42.csv',TIMES)
    from write_reports import reports
    reports(summary,TIMES,REG)
    # 리디렉션 로그도 manifest 대상이므로 마지막 출력부터 flush한 후 해시를 계산한다.
    print(json.dumps({k:v for k,v in summary.items() if k!='checks'},ensure_ascii=False),flush=True)
    paths=list((ROOT/'api').rglob('*.py'))+[ROOT/'run_api.py']+list((ROOT/'tests/stage42').glob('*.py'))+list(OUT.rglob('*'))
    paths=sorted(p for p in paths if p.is_file() and p.name!='fastapi_output_manifest_42.csv')
    table('fastapi_output_manifest_42.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths])

if __name__=='__main__':main()
