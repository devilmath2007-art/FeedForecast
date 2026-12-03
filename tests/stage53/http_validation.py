"""실제 HTTP 실행·저장·기존 API 일치. 학습은 호출하지 않는다."""
import csv,io,json,time,urllib.request,urllib.error
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[2];OUT=R/'data/processed_v4/web_stage_53';checks=[]
def call(path,payload=None,expected=200):
    req=urllib.request.Request('http://127.0.0.1:8000'+path,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    start=time.perf_counter()
    try:
        with urllib.request.urlopen(req,timeout=120) as response:status=response.status;raw=response.read()
    except urllib.error.HTTPError as e:status=e.code;raw=e.read()
    checks.append(dict(path=path,status=status,expected=expected,seconds=time.perf_counter()-start));assert status==expected,(path,status,raw[:300])
    return json.loads(raw)
def wait(id):
    until=time.monotonic()+120
    while time.monotonic()<until:
        r=call('/web-api/execution/runs/'+id)
        if r['state'] not in ['RUNNING','QUEUED']:return r
        time.sleep(.3)
    raise AssertionError('timeout')
def main():
    old=call('/web-api/forecast/view?horizon=7');assert len(old['daily'])==7
    h=call('/web-api/execution/runs')['runs'];full=next(r for r in h if r['state']=='COMPLETED' and r['operations']==['forecast'] and not r['scope']['is_partial'])
    saved=call('/web-api/forecast/view?run_id='+full['run_id'])
    # 원 API의 실제 신규 예측과 웹에 저장된 신규 결과를 같은 모델·입력으로 비교.
    api=call('/api/v1/forecast/demand',{'detail':'farm','forecast_base_date':'2026-11-21'})
    assert abs(float(saved['total_kg'])-api['data']['total_predicted_kg'])<1e-7
    webrows=list(csv.DictReader((R/next(t['path'] for t in full['tables'] if t['id'].endswith('_farm'))).open(encoding='utf-8-sig')))
    lookup={(str(r['farm_id']),str(r['product_id']),r['forecast_date'][:10]):r for r in api['data']['farm']}
    assert len(webrows)==len(lookup)
    assert all(abs(float(r['predicted_kg'])-lookup[(r['farm_id'],r['product_id'],r['forecast_date'][:10])]['predicted_kg'])<1e-10 for r in webrows)
    check=call('/web-api/execution/check');assert check['supported_base_from']=='2026-11-21' and check['supported_base_to']=='2026-11-21'
    call('/web-api/execution/check?forecast_base_date=2026-11-22',expected=409)
    call('/web-api/execution/check?forecast_base_date=2026-11-20',expected=409)
    # 전체 기술통계를 한 번에 실행하여 기존52표와 독립 대조.
    batch=call('/web-api/execution/runs',{'operations':['data_check','daily_statistics','statistics','correlation_moving','farm_summary'],'forecast_base_date':'2026-11-21'},202)
    call('/web-api/execution/runs',{'operations':['statistics']},409)
    result=wait(batch['run_id']);assert result['state']=='COMPLETED',result
    for name in ['daily','monthly','yearly','statistics','moving_average']:
        t=next(t for t in result['tables'] if t['id'].endswith('_'+name));new=list(csv.DictReader((R/t['path']).open(encoding='utf-8-sig')))
        path=R/'data/processed_v4/daily_demand_v4.csv' if name=='daily' else R/f'data/processed_v4/web_stage_52/views/{name}.csv'
        oldrows=list(csv.DictReader(path.open(encoding='utf-8-sig')));keys=['business_id','product_id','date'] if name!='statistics' else ['business_id','product_id'];previous={tuple(r[k] for k in keys):r for r in oldrows};assert len(new)==len(previous),(name,len(new),len(previous))
        cols={'statistics':['mean_kg','variance_kg2','std_kg','cv_percent'],'moving_average':['demand_kg','ma7_kg','ma14_kg','ma30_kg']}.get(name,['demand_kg'])
        for r in new:
            v=previous[tuple(r[k] for k in keys)]
            for c in cols:
                if r[c] or v[c]:assert abs(float(r[c])-float(v[c]))<1e-6,(name,c)
    report={'checks':checks,'new_forecast_id':full['run_id'],'batch_id':result['run_id'],'forecast_elapsed_seconds':full['elapsed_seconds'],'api_timing':api['api_timing'],'api_call_seconds':next(c['seconds'] for c in checks if c['path']=='/api/v1/forecast/demand'),'batch_elapsed_seconds':result['elapsed_seconds'],'rows_compared':len(webrows),'api_web_equal':True,'descriptive_vs_stage52_equal':True,'restart_saved_query':True}
    (OUT/'http_validation_53.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
