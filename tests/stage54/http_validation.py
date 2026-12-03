"""54단계 실제 HTTP 연결·신규 전체/부분 저장 결과 대조. 학습/그림 생성 없음."""
import csv,hashlib,io,json,math,time,urllib.request,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_54';CHECKS=[]
FULL='737573912aff4d9ab804d31b959db9cd'
PORTABLE='275afd58646a4b4f91f589b496843d37'
def call(path,payload=None,expected=200,raw=False):
    request=urllib.request.Request('http://127.0.0.1:8000'+path,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    started=time.perf_counter()
    try:
        with urllib.request.urlopen(request,timeout=120) as response:status=response.status;data=response.read()
    except urllib.error.HTTPError as e:status=e.code;data=e.read()
    CHECKS.append(dict(path=path,status=status,expected=expected,seconds=time.perf_counter()-started));assert status==expected,(path,status,data[:500])
    return data if raw else json.loads(data)
def wait(id):
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        d=call('/web-api/execution/runs/'+id)
        if d['state'] not in ['QUEUED','RUNNING']:return d
        time.sleep(.7)
    raise AssertionError('analysis timeout')
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
    full=call('/web-api/execution/runs/'+FULL);assert full['state']=='COMPLETED';assert full['forecast_dependency']['prediction_executed'] is False
    expected={'inventory_lot_balance':'inventory_lot_balance_v4.csv','inventory_available':'inventory_available_stock_v4.csv','inventory_expected_receipts':'inventory_expected_receipts_v4.csv','inventory_pending_shipments':'inventory_pending_shipments_v4.csv','inventory_daily':'inventory_all_scenario_projection_v4.csv','inventory_expiry':'inventory_expiry_allocation_v4.csv','inventory_shipping_conversion':'forecast_shipping_date_conversion_v4.csv','risk_product':'inventory_risk_by_product_v4.csv','risk_business':'inventory_risk_by_business_v4.csv','risk_scenarios':'inventory_scenario_comparison_v4.csv','purchase_recommendations':'purchase_recommendation_v4.csv','purchase_candidates':'purchase_supplier_candidates_v4.csv','purchase_projection_with_recommendation':'purchase_recommendation_projection_v4.csv','purchase_comparison':'purchase_recommendation_effect_v4.csv'}
    compared=[]
    for role,name in expected.items():
        entry=next(t for t in full['tables'] if t['id'].endswith('_'+role));current=rows(R/entry['path']);original=rows(R/'data/processed_v4/inventory_stage_40'/name)
        # 신규 리더의 출력 순서는 의미가 없으므로 원문 공통 키로 대조한다.
        assert len(current)==len(original),(role,len(current),len(original))
        if current:
            common=[c for c in current[0] if c in original[0]]
            keys=[c for c in common if c.endswith('_id') or c in ['scenario','business_id_before','analysis_date','forecast_date']]
            assert keys,(role,common)
            def index(values):return {tuple(r[k] for k in keys):r for r in values}
            a=index(current);b=index(original)
            # 반복 상세는 공통 키·컬럼을 정렬하여 비교한다.
            if len(a)!=len(current):
                assert sorted(tuple(r.get(c) for c in common) for r in current)==sorted(tuple(r.get(c) for c in common) for r in original),role
            else:
                assert a.keys()==b.keys(),role
                for key,x in a.items():
                    for c in common:
                        left=x[c];right=b[key][c]
                        if left==right:continue
                        try:assert math.isclose(float(left),float(right),rel_tol=1e-10,abs_tol=1e-7),(role,c,left,right)
                        except ValueError:raise AssertionError((role,c,left,right))
        compared.append(dict(role=role,rows=len(current),passed=True))
    for menu in ['M15','M16','M17','M18']:
        for run in ['legacy',FULL]:
            value=call(f'/web-api/inventory/view?menu_id={menu}&run_id={run}');assert value['query_scope']['product_count']==27
    base=call('/web-api/inventory/view?menu_id=M18');none=call('/web-api/inventory/view?menu_id=M18&scenario=NO_FUTURE_RECEIPTS')
    assert float(none['metrics']['unmet_demand_kg'])>float(base['metrics']['unmet_demand_kg'])
    spec=json.loads((R/'web/catalog/datasets.json').read_text(encoding='utf-8'))
    for item in spec:
        if not item.get('inventory54'):continue
        if item['kind']=='csv':call('/web-api/table/'+item['id']+'?page_size=1')
        elif item['kind']=='text':call('/web-api/document/'+item['id'])
        else:assert call('/web-api/graph/'+item['id'],raw=True).startswith(b'\x89PNG\r\n\x1a\n')
    before=hashlib.sha256((R/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_bytes()).hexdigest()
    # 이미 정상 완료한 부분 계산은 다시 실행하지 않고 저장 결과로 검증한다.
    partial=next((r for r in call('/web-api/execution/runs')['runs'] if r['state']=='COMPLETED' and r.get('analysis_stage')=='54' and r.get('forecast_source')==PORTABLE and r['scope'].get('product_id')=='1'),None)
    if partial is None:
        partial=call('/web-api/execution/runs',dict(operations=['inventory','inventory_scenarios'],forecast_source=PORTABLE,forecast_base_date='2026-11-21',business_id='1',product_id='1',scenarios=['BASE','NO_FUTURE_RECEIPTS']),202)
        call('/web-api/execution/runs',dict(operations=['inventory']),409)
        partial=wait(partial['run_id'])
    assert partial['state']=='COMPLETED',partial
    assert partial['scope']['is_partial'] and partial['forecast_dependency']['source']=='portable_v2' and partial['forecast_dependency']['prediction_executed'] is False
    p=call('/web-api/inventory/view?run_id='+partial['run_id']);assert p['query_scope']['product_count']==1;assert len(p['comparison'])==2
    call('/web-api/inventory/view?run_id='+partial['run_id']+'&scenario=SUM_INDEPENDENT',expected=404)
    assert before==hashlib.sha256((R/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_bytes()).hexdigest()
    # 부분 예측을 사업자 전체 재고에 오용하는 요청은 실패하며 완료 결과는 보존한다.
    saved_path=R/'data/processed_v4/web_runs_stage_53'/FULL/'job.json';normal_hash=hashlib.sha256(saved_path.read_bytes()).hexdigest()
    bad=call('/web-api/execution/runs',dict(operations=['inventory'],forecast_source='7cb18694d4a04b1d9cbf891acd96cee8'),202)
    call('/web-api/execution/runs',dict(operations=['inventory']),409)
    bad=wait(bad['run_id']);assert bad['state']=='FAILED'
    assert normal_hash==hashlib.sha256(saved_path.read_bytes()).hexdigest()
    report=dict(checks=CHECKS,full_run_id=FULL,full_seconds=full['elapsed_seconds'],full_stages=full['stages'],full_prediction_executed=False,partial_run_id=partial['run_id'],partial_seconds=partial['elapsed_seconds'],partial_prediction_executed=False,failure_run_id=bad['run_id'],tables_compared=compared,old_pointer_unchanged=True,completed_result_preserved=True)
    (O/'http_validation_54.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
