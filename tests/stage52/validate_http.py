"""52단계의 변경 경로를 실제 run_api.py 소켓에서 확인. 분석 POST 없음."""
import json,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/web_stage_52';BASE='http://127.0.0.1:8000'
def request(path,expected=200):
    start=time.perf_counter()
    try:
        with urllib.request.urlopen(BASE+path,timeout=30) as response:status=response.status;body=response.read()
    except urllib.error.HTTPError as e:status=e.code;body=e.read()
    record=dict(path=path,status=status,expected=expected,passed=status==expected,seconds=time.perf_counter()-start)
    assert record['passed'],record
    return record,body
def main():
    checks=[]
    for url in ['/','/web-api/config','/health','/docs','/redoc','/openapi.json']:
        record,body=request(url);checks.append(record)
        if url=='/web-api/config':config=json.loads(body)
        if url=='/openapi.json':assert json.loads(body)==json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
    for menu in ['M02','M03','M04','M05','M06']:checks.append(request('/web-api/basic/screen/'+menu)[0])
    for item in config['datasets']:
        if not item.get('basic'):continue
        prefix={'csv':'/web-api/table/','text':'/web-api/document/','png':'/web-api/graph/'}[item['kind']];checks.append(request(prefix+item['id'])[0])
    for query in ['','?business_id=1','?business_id=1&product_id=1']:
        record,raw=request('/web-api/dashboard'+query);checks.append(record)
        (OUT/('dashboard_all_52.json' if not query else 'dashboard_business1_52.json' if 'product_id' not in query else 'dashboard_product1_52.json')).write_bytes(raw)
    for kind,query in [('timeline','dataset_id=basic_daily'),('timeline','dataset_id=basic_monthly'),('timeline','dataset_id=basic_yearly'),('moving','product_id=1'),('correlation','product_id=1&other_product_id=2'),('farm-cycle','product_id=1'),('consumption','product_id=1'),('herd-regression','product_id=1'),('herd-time','farm_id=1'),('weekday','product_id=1')]:checks.append(request('/web-api/basic/plot/'+kind+'?'+query)[0])
    for path,expected in [('/web-api/document/unknown',404),('/web-api/basic/screen/M07',404),('/web-api/basic/plot/correlation?product_id=1&other_product_id=10',400),('/web-api/download/basic_farm_statistics?business_id=2&product_id=10&farm_id=11',200)]:checks.append(request(path,expected)[0])
    data=dict(checks=checks,passed=len(checks),actual_run_api=True,AI_analysis_POST_requests=0,model_training=False,old_OpenAPI_equal=True)
    (OUT/'http_validation_52.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(checks=len(checks),passed=len(checks)),ensure_ascii=False))
if __name__=='__main__':main()
