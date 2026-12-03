"""실제 HTTP로 연구/이력/그림 연결만 확인한다. 연구·학습·예측 반복 없음."""
import csv,hashlib,json,urllib.request,urllib.error,urllib.parse,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_55';checks=[]
def call(path,payload=None,expected=200,raw=False,headers=None):
    start=time.perf_counter();request=urllib.request.Request('http://127.0.0.1:8000'+path,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json',**(headers or {})})
    try:
        with urllib.request.urlopen(request,timeout=60) as response:status=response.status;data=response.read();response_headers={k.lower():v for k,v in response.headers.items()}
    except urllib.error.HTTPError as e:status=e.code;data=e.read();response_headers={k.lower():v for k,v in e.headers.items()}
    checks.append(dict(path=path,status=status,expected=expected,seconds=time.perf_counter()-start));assert status==expected,(path,status,data[:300])
    return (data,response_headers) if raw else json.loads(data)
def main():
    registry=json.loads((R/'web/catalog/datasets.json').read_text(encoding='utf-8'));gallery=json.loads((R/'web/catalog/graph_gallery.json').read_text(encoding='utf-8'))
    for m in ['M07','M08','M09','M10','M11','M12','M13','M14','M19','M21']:call('/web-api/research/page/'+m)
    summary=next(d for d in registry if d['path']=='data/processed_v4/model_comparison_summary_v4.csv')
    values=call('/web-api/table/'+summary['id']+'?scope=product_macro_mean&page_size=100');assert values['total']==16 and {'MAE','RMSE','MAE_7days','Bias','WAPE'}.issubset(values['columns'])
    for d in registry:
        if not d.get('research55'):continue
        if d['kind']=='csv' and not d['streaming']:call('/web-api/table/'+d['id']+'?page_size=1')
        elif d['kind']=='text':call('/web-api/document/'+d['id'])
    for g in gallery:
        data,headers=call('/web-api/graph/'+g['id']+'?download=true',expected=206,raw=True,headers={'Range':'bytes=0-7'});assert data==b'\x89PNG\r\n\x1a\n' and 'attachment' in headers['content-disposition']
    first=call('/web-api/gallery');assert first['total']==153 and len(first['rows'])==12
    options=call('/web-api/research/evaluation/options');identifier=options['model_sources']['TWO_STAGE_RF_HARD'];call('/web-api/table/'+identifier,expected=413)
    selected=call('/web-api/table/'+identifier+'?'+urllib.parse.urlencode(dict(model='TWO_STAGE_RF_HARD',origin_date='2025-11-20',page_size=100)));assert selected['total']==189
    call('/web-api/research/plot/'+identifier+'?'+urllib.parse.urlencode(dict(model='TWO_STAGE_RF_HARD',origin_date='2025-11-20',product_id='1')))
    history=call('/web-api/history')['runs'];evaluation=next(r for r in history if r.get('operations')==['research_evaluation'] and r['state']=='COMPLETED')
    detail=call('/web-api/history/detail/'+evaluation['id']);assert evaluation['result_kind']=='RESEARCH_EVALUATION' and evaluation['model_version'] is None
    full='737573912aff4d9ab804d31b959db9cd';d=call('/web-api/history/detail/'+full);table=next(t['id'] for t in d['tables'] if t['id'].endswith('_inventory_daily'))
    call('/web-api/history/plot/'+full+'?'+urllib.parse.urlencode({'table_id':table}))
    compared=call('/web-api/history/compare?'+urllib.parse.urlencode(dict(left=full,right=full,left_table=table,right_table=table)));assert compared['same_conditions'] and compared['total']==1323
    different=call('/web-api/history/compare?left=archive_1&right=archive_2');assert not different['same_conditions']
    previous=R/'data/processed_v4/web_runs_stage_53'/evaluation['id']/'job.json';before=hashlib.sha256(previous.read_bytes()).hexdigest()
    bad=call('/web-api/execution/runs',dict(operations=['research_evaluation'],research_dataset_id=identifier,research_model='WRONG_MODEL',research_origin_date='2025-11-20'),expected=202)
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        bad=call('/web-api/execution/runs/'+bad['run_id'])
        if bad['state'] not in ['QUEUED','RUNNING']:break
        time.sleep(.2)
    assert bad['state']=='FAILED' and bad['tables']==[];assert hashlib.sha256(previous.read_bytes()).hexdigest()==before
    for path in ['/health','/docs','/redoc','/openapi.json','/web-api/dashboard','/web-api/inventory/view']:
        call(path,raw=path in ['/docs','/redoc'])
    report=dict(checks=checks,all_expected_statuses_passed=True,model_count=16,all_png_headers=153,gallery_page_size=12,large_selected_rows=selected['total'],research_evaluation_run_id=evaluation['id'],research_evaluation_seconds=evaluation['elapsed_seconds'],failure_run_id=bad['run_id'],previous_result_preserved=True,research_or_training_repeated=False)
    (O/'http_validation_55.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('HTTP 통과:',len(checks),'/ 연구 평가',evaluation['elapsed_seconds'],'초 / PNG153')
if __name__=='__main__':main()
