"""웹 조회 회귀. 예측/학습은 금지하고 저장 수량과 계약을 검증한다."""
import csv,json,io,tempfile,unittest,hashlib
from pathlib import Path
from decimal import Decimal
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from unittest.mock import patch
from contextlib import ExitStack
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService
from feedforecast import _legacy
from feedforecast.web_result_store import WebResultStore,WebDataError

ROOT=Path(__file__).resolve().parents[2]

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guards=ExitStack();cls.forbidden=[]
        for name in ['forecast_demand','project_inventory','analyze_inventory_risk','recommend_purchase','run_full_analysis','evaluate_forecast','train_candidate']:
            cls.forbidden.append(cls.guards.enter_context(patch.object(AnalysisService,name,side_effect=AssertionError('분석/학습 금지'))))
        cls.forbidden.append(cls.guards.enter_context(patch.object(_legacy,'operational',side_effect=AssertionError('연구/모델 로딩 금지'))))
        cls.app=create_app();cls.client=TestClient(cls.app);cls.client.__enter__()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None);cls.guards.close();assert all(x.call_count==0 for x in cls.forbidden)
    def get(self,path,**kwargs):return self.client.get(path,**kwargs)
    def test_home(self):
        r=self.get('/');self.assertEqual(r.status_code,200);self.assertIn('종합 대시보드',r.text);self.assertIn("default-src 'self'",r.headers['content-security-policy'])
    def test_config_menus_terms(self):
        r=self.get('/web-api/config');self.assertEqual(r.status_code,200);d=r.json();self.assertEqual(len(d['menus']),21);self.assertTrue({'forecast','available-stock','safety-stock','shortage','unmet-demand','partial','base-date','kg','MA7','MA14','MA30','MAE','RMSE','Bias','WAPE','Random-Forest','TWO_STAGE_RF_HARD','NULL'} <= {t['term_id'] for t in d['glossary']})
        fields={'term_id','english','word_meanings','korean','definition','formula','example','project_usage','interpretation','limitations','source'}
        self.assertTrue(all(fields<=set(t) for t in d['glossary']))
    def test_dashboard_saved_values(self):
        d=self.get('/web-api/dashboard').json();pointer=json.loads((ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'));m=d['metrics']
        for key,reference in [('predicted_7d_kg','forecast_order_kg'),('available_stock_kg','available_stock_kg'),('partial_purchase_kg','base_recommended_7d_kg')]:self.assertLess(abs(Decimal(m[key])-Decimal(str(pointer[reference]))),Decimal('0.0000001'))
        self.assertEqual(m['safety_breach_products'],pointer['base_safety_breach_products']);self.assertEqual(m['shortage_products'],pointer['base_shortage_products'])
        path=ROOT/next(s for s in d['sources'] if s.endswith('inventory_risk_by_product_v4.csv'))
        with path.open(encoding='utf-8-sig') as f:risk=[r for r in csv.DictReader(f) if r['scenario']=='BASE']
        self.assertEqual(Decimal(m['unmet_demand_kg']),sum((Decimal(r['unmet_at_due_kg']) for r in risk),Decimal(0)))
        self.assertEqual(m['first_shortage_date'],min(r['first_shortage_date'] for r in risk if r['first_shortage_date'])[:10])
    def test_business_graph_totals(self):
        d=self.get('/web-api/dashboard').json();self.assertEqual(sum((Decimal(r['predicted_kg']) for r in d['business_forecast']),Decimal(0)),Decimal(d['metrics']['predicted_7d_kg']))
        self.assertTrue(all(isinstance(r['business_id'],str) for r in d['business_forecast']))
    def test_scope(self):
        d=self.get('/web-api/dashboard?business_id=2').json();self.assertEqual([r['business_id'] for r in d['business_forecast']],['2'])
        self.assertEqual(self.get('/web-api/dashboard?business_id=2&product_id=1').status_code,404)
    def test_no_analysis(self):
        for route in ['/','/web-api/config','/web-api/dashboard','/web-api/table/forecast_farm?page_size=10','/web-api/graph/business_forecast_png']:self.assertEqual(self.get(route).status_code,200)
        self.assertIsNone(self.app.state.resources._bundle);self.assertEqual(self.app.state.resources.service.models.loads,0);self.assertTrue(all(g.call_count==0 for g in self.forbidden))
    def test_pagination(self):
        one=self.get('/web-api/table/forecast_weekly?page=1&page_size=20').json();two=self.get('/web-api/table/forecast_weekly?page=2&page_size=20').json();self.assertEqual(one['total'],27);self.assertEqual(len(one['rows']),20);self.assertEqual(len(two['rows']),7)
    def test_numeric_id_sort(self):
        d=self.get('/web-api/table/forecast_weekly?sort=product_id&direction=desc').json();self.assertEqual(d['rows'][0]['product_id'],'27')
    def test_search(self):
        d=self.get('/web-api/table/forecast_weekly',params={'q':'배합사료'}).json();self.assertEqual(d['total'],9)
    def test_product_filter(self):
        d=self.get('/web-api/table/forecast_weekly?product_id=1').json();self.assertEqual(d['total'],1);self.assertEqual(d['rows'][0]['product_id'],'1')
    def test_farm_filter(self):
        d=self.get('/web-api/table/forecast_farm?farm_id=1&product_id=1').json();self.assertEqual(d['total'],7)
    def test_date_filter(self):
        d=self.get('/web-api/table/forecast_daily?date_from=2026-11-23&date_to=2026-11-23').json();self.assertEqual(d['total'],27)
    def test_weekly_period_overlap(self):self.assertEqual(self.get('/web-api/table/forecast_weekly?date_from=2026-11-24&date_to=2026-11-24').json()['total'],27)
    def test_invalid_ranges(self):
        for url in ['/web-api/table/forecast_daily?date_from=2026-12-01&date_to=2026-11-01','/web-api/table/forecast_weekly?farm_id=1','/web-api/table/available?date_from=2026-11-01','/web-api/table/forecast_weekly?sort=secret']:
            self.assertEqual(self.get(url).status_code,400,url)
    def test_invalid_query(self):
        for url in ['/web-api/table/forecast_weekly?page=0','/web-api/table/forecast_weekly?page_size=1000','/web-api/table/forecast_weekly?direction=other','/web-api/table/forecast_daily?date_from=no-date']:
            self.assertEqual(self.get(url).status_code,422)
    def test_csv_download_same_scope(self):
        r=self.get('/web-api/download/forecast_weekly?business_id=2');self.assertEqual(r.status_code,200);self.assertTrue(r.content.startswith(b'\xef\xbb\xbf'));data=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))));self.assertEqual(len(data),9);self.assertTrue(all(x['business_id']=='2' for x in data))
    def test_string_originals(self):
        d=self.get('/web-api/table/businesses').json();self.assertEqual(d['rows'][0]['business_number'],'0000000001');self.assertIsInstance(d['rows'][0]['business_id'],str)
    def test_unregistered(self):
        for name in ['AGENTS.md','metadata.json','secret','%2E%2E%2FAGENTS.md']:
            self.assertIn(self.get('/web-api/table/'+name).status_code,[404,400])
    def test_graph(self):
        r=self.get('/web-api/graph/business_forecast_png');self.assertEqual(r.status_code,200);self.assertTrue(r.content.startswith(b'\x89PNG'));self.assertEqual(self.get('/web-api/graph/unknown').status_code,404)
    def test_no_path_leak(self):
        r=self.get('/web-api/table/unknown');self.assertNotIn(str(ROOT),r.text);self.assertNotIn('Traceback',r.text)
    def test_static(self):
        for path in ['/static/css/app.css','/static/js/app.js','/static/js/components/common.js','/static/js/components/table.js','/static/js/components/graph.js','/static/js/components/glossary.js']:self.assertEqual(self.get(path).status_code,200,path)
        self.assertEqual(self.get('/static/%2e%2e/%2e%2e/AGENTS.md').status_code,404)
    def test_old_contract_unchanged(self):
        old=json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'));self.assertEqual(self.get('/openapi.json').json(),old)
        for path in ['/health','/docs','/redoc']:self.assertEqual(self.get(path).status_code,200)
    def test_offline_assets(self):
        for path in [ROOT/'web/templates/layout.html',*(ROOT/'web/static').rglob('*')]:
            if path.is_file():
                text=path.read_text(encoding='utf-8');self.assertNotIn('https://',text);self.assertNotIn('cdn.',text)
    def test_new_execution_absent(self):
        self.assertEqual(self.client.post('/web-api/run',json={}).status_code,404);d=self.get('/web-api/dashboard').json();self.assertIs(d['new_analysis_executed'],False);self.assertIs(d['model_training_performed'],False)
    def test_calendar_meaning(self):
        d=self.get('/web-api/dashboard').json();self.assertEqual(d['calendar_tomorrow'],str(datetime.now(ZoneInfo('Asia/Seoul')).date()+timedelta(days=1)));self.assertLess(d['training_to'],d['forecast_base_date']);self.assertEqual(d['forecast_from'],'2026-11-22')

class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);(self.root/'web/catalog').mkdir(parents=True);(self.root/'test.csv').write_text('product_id,value_kg,code\n9999999999999999999,0,00001\n9999999999999999998,,00002\n',encoding='utf-8');(self.root/'web/catalog/datasets.json').write_text(json.dumps([dict(id='test',kind='csv',path='test.csv',title='시험 표')]));self.store=WebResultStore(self.root)
    def tearDown(self):self.temp.cleanup()
    def test_19_digit_identifier(self):
        data=self.store.table('test',sort='product_id');self.assertEqual(data['rows'][0]['product_id'],'9999999999999999998');self.assertEqual(data['rows'][1]['product_id'],'9999999999999999999')
    def test_null_zero(self):
        d={r['code']:r for r in self.store.table('test')['rows']};self.assertEqual(d['00001']['value_kg'],'0');self.assertIsNone(d['00002']['value_kg']);self.assertEqual(d['00001']['code'],'00001')
    def test_no_original_fallback(self):
        with self.assertRaises(WebDataError):self.store.local('data/processed_v4/inventory_stage_40/latest_run_v4.json')
    def test_path_traversal(self):
        for p in ['../AGENTS.md','C:/PythonStudy/FeedForecast/AGENTS.md','C:\\x\\a','/tmp/a']:
            with self.subTest(path=p),self.assertRaises(WebDataError):self.store.local(p)
    def test_size_limit(self):
        self.store.MAX_BYTES=1
        with self.assertRaises(WebDataError) as c:self.store.table('test')
        self.assertEqual(c.exception.status,413)
    def test_cache_refreshes_changed_file(self):
        self.assertEqual(self.store.table('test')['total'],2);(self.root/'test.csv').write_text('product_id,value_kg,code\n1,9,00003\n');self.assertEqual(self.store.table('test')['total'],1)
    def test_safe_missing_source(self):
        (self.root/'test.csv').unlink()
        with self.assertRaises(WebDataError):self.store.table('test')

if __name__=='__main__':unittest.main()
