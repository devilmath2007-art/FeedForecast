"""56단계 연결·원문 보존·실제 복사본 HTTP 검증. 연구/학습 재실행 없음."""
import json,csv,hashlib,sys,time,io,urllib.request,urllib.error,urllib.parse,re,importlib.metadata as md
from pathlib import Path
from decimal import Decimal
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_56';sys.path.insert(0,str(R))
from feedforecast.web_result_store import WebResultStore
def dump(name,d):(O/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (O/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    if not ok:raise AssertionError(name)
def get(path,expected=200,headers=None):
    start=time.perf_counter();req=urllib.request.Request('http://127.0.0.1:8126'+path,headers=headers or {})
    try:
        with urllib.request.urlopen(req,timeout=35) as f:status=f.status;raw=f.read();hdr=dict(f.headers)
    except urllib.error.HTTPError as e:status=e.code;raw=e.read();hdr=dict(e.headers)
    check('HTTP '+path,status==expected);times.append(dict(path=path,status=status,seconds=time.perf_counter()-start));return raw,hdr
def j(path,expected=200):return json.loads(get(path,expected)[0])
times=[]
def main():
    store=WebResultStore(R);reg=store.registry();by_path={store.resolve(d).relative_to(R).as_posix():d for d in reg}
    catalog=read(R/'data/processed_v4/web_stage_55/web_catalog_status_55.csv');coverage=[];substitutions=[]
    for row in catalog:
        resolved=[]
        for field in ['saved_results','saved_graphs']:
            for name in row[field].split(';'):
                name=name.strip().replace('\\','/')
                if not name:continue
                p=R/name;direct=by_path.get(name);match=direct
                if not match:
                    match=next((d for d in reg if store.resolve(d).name==p.name and sha(store.resolve(d))==sha(p)),None)
                check(row['item_id']+' source '+name,match is not None)
                resolved.append(match['id']);substitutions.append(dict(item_id=row['item_id'],original=name,registered_id=match['id'],connected_path=store.resolve(match).relative_to(R).as_posix(),same_bytes=sha(store.resolve(match))==sha(p),connection='원문 직접 연결' if direct else '내용 동일한 최신 실행 스냅샷(해시 일치)'))
        coverage.append({**row,'stage56_status':'저장 조회 연결 확인','stage56_registered_ids':'; '.join(resolved),'stage56_unconnected_sources':'없음','stage56_limitations':'무승인 재학습/연구 재실험 제외. 운영 정책·실PC/신환경 검증 미완료.'})
    write('web_catalog_status_56.csv',coverage);write('source_mapping_audit_56.csv',substitutions)
    before_jobs=j('/web-api/execution/runs')['runs'];c=j('/web-api/config')
    check('21menus',len(c['menus'])==21 and all(m['ready'] for m in c['menus']));check('34items',len(catalog)==34);check('165terms',len(c['glossary'])==165)
    check('header metadata',c['system_summary']['forecast_base_date']=='2026-11-21')
    termids={t['term_id'] for t in c['glossary']}
    for d in reg:check('terms '+d['id'],set(d.get('term_ids',[])+list(d.get('column_terms',{}).values()))<=termids)
    for m in c['menus']:
        id=m['id']
        if id in ['M02','M03','M04','M05','M06']:j('/web-api/basic/screen/'+id)
        elif id in ['M15','M16','M17','M18']:j('/web-api/inventory/view?menu_id='+id)
        elif id in ['M07','M08','M09','M10','M11','M12','M13','M14','M21']:j('/web-api/research/page/'+id)
        elif id=='M19':j('/web-api/history')
    for d in reg:
        if d['id'].startswith('supplement56_'):
            if d['kind']=='text':j('/web-api/document/'+d['id'])
            else:
                query='?origin_date=2025-11-20' if d['id'].endswith('_cycle') else ''
                data=j('/web-api/table/'+d['id']+query);check('nonempty '+d['id'],data['total']>0)
    herd=j('/web-api/table/supplement56_herd?q=F001&sort=month&direction=desc');check('original F001 preserved',herd['total']==60 and all(x['farm_id']=='F001' for x in herd['rows']))
    raw,_=get('/web-api/download/supplement56_herd?q=F001&sort=month&direction=desc');download=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))));check('CSV matches filter',len(download)==60 and download[0]==herd['rows'][0])
    j('/web-api/table/supplement56_cycle',413)
    graphlist=store.json('web/catalog/graph_gallery.json');check('153graphs',len(graphlist)==153)
    for g in graphlist:
        raw,h=get('/web-api/graph/'+g['id']+'?download=true',206,{'Range':'bytes=0-7'});check('PNG '+g['id'],raw==b'\x89PNG\r\n\x1a\n' and 'attachment' in {k.lower():v for k,v in h.items()}['content-disposition'])
    gallery=j('/web-api/gallery');check('lazy gallery',len(gallery['rows'])==12 and gallery['total']==153)
    dash=j('/web-api/dashboard');forecast=j('/web-api/forecast/view');check('all business scope',dash['query_scope']['business_count']==3 and dash['query_scope']['product_count']==27)
    check('demand total',abs(Decimal(dash['metrics']['predicted_7d_kg'])-Decimal(forecast['total_kg']))<=Decimal('0.0000001'))
    metadata=forecast['metadata']
    for menu in ['M15','M16','M17','M18']:
        v=j('/web-api/inventory/view?menu_id='+menu)
        for key in ['data_version','forecast_base_date','model_version']:check('chain '+menu+key,v['metadata'][key]==metadata[key])
        check('forecast dependency '+menu,v['metadata']['forecast_dependency']['source_run_id']==metadata['run_id'])
    no=j('/web-api/inventory/view?menu_id=M18&scenario=NO_FUTURE_RECEIPTS');check('scenario distinct',no['query_scope']['scenario']=='NO_FUTURE_RECEIPTS')
    part=j('/web-api/forecast/view?run_id=7cb18694d4a04b1d9cbf891acd96cee8');check('partial distinct',part['metadata']['scope']['is_partial'] and not metadata['scope']['is_partial'])
    history=j('/web-api/history')['runs'];run=next(r for r in history if r['id']=='a0c0508b1075416c93b72e4b72db5a0d');check('browser run saved',run['state']=='COMPLETED' and run['elapsed_seconds']>0)
    detail=j('/web-api/history/detail/'+run['id']);check('saved table registered',len(detail['tables'])>0);j('/web-api/table/'+detail['tables'][0]['id'])
    compare=j('/web-api/history/compare?left=archive_1&right=archive_2');check('condition warning',not compare['same_conditions'])
    for path in ['/health','/docs','/redoc','/openapi.json','/static/js/app.js?v=55','/static/js/history.js?v=55','/static/css/app.css']:get(path)
    check('OpenAPI unchanged',j('/openapi.json')==json.loads((R/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8')))
    raw,h=get('/');check('same origin offline CSP',"default-src 'self'" in {k.lower():v for k,v in h.items()}.get('content-security-policy',''))
    for p in (R/'web/static').rglob('*'):
        if p.suffix in ['.js','.css']:check('local assets '+p.name,not re.search(r'(?:src|href)\s*=\s*[\'\"]https?://|(?:from|import)\s*[\'\"]https?://|@import\s+[\'\"]https?://',p.read_text(encoding='utf-8')))
    j('/web-api/table/unregistered',404);j('/web-api/forecast/view?horizon=8',422)
    after=j('/web-api/execution/runs')['runs'];check('GET no submissions',{r['run_id'] for r in before_jobs}=={r['run_id'] for r in after})
    dump('http_integration_56.json',dict(checks=checks,timing=times,browser_run_id=run['id'],browser_run_seconds=run['elapsed_seconds'],prediction_or_training_repeated=False,all_passed=True))
    print(json.dumps(dict(checks=len(checks),http=len(times),all_passed=True)))
if __name__=='__main__':
    try:main()
    except Exception:
        dump('http_integration_56_failed.json',dict(checks=checks,timing=times));raise
