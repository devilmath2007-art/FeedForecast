"""61: connection checks only; no inference/training or operational writes."""
import copy,csv,io,json,time,urllib.request,urllib.error,unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from feedforecast import Settings,AnalysisService
from api.dependencies import Resources
from feedforecast.data_loader import from_frames,load_saved_forecast,demand_identity
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
CHECKS=[]
def check(name,ok,**details):
 CHECKS.append(dict(name=name,status='PASS' if ok else 'FAIL',**details))
 if not ok:raise AssertionError(name)
def request(path,body=None):
 req=urllib.request.Request('http://127.0.0.1:8000'+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
 try:
  with urllib.request.urlopen(req,timeout=60) as r:return r.status,r.read()
 except urllib.error.HTTPError as e:return e.code,e.read()
def main():
 # Actual socket HTTP for every public route; reuse prior positive analysis evidence.
 expected=json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
 code,raw=request('/openapi.json');check('OpenAPI original 10-route contract unchanged',code==200 and json.loads(raw)==expected)
 for path in ['/health','/api/v1/data/status','/api/v1/models/current','/api/v1/status']:
  code,raw=request(path);check('public GET '+path,code==200)
 for path in ['/api/v1/forecast/demand','/api/v1/inventory/projection','/api/v1/inventory/risk','/api/v1/purchase/recommendation','/api/v1/analysis/run']:
  code,raw=request(path,{'business_id':'invalid'});check('public POST input guard '+path,code==422)
 code,raw=request('/api/v1/evaluation/forecast',{});check('public POST evaluation input guard',code==422)
 for path in ['/docs','/redoc']:
  code,raw=request(path);check('documentation '+path,code==200)
 _,raw=request('/web-api/execution/runs');history_before=json.loads(raw)['runs']
 # Same query snapshot is consumed by the actual table, plot, CSV handlers.
 q='version=V4&business_id=1&product_id=1&date_from=2021-12-20&date_to=2022-01-05'
 code,raw=request('/web-api/table/period67_monthly?'+q);table=json.loads(raw)
 code,raw=request('/web-api/download/period67_monthly?'+q);csvrows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
 code,raw=request('/web-api/period/plot/period67_monthly?'+q);plot=json.loads(raw)
 check('period table CSV rows same',table['rows']==[{k:(None if v=='' else v) for k,v in r.items()} for r in csvrows])
 # Plot has registered series metadata; compare exact kg against rows.
 check('period plot exact quantities',[(p['x'],p['values']['demand_kg']) for p in plot['points']]==[(p['date'],float(p['demand_kg'])) for p in table['rows']])
 (OUT/'period_http_evidence.json').write_text(json.dumps({'table':table,'plot':plot},ensure_ascii=False,indent=2),encoding='utf-8')
 check('partial month observed days and kg',[(r['demand_kg'],r['observed_days']) for r in csvrows]==[('4371.46','12'),('722.31','5')])
 _,raw=request('/web-api/forecast/view');forecast=json.loads(raw)
 for menu in ['M15','M16','M17']:
  code,raw=request('/web-api/inventory/view?menu_id='+menu+'&run_id=737573912aff4d9ab804d31b959db9cd');inventory=json.loads(raw)
  check('saved forecast inventory risk purchase base '+menu,code==200 and '2026-11-21' in json.dumps(inventory) and forecast['metadata']['forecast_base_date']=='2026-11-21')
 # Reconstruct EXACT prior approved trial in memory, reuse its saved real prediction.
 s=Settings();r=Resources(s)
 with patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('NO NEW INFERENCE')),patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('NO TRAINING')):
  try:
   parent=r.bundle();frames={k:d.copy(deep=True) for k,d in parent.frames.items()}
   approved=ROOT/'data/processed_v4/data_acceptance_stage_60_8';a=json.loads((approved/'test_approval.json').read_text(encoding='utf-8'));meta=a['metadata']
   c=frames['farm_daily_consumptions'];last=c[c.usage_date==c.usage_date.max()].copy();next_id=int(c.consumption_id.max())+1;extra=[]
   days=pd.date_range(pd.Timestamp(a['previous_complete_through'])+pd.Timedelta(days=1),a['common_complete_through'])
   for day in days:
    d=last.copy();d['usage_date']=day;d['consumption_id']=range(next_id,next_id+len(d));next_id+=len(d);extra.append(d)
   frames['farm_daily_consumptions']=pd.concat([c,*extra],ignore_index=True)
   order=int(frames['orders'].order_id.max())+1;item=int(frames['order_items'].order_item_id.max())+1
   frames['orders']=pd.concat([frames['orders'],pd.DataFrame([dict(order_id=order,farm_id=1,ordered_at=days[0],expected_delivery_date=days[0]+pd.Timedelta(days=2),order_status='CONFIRMED',data_source='SIMULATED',created_at=pd.NaT,updated_at=pd.NaT)])],ignore_index=True)
   frames['order_items']=pd.concat([frames['order_items'],pd.DataFrame([dict(order_item_id=item,order_id=order,product_id=1,ordered_qty_kg=123.45)])],ignore_index=True)
   bundle=from_frames(frames,meta,s)
   trial=json.loads((approved/'integration_evidence.json').read_text(encoding='utf-8'));folder=approved/'test_saved_forecasts'/trial['run_id']
   saved=load_saved_forecast(bundle,s,directory=folder)
   check('prior approved real forecast input identity exact',saved.policies['demand_input_id']==demand_identity(bundle))
   check('data version dates remain separate',saved.forecast_base_date==a['common_complete_through'] and parent.metadata['coverage']['orders']['complete_through']==a['previous_complete_through'] and not (ROOT/'data/approved_versions/active.json').exists())
   result=r.service.project_inventory(bundle,forecast=saved)
   check('new demand completion DOES NOT extend inventory closure',not result.succeeded and result.error['code']=='FORECAST_BASE_MISMATCH',error=result.error,forecast_base=saved.forecast_base_date,inventory_complete_through=bundle.metadata['inventory_coverage']['complete_through'])
  finally:r.close()
 _,raw=request('/web-api/execution/runs');check('read checks created no analysis runs',json.loads(raw)['runs']==history_before)
 (OUT/'connection_results.json').write_text(json.dumps(CHECKS,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(CHECKS,ensure_ascii=False,indent=2))
if __name__=='__main__':
 try:main()
 finally:(OUT/'connection_results.json').write_text(json.dumps(CHECKS,ensure_ascii=False,indent=2),encoding='utf-8')
