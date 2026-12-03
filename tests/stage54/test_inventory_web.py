import csv,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from decimal import Decimal
import pandas as pd
from fastapi.testclient import TestClient
from api.main import create_app
from api.web_execution_routes import RunRequest
from feedforecast import AnalysisResult,Status
from feedforecast.web_result_store import WebResultStore,WebDataError
from feedforecast.web_inventory_execution import execute,obtain_forecast,select_tables
from feedforecast.web_inventory import SCENARIOS,enrich_table
ROOT=Path(__file__).resolve().parents[2]

class Contracts(unittest.TestCase):
    def test_input_scope_restrictions(self):
        for data in [dict(farm_id='1'),dict(date_from='2026-11-01'),dict(scenarios=['BASE','BASE']),dict(scenarios=['CUSTOM']),dict(forecast_source='../x')]:
            with self.assertRaises(ValueError):RunRequest(operations=['purchase'],**data)
        self.assertEqual(RunRequest(operations=['purchase'],business_id='9007199254740993').business_id,'9007199254740993')
    def test_catalog_covers_all_50_items(self):
        store=WebResultStore(ROOT);pages=store.json('web/catalog/inventory_pages.json');registered={store.resolve(x).name for x in store.registry() if x.get('inventory54')}
        with (ROOT/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv').open(encoding='utf-8-sig',newline='') as f:rows=[r for r in csv.DictReader(f) if r['menu_id'] in ['M15','M16','M17','M18']]
        self.assertEqual({id for p in pages for id in p['checklist_ids']},{r['item_id'] for r in rows})
        for r in rows:
            for field in ['saved_results','saved_graphs']:
                for name in r[field].split('; '):self.assertIn(Path(name).name,registered)
    def test_terms_complete(self):
        store=WebResultStore(ROOT);terms={t['term_id']:t for t in store.json('web/glossary/terms_ko.json')}
        ids=set(SCENARIOS)
        for d in store.registry():
            if d.get('inventory54'):ids.update(d.get('column_terms',{}).values())
        for s in store.json('web/catalog/inventory_pages.json'):ids.update(s['term_ids'])
        for id in ids:
            self.assertIn(id,terms)
            for key in ['english','word_meanings','definition','formula','example','project_usage','interpretation','limitations']:self.assertTrue(terms[id][key],(id,key))
    def test_scenario_filter_and_download(self):
        store=WebResultStore(ROOT);entry=next(e for e in store.registry() if e.get('inventory_role')=='risk_product')
        with TestClient(create_app()) as c:
            t=c.get('/web-api/table/'+entry['id']+'?scenario=NO_FUTURE_RECEIPTS&business_id=1&page_size=100').json()
            self.assertEqual(t['total'],9);self.assertTrue(all(r['scenario']=='NO_FUTURE_RECEIPTS' and r['business_id']=='1' for r in t['rows']))
            download=c.get('/web-api/download/'+entry['id']+'?scenario=BASE&product_id=1');self.assertEqual(download.status_code,200);self.assertEqual(len(list(csv.DictReader(download.text.lstrip('\ufeff').splitlines()))),1)
    def test_effect_alias_business_filter(self):
        store=WebResultStore(ROOT);entry=next(e for e in store.registry() if e.get('inventory_role')=='purchase_comparison')
        d=store.table(entry['id'],business_id='2',scenario='BASE',all_rows=True);self.assertEqual(d['total'],9);self.assertTrue(all(r['business_id_before']=='2' for r in d['rows']))
    def test_get_never_computes(self):
        with patch('feedforecast.AnalysisService.forecast_demand',side_effect=AssertionError('GET predict')),patch('feedforecast.AnalysisService.project_inventory',side_effect=AssertionError('GET project')),TestClient(create_app()) as c:
            for m in ['M15','M16','M17','M18']:
                r=c.get('/web-api/inventory/view?menu_id='+m);self.assertEqual(r.status_code,200);self.assertFalse(r.json()['new_analysis_executed'])
    def test_summary_matches_original(self):
        store=WebResultStore(ROOT)
        with TestClient(create_app()) as c:
            v=c.get('/web-api/inventory/view?menu_id=M17').json();dashboard=store.dashboard()
            for k in ['available_stock_kg','safety_breach_products','shortage_products','unmet_demand_kg','partial_purchase_kg']:self.assertEqual(str(v['metrics'][k]),str(dashboard['metrics'][k]))
            self.assertIsNone(v['metrics']['final_recommended_qty_kg']);self.assertEqual(len(v['comparison']),7);self.assertEqual(len(v['plot']['points']),7)
    def test_scope_and_unsupported_scenario(self):
        with TestClient(create_app()) as c:
            a=c.get('/web-api/inventory/view?business_id=1&product_id=1').json();self.assertEqual(a['query_scope']['product_count'],1);self.assertTrue(a['query_scope']['is_partial'])
            self.assertEqual(c.get('/web-api/inventory/view?business_id=2&product_id=1').status_code,404)
            self.assertEqual(c.get('/web-api/inventory/view?scenario=INVALID').status_code,400)
            none=c.get('/web-api/inventory/view?scenario=NO_FUTURE_RECEIPTS').json()
            self.assertEqual(float(none['metrics']['scenario_incoming_kg']),0.)
            self.assertGreater(float(none['metrics']['scheduled_receipts_kg']),0.)
    def test_table_unknown_filter_does_not_silently_ignore(self):
        store=WebResultStore(ROOT);t=next(t for t in store.registry() if t.get('inventory_role')=='risk_business')
        with self.assertRaises(WebDataError):store.table(t['id'],product_id='1')
    def test_dates_from_metadata_not_selected_upper(self):
        from feedforecast.web_jobs import WebJobs
        from threading import RLock
        resolved=AnalysisResult(Status.OK,'resolve',forecast_base_date='2028-03-05',data=dict(history_from='2028-01-01',completion_selection={'latest_common_completed_date':'2028-04-01'}))
        service=SimpleNamespace(resolve_forecast_base_date=lambda b,as_of:resolved,get_model_info=lambda:SimpleNamespace(data={'metadata':{'training_from':'2027-01-01','training_to':'2028-02-01','version':'m'}}))
        resources=SimpleNamespace(lock=RLock(),bundle=lambda:SimpleNamespace(data_id='x'),require=lambda x:x,service=service)
        # check 경계의 메타데이터 연결만 검사. 전체 실제 날짜 검증을 다시 실행하지 않는다.
        jobs=object.__new__(WebJobs);jobs.resources=resources;jobs.signatures=lambda:{};jobs.history=lambda:[]
        d=jobs.check('2028-03-05');self.assertEqual(d['supported_base_to'],'2028-04-01');self.assertEqual(d['supported_base_from'],'2028-02-02')

class Pipeline(unittest.TestCase):
    def test_live_lease_prevents_false_interruption_and_duplicate(self):
        from feedforecast.web_run_lease import RunLease
        from feedforecast.web_jobs import WebJobs,atomic
        with tempfile.TemporaryDirectory(dir=ROOT/'data/processed_v4/web_stage_54') as tmp:
            root=Path(tmp);id='a'*32;(root/id).mkdir();atomic(root/id/'job.json',dict(run_id=id,state='RUNNING',created_at='x',elapsed_seconds=0.,scope={},tables=[]))
            lease=RunLease(root/'execution.lock');self.assertTrue(lease.acquire())
            reader=WebJobs(SimpleNamespace(),WebResultStore(ROOT),root)
            try:
                self.assertEqual(reader.info(id)['state'],'RUNNING')
                with self.assertRaises(WebDataError):reader.submit({'operations':['forecast']})
            finally:reader.close();lease.close()
            recovered=WebJobs(SimpleNamespace(),WebResultStore(ROOT),root)
            try:self.assertEqual(recovered.info(id)['state'],'FAILED')
            finally:recovered.close()
    def setup_chain(self):
        r=AnalysisResult(Status.OK,'forecast_demand',forecast_base_date='2026-11-21',model_version='model',policies={'demand_input_id':'input'})
        projection=r.child('project_inventory',data={'available':pd.DataFrame([dict(business_id=1,product_id=1,available_stock_kg=10),dict(business_id=2,product_id=2,available_stock_kg=20)])},warnings=['가정'])
        rows=[dict(business_id=b,product_id=b,scenario=s,inventory_risk='부족',first_safety_breach='2026-11-22',first_shortage_date='2026-11-22',unmet_at_due_kg=b*10.,ending_backlog_kg=b*10.,expiry_loss_kg=0.) for b in [1,2] for s in ['BASE','NO_FUTURE_RECEIPTS']]
        risk=r.child('analyze_inventory_risk',data={'product':pd.DataFrame(rows),'business':pd.DataFrame(),'scenarios':pd.DataFrame()})
        purchase=r.child('recommend_purchase',data={'recommendations':pd.DataFrame([dict(business_id=1,product_id=1,scenario='BASE',recommended_7d_kg=5,final_recommended_qty_kg=None)])},warnings=['최종 미확정'],missing=['MOQ'])
        service=SimpleNamespace(project_inventory=Mock(return_value=projection),analyze_inventory_risk=Mock(return_value=risk),recommend_purchase=Mock(return_value=purchase),forecast_demand=Mock(side_effect=AssertionError('duplicate prediction')),models=SimpleNamespace(info=lambda:({'version':'model'},None)))
        jobs=SimpleNamespace(resources=SimpleNamespace(service=service,require=lambda x:x),store=SimpleNamespace(json=lambda p:{'archive_directory':'C:/old/forecast_id'}))
        return jobs,r,service
    def test_dependency_chain_once_and_selected_summary(self):
        jobs,f,s=self.setup_chain();scope=dict(forecast_base_date=f.forecast_base_date,business_id='1',product_id='1',scenarios=['BASE'])
        result,dep,stages=execute(jobs,object(),scope,{'inventory','inventory_risk','purchase','inventory_scenarios'},'legacy',f,dict(source='saved',prediction_executed=False))
        s.project_inventory.assert_called_once();self.assertIs(s.project_inventory.call_args.kwargs['forecast'],f);s.analyze_inventory_risk.assert_called_once();s.recommend_purchase.assert_called_once();s.forecast_demand.assert_not_called()
        self.assertEqual(result.data['risk_scenarios'].unmet_at_due_kg.iloc[0],10.);self.assertFalse(dep['prediction_executed']);self.assertNotEqual(result.run_id,f.run_id)
    def test_legacy_reuse_no_prediction(self):
        jobs,f,s=self.setup_chain();jobs.resources.settings=None
        with patch('feedforecast.web_inventory_execution.load_saved_forecast',return_value=f):
            actual,dep=obtain_forecast(jobs,object(),{'forecast_base_date':f.forecast_base_date},'legacy');self.assertIs(actual,f);self.assertFalse(dep['prediction_executed']);s.forecast_demand.assert_not_called()
    def test_reuse_rejects_model_date_or_partial_scope(self):
        jobs,f,s=self.setup_chain();jobs.resources.settings=None
        with patch('feedforecast.web_inventory_execution.load_saved_forecast',return_value=f):
            with self.assertRaises(WebDataError):obtain_forecast(jobs,object(),{'forecast_base_date':'2026-11-22'},'legacy')
        jobs.info=lambda id:dict(state='COMPLETED',scope={'is_partial':True},operations=['forecast'])
        with self.assertRaises(WebDataError):obtain_forecast(jobs,object(),{},'a'*32)
    def test_early_failure_does_not_call_purchase(self):
        jobs,f,s=self.setup_chain();s.project_inventory.side_effect=ValueError('시험 오류')
        with self.assertRaises(ValueError):execute(jobs,None,{'forecast_base_date':f.forecast_base_date,'scenarios':['BASE']},{'purchase'},'legacy',f)
        s.recommend_purchase.assert_not_called();s.forecast_demand.assert_not_called()
    def test_table_filter_preserves_before_ids(self):
        frame=pd.DataFrame([dict(business_id_before=1,product_id=1,scenario='BASE'),dict(business_id_before=2,product_id=2,scenario='BASE')])
        selected=select_tables({'effect':frame},{'business_id':'2','scenarios':['BASE']})['effect'];self.assertEqual(len(selected),1);self.assertEqual(len(frame),2)

if __name__=='__main__':unittest.main()
