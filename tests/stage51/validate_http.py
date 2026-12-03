"""run_api.py의 실제 소켓 GET/계약 검증. 성공 예측/재학습은 호출하지 않는다."""
import csv,hashlib,json,sys,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/web_stage_51';BASE='http://127.0.0.1:8000'
def request(path,method='GET'):
    start=time.perf_counter();req=urllib.request.Request(BASE+path,method=method)
    try:
        with urllib.request.urlopen(req,timeout=30) as r:code=r.status;raw=r.read()
    except urllib.error.HTTPError as e:code=e.code;raw=e.read()
    return code,raw,time.perf_counter()-start
def main():
    checks=[]
    for path in ['/','/web-api/config','/web-api/dashboard','/web-api/table/forecast_weekly?page_size=20','/web-api/download/forecast_weekly?business_id=2','/web-api/graph/business_forecast_png','/health','/api/v1/status','/api/v1/data/status','/api/v1/models/current','/docs','/redoc','/openapi.json']:
        code,raw,seconds=request(path);checks.append(dict(method='GET',path=path,http=code,expected=200,passed=code==200,seconds=seconds))
        assert code==200,(path,code)
        if path=='/web-api/dashboard':(OUT/'dashboard_http_51.json').write_bytes(raw)
        if path=='/openapi.json':assert json.loads(raw)==json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
    for path in ['/api/v1/forecast/demand','/api/v1/inventory/projection','/api/v1/inventory/risk','/api/v1/purchase/recommendation','/api/v1/analysis/run','/api/v1/evaluation/forecast']:
        code,raw,seconds=request(path,'POST');checks.append(dict(method='POST',path=path,http=code,expected=422,passed=code==422,seconds=seconds));assert code==422,(path,code)
    for path in ['/web-api/table/unknown','/web-api/graph/unknown','/static/%2e%2e/%2e%2e/AGENTS.md']:
        code,raw,seconds=request(path);checks.append(dict(method='GET',path=path,http=code,expected=404,passed=code==404,seconds=seconds));assert code==404
    (OUT/'http_validation_51.json').write_text(json.dumps(dict(launch='run_api.py',base_url=BASE,checks=checks,passed=len(checks),analysis_success_requests_sent=0,training_requests_sent=0),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(checks=len(checks),passed=len(checks),actual_HTTP=True,AI_analysis_reexecuted=False),ensure_ascii=False))
if __name__=='__main__':main()
