import csv,json,math,tempfile,time,unittest
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from api.dependencies import Resources
from api.web_execution_routes import RunRequest
from feedforecast.web_result_store import WebResultStore,WebDataError
from feedforecast.web_jobs import WebJobs
from feedforecast.web_history import runs
R=Path(__file__).resolve().parents[2]
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

class ResearchTests(unittest.TestCase):
    def setUp(self):self.store=WebResultStore(R)
    def source(self,file):return next(d for d in self.store.registry() if d['path']=='data/processed_v4/'+file)
    def test_all_sixteen_metrics_equal_original(self):
        item=self.source('model_comparison_summary_v4.csv');actual=self.store.table(item['id'],scope='product_macro_mean',all_rows=True)
        original=[r for r in read(R/item['path']) if r['scope']=='product_macro_mean'];self.assertEqual(len(actual['rows']),16)
        self.assertEqual({r['model'] for r in actual['rows']},set(self.store.json('web/catalog/research_evaluation.json')['model_sources']))
        for row,old in zip(sorted(actual['rows'],key=lambda x:x['model']),sorted(original,key=lambda x:x['model'])):
            for col in ['MAE','RMSE','MAE_7days','Bias','WAPE']:self.assertEqual(row[col],old[col])
    def test_small_tables_and_large_guard(self):
        item=self.source('extended_rf_forecast_results_v4.csv');path=(R/item['path']).resolve();original_open=Path.open
        def guard(p,*args,**kw):
            if p.resolve()==path:raise AssertionError('큰 파일의 무조건 초기 읽기 금지')
            return original_open(p,*args,**kw)
        with patch.object(Path,'open',guard):
            with self.assertRaises(WebDataError) as e:self.store.table(item['id'])
            self.assertEqual(e.exception.status,413)
    def test_selected_raw_details_and_actuals(self):
        source=self.source('extended_rf_forecast_results_v4.csv');d=self.store.table(source['id'],model='RF-A',origin_date='2025-11-20',business_id='1',product_id='1',all_rows=True)
        self.assertEqual(len(d['rows']),7);self.assertEqual({r['horizon_day'] for r in d['rows']},{str(i) for i in range(1,8)})
        truth={(r['date'],r['product_id']):float(r['demand_kg']) for r in read(R/'data/processed_v4/test_demand_v4.csv')}
        for r in d['rows']:self.assertAlmostEqual(float(r['actual_kg']),truth[(r['forecast_date'],r['product_id'])],places=8)
    def test_png_catalog_all_and_same_path(self):
        gallery=self.store.json('web/catalog/graph_gallery.json');assets=read(R/'data/processed_v4/web_design_stage_50/source_asset_inventory_50.csv');paths={r['relative_path'].replace('\\','/') for r in assets if r['suffix']=='.png'}
        self.assertEqual(len(gallery),153);self.assertEqual({g.get('original_path',g['path']) for g in gallery},paths)
        for g in gallery:self.assertEqual(self.store.resolve(self.store.registered(g['id'],'png')),R/g['path'])
    def test_glossary_complete(self):
        terms={t['term_id']:t for t in self.store.json('web/glossary/terms_ko.json')};self.assertGreaterEqual(len(terms),165)
        for spec in self.store.json('web/catalog/research_pages.json'):
            for id in spec['term_ids']:
                self.assertIn(id,terms)
                for key in ['english','word_meanings','definition','formula','example','project_usage','interpretation','limitations']:self.assertTrue(terms[id][key],(id,key))
        self.assertIn('origin−k+1',terms['lag']['formula'])
    def test_get_does_not_predict_or_train(self):
        with patch('feedforecast.AnalysisService.forecast_demand',side_effect=AssertionError('GET predict')),patch('feedforecast.AnalysisService.train_candidate',side_effect=AssertionError('GET train')),TestClient(create_app()) as c:
            for menu in ['M07','M08','M09','M10','M11','M12','M13','M14','M19','M21']:self.assertEqual(c.get('/web-api/research/page/'+menu).status_code,200)
            for p in ['/web-api/gallery','/web-api/history','/web-api/history/detail/archive_1']:self.assertEqual(c.get(p).status_code,200)
    def test_gallery_pagination_filters_and_download(self):
        with TestClient(create_app()) as c:
            a=c.get('/web-api/gallery?page_size=12').json();b=c.get('/web-api/gallery?page=2&page_size=12').json();self.assertEqual(a['total'],153);self.assertEqual(len(a['rows']),12);self.assertFalse({r['id'] for r in a['rows']}&{r['id'] for r in b['rows']})
            archive=c.get('/web-api/gallery?kind=archived_run').json();self.assertGreater(archive['total'],0);self.assertTrue(all(r['kind']=='archived_run' for r in archive['rows']))
            d=c.get('/web-api/graph/'+a['rows'][0]['id']+'?download=true',headers={'Range':'bytes=0-7'});self.assertEqual(d.status_code,206);self.assertEqual(d.content,b'\x89PNG\r\n\x1a\n');self.assertIn('attachment',d.headers['content-disposition'])
    def test_paths_and_cross_history_tables_rejected(self):
        with TestClient(create_app()) as c:
            self.assertEqual(c.get('/web-api/research/page/../x').status_code,404)
            self.assertEqual(c.get('/web-api/history/detail/not-a-run').status_code,404)
            self.assertEqual(c.get('/web-api/history/compare?left=archive_1&right=archive_2&left_table=available&right_table=available').status_code,400)
    def test_old_conditions_not_falsely_equal(self):
        with TestClient(create_app()) as c:
            d=c.get('/web-api/history/compare?left=archive_1&right=archive_2').json();self.assertFalse(d['same_conditions']);self.assertTrue(any(r['equal'] is None for r in d['conditions']));self.assertNotEqual(d['conditions'][1]['left'],d['conditions'][1]['right'])
    def test_identical_result_deltas_and_null(self):
        id='737573912aff4d9ab804d31b959db9cd'
        with TestClient(create_app()) as c:
            d=c.get('/web-api/history/detail/'+id).json();table=next(t['id'] for t in d['tables'] if t['id'].endswith('_purchase_recommendations'))
            x=c.get('/web-api/history/compare',params=dict(left=id,right=id,left_table=table,right_table=table)).json();self.assertTrue(x['same_conditions']);self.assertEqual(x['total'],189)
            for row in x['rows']:
                for key,value in row.items():
                    if key.endswith('_right_minus_left'):self.assertTrue(value is None or float(value)==0)
    def test_interrupted_separate_without_mutation(self):
        record=dict(run_id='a'*32,state='FAILED',error='서버 중단으로 완료되지 않은 실행입니다.',scope={},tables=[])
        class Jobs:
            def history(self):return [record]
        d=runs(self.store,Jobs())[-1];self.assertEqual(d['state'],'INTERRUPTED');self.assertEqual(d['raw_state'],'FAILED');self.assertEqual(record['state'],'FAILED')
    def test_actual_prediction_plot_from_stored(self):
        item=self.source('ma_forecast_results_v4.csv')
        with TestClient(create_app()) as c:
            d=c.get('/web-api/research/plot/'+item['id'],params=dict(model='MA7',origin_date='2025-11-20',product_id='1')).json();self.assertEqual(len(d['points']),7);self.assertEqual({s['key'] for s in d['series']},{'actual_kg','predicted_kg'})
    def test_openapi_preserved(self):
        with TestClient(create_app()) as c:self.assertEqual(c.get('/openapi.json').json(),json.loads((R/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8')))
    def test_safe_evaluation_schema(self):
        for q in [dict(operations=['research_evaluation']),dict(operations=['research_evaluation','forecast'],research_dataset_id='research55_001',research_model='MA7',research_origin_date='2025-11-20'),dict(operations=['research_evaluation'],research_dataset_id='research55_001',research_model='MA7',research_origin_date='2025-11-20',farm_id='1')]:
            with self.assertRaises(ValueError):RunRequest(**q)
    def test_bootstrap_and_adverse_research_not_hidden(self):
        item=self.source('model_comparison_bootstrap_v4.csv');d=self.store.table(item['id'],all_rows=True)['rows'];row=next(r for r in d if r['new_model']=='TWO_STAGE_RF_HARD' and r['reference_model']=='RF-B' and r['metric']=='MAE');self.assertEqual(row['includes_zero'],'True')
        ablation=self.store.table(self.source('extended_forecast_ablation_v4.csv')['id'],all_rows=True)['rows'];self.assertTrue(any(float(r['MAE_difference'])>0 for r in ablation))

class EvaluationTests(unittest.TestCase):
    def test_evaluation_only_saved_tables_independent_metrics(self):
        resources=Resources();store=WebResultStore(R);spec=store.json('web/catalog/research_evaluation.json')
        with tempfile.TemporaryDirectory(dir=R/'data/processed_v4/web_stage_55') as tmp:
            jobs=WebJobs(resources,store,Path(tmp));store.job_lookup=jobs.registered
            try:
                request=dict(operations=['research_evaluation'],research_dataset_id=spec['model_sources']['MA7'],research_model='MA7',research_origin_date='2025-11-20',business_id='1',product_id='1')
                with patch.object(resources.service,'forecast_demand',side_effect=AssertionError('predict forbidden')),patch.object(resources.service,'train_candidate',side_effect=AssertionError('train forbidden')):
                    result=jobs.submit(request);deadline=time.monotonic()+30
                    while time.monotonic()<deadline:
                        result=jobs.info(result['run_id'])
                        if result['state'] not in ['QUEUED','RUNNING']:break
                        time.sleep(.05)
                    self.assertEqual(result['state'],'COMPLETED',result);self.assertIsNone(result['model_version']);self.assertTrue(result['scope']['is_partial'])
                    table=next(t for t in result['tables'] if t['id'].endswith('_evaluation_overall'));actual=store.table(table['id'])['rows'][0]
                    rows=store.table(spec['model_sources']['MA7'],model='MA7',origin_date='2025-11-20',product_id='1',all_rows=True)['rows'];errors=[float(r['predicted_kg'])-float(r['actual_kg']) for r in rows];volume=sum(float(r['actual_kg']) for r in rows)
                    expected=dict(MAE=sum(map(abs,errors))/7,RMSE=math.sqrt(sum(e*e for e in errors)/7),Bias=sum(errors)/7,MAE_7days=abs(sum(errors)),WAPE=sum(map(abs,errors))/volume*100)
                    for k,v in expected.items():self.assertAlmostEqual(float(actual[k]),v,places=7)
            finally:jobs.close();resources.close()

if __name__=='__main__':unittest.main()
