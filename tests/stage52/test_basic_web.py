"""52단계 저장 자료·기술통계·계약 회귀. 연구 재실행과 모델 학습을 차단한다."""
import ast,csv,io,json,math,re,statistics,unittest
from pathlib import Path
from collections import defaultdict
from contextlib import ExitStack
from decimal import Decimal
from datetime import datetime,timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService,_legacy
ROOT=Path(__file__).resolve().parents[2];VIEW=ROOT/'data/processed_v4/web_stage_52/views'
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.daily=rows(ROOT/'data/processed_v4/daily_demand_v4.csv')
    def test_month_year_conservation(self):
        for name,width in [('monthly',7),('yearly',4)]:
            totals=defaultdict(Decimal)
            for r in self.daily:totals[(r['business_id'],r['product_id'],r['date'][:width])]+=Decimal(r['demand_kg'])
            actual=rows(VIEW/(name+'.csv'));self.assertEqual(len(totals),len(actual))
            for r in actual:self.assertLess(abs(Decimal(r['demand_kg'])-totals[(r['business_id'],r['product_id'],r['date'][:width])]),Decimal('0.0000001'))
    def test_independent_variance_std(self):
        xs=[float(r['demand_kg']) for r in self.daily if r['product_id']=='1'];r=next(r for r in rows(VIEW/'statistics.csv') if r['product_id']=='1')
        self.assertAlmostEqual(float(r['mean_kg']),statistics.mean(xs),places=9);self.assertAlmostEqual(float(r['variance_kg2']),statistics.variance(xs),places=7);self.assertAlmostEqual(float(r['std_kg']),statistics.stdev(xs),places=9)
    def test_original_05_log_all_products(self):
        lookup={(r['business_id'],r['product_id']):r for r in rows(VIEW/'statistics.csv')};seen=0
        for line in (ROOT/'data/processed_v4/logs/05_demand_statistics.txt').read_text(encoding='utf-8').splitlines():
            m=re.match(r'^\s*(\d+)\s+(\d+)\s+(.+)$',line)
            if not m:continue
            fields=m[3].split()[-10:]
            try:nums=[float(x.replace(',','')) for x in fields]
            except ValueError:continue
            r=lookup[(m[1],m[2])]
            for col,value in zip(['days','total_kg','mean_kg','std_kg','min_kg','max_kg','median_kg','zero_days','cv_percent','zero_rate_percent'],nums):self.assertLessEqual(abs(float(r[col])-value),.0051,(m[1],m[2],col))
            seen+=1
        self.assertEqual(seen,27)
    def test_original_10_log_farm_results(self):
        lookup={(r['farm_id'],r['product_name']):r for r in rows(VIEW/'farm_statistics.csv')};seen=0
        for line in (ROOT/'data/processed_v4/logs/10_order_consumption_analysis.txt').read_text(encoding='utf-8').splitlines():
            m=re.match(r'^\s*(\d+)\s+(.+)$',line)
            if not m:continue
            fields=m[2].split()
            if len(fields)<7:continue
            name=' '.join(fields[:-6]);key=(m[1],name)
            if key not in lookup:continue
            values=[float(x.replace(',','')) for x in fields[-6:]];r=lookup[key]
            for col,value in zip(['interval_mean','daily_order_mean_kg','daily_consumption_mean_kg','qty_mean_kg','expected_order_qty_kg','difference_rate_percent'],values):self.assertLessEqual(abs(float(r[col])-value),.0051,(key,col))
            seen+=1
        self.assertEqual(seen,270)
    def test_ma14_and_initial_nulls(self):
        selected=[r for r in rows(VIEW/'moving_average.csv') if r['product_id']=='1'];source=[float(r['demand_kg']) for r in self.daily if r['product_id']=='1']
        for n in [7,14,30]:
            self.assertTrue(all(r[f'ma{n}_kg']=='' for r in selected[:n-1]));self.assertAlmostEqual(float(selected[n-1][f'ma{n}_kg']),sum(source[:n])/n,places=9)
    def test_herd_ids_dates_and_stage_sum(self):
        data=rows(VIEW/'herd_monthly.csv');self.assertEqual(len(data),1800);self.assertEqual(len({r['farm_id'] for r in data}),30)
        for r in data:
            self.assertEqual(int(r['head_count']),sum(int(r[c]) for c in ['growing','early_fattening','late_fattening']))
            self.assertEqual(datetime.fromisoformat(r['date'])-datetime.fromisoformat(r['source_month']+'-01'),timedelta(days=1421))
            self.assertGreater(r['available_date'],r['date']);self.assertRegex(r['source_farm_code'],r'^F\d{3}$')
    def test_saved_regression_exact_four_places(self):
        actual=rows(VIEW/'regression_saved.csv');self.assertEqual(len(actual),36)
        source=(ROOT/'data/processed_v4/logs/09_herd_order_relationship.txt').read_text(encoding='utf-8');name=None;expected={}
        for line in source.splitlines():
            m=re.fullmatch(r'\[(.+)\]',line.strip())
            if m:name=m[1]
            m=re.fullmatch(r'모델 ([ABCD]): R2 = (-?[\d.]+)',line.strip())
            if m:expected[(name,m[1])]=m[2]
        self.assertEqual({(r['product_name'],r['model']):r['r2'] for r in actual},expected)
    def test_no_fit_code_and_no_old_entrypoint(self):
        for relative in ['tests/stage52/build_views.py','feedforecast/basic_web_analysis.py']:
            tree=ast.parse((ROOT/relative).read_text(encoding='utf-8'));calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ['fit','train','load_pair']];self.assertFalse(calls)
    def test_read_only_lineage_and_complete_coverage(self):
        lineage=json.loads((ROOT/'data/processed_v4/web_stage_52/view_lineage_52.json').read_text(encoding='utf-8'));self.assertFalse(lineage['model_fit']);self.assertFalse(lineage['research_main_executed']);self.assertEqual(lineage['farm_product_combinations'],270)
        self.assertTrue(all(r['complete_consumption_days']=='True' for r in rows(VIEW/'farm_statistics.csv')))

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack=ExitStack();cls.guards=[]
        for name in ['forecast_demand','project_inventory','analyze_inventory_risk','recommend_purchase','run_full_analysis','evaluate_forecast','train_candidate']:cls.guards.append(cls.stack.enter_context(patch.object(AnalysisService,name,side_effect=AssertionError('연구/학습 실행 금지'))))
        cls.guards.append(cls.stack.enter_context(patch.object(_legacy,'operational',side_effect=AssertionError('모델 로딩 금지'))));cls.app=create_app();cls.client=TestClient(cls.app);cls.client.__enter__()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None);cls.stack.close();assert all(g.call_count==0 for g in cls.guards)
    def get(self,path,**kwargs):return self.client.get(path,**kwargs)
    def test_all_five_screens_cover_ten_items(self):
        ids=[]
        for menu in ['M02','M03','M04','M05','M06']:
            r=self.get('/web-api/basic/screen/'+menu);self.assertEqual(r.status_code,200);d=r.json();ids+=d['checklist_ids'];self.assertTrue(d['purpose'] and d['interpretation'] and d['limitations'])
        self.assertEqual(ids,[f'A{n:03}' for n in range(2,12)])
    def test_all_registered52_sources(self):
        config=self.get('/web-api/config').json();items=[i for i in config['datasets'] if i.get('basic') and not i.get('period_view') and not i['id'].startswith('supplement56_')];self.assertEqual(len(items),61) # 52단계 원목록;56단계 보완 원문은 별도 통합 검증
        for item in items:
            path=('/web-api/table/' if item['kind']=='csv' else '/web-api/document/' if item['kind']=='text' else '/web-api/graph/')+item['id']
            with self.subTest(id=item['id']):self.assertEqual(self.get(path).status_code,200)
    def test_version_separation(self):
        v4=self.get('/web-api/table/basic_table_summary').json();v3=self.get('/web-api/table/basic_v3_summary').json();self.assertEqual(v4['data_version'],'V4');self.assertEqual(v3['data_version'],'V3')
        self.assertEqual(next(r['rows'] for r in v4['rows'] if r['table']=='products'),'27');self.assertEqual(next(r['rows'] for r in v3['rows'] if r['table']=='products'),'9')
    def test_scope_2740_is_one_product(self):
        full=self.get('/web-api/dashboard').json();business=self.get('/web-api/dashboard?business_id=1').json();product=self.get('/web-api/dashboard?business_id=1&product_id=1').json()
        self.assertFalse(full['query_scope']['is_filtered']);self.assertEqual(len(full['business_forecast']),3);self.assertEqual(business['query_scope']['product_count'],9);self.assertEqual(product['query_scope']['product_count'],1)
        self.assertEqual(round(Decimal(product['metrics']['predicted_7d_kg']),2),Decimal('2740.29'));self.assertEqual(round(Decimal(business['metrics']['predicted_7d_kg']),2),Decimal('99798.28'));self.assertTrue(full['forecast_run_id'] and full['inventory_run_id'])
    def test_correlation_matches_saved_matrix(self):
        d=self.get('/web-api/basic/plot/correlation?business_id=1&product_id=1&other_product_id=2').json();r=next(r for r in rows(VIEW/'product_correlation.csv') if r['product_id']=='1' and r['other_product_id']=='2')
        self.assertAlmostEqual(d['stats']['pearson_r'],float(r['pearson_r']),places=12);self.assertEqual(d['stats']['sample_count'],1826);self.assertEqual(len(d['points']),1826)
    def test_no_cross_business_correlation(self):self.assertEqual(self.get('/web-api/basic/plot/correlation?product_id=1&other_product_id=10').status_code,400)
    def test_constant_or_short_pair_undefined(self):
        d=self.get('/web-api/basic/plot/correlation?product_id=1&other_product_id=2&date_from=2021-11-22&date_to=2021-11-22').json();self.assertIsNone(d['stats']['pearson_r']);self.assertEqual(d['stats']['sample_count'],1)
    def test_moving_period_preserves_prior_window(self):
        d=self.get('/web-api/basic/plot/moving?product_id=1&date_from=2021-11-29&date_to=2021-11-29').json();self.assertEqual(len(d['points']),1);self.assertIsNotNone(d['points'][0]['values']['ma7_kg']);self.assertIsNone(d['points'][0]['values']['ma14_kg'])
    def test_all_plot_modes(self):
        for kind,query in [('timeline','dataset_id=basic_monthly'),('moving','product_id=1'),('herd-time','farm_id=1'),('weekday','product_id=1'),('farm-cycle','product_id=1'),('consumption','product_id=1'),('herd-regression','product_id=1')]:
            with self.subTest(kind=kind):r=self.get('/web-api/basic/plot/'+kind+'?'+query);self.assertEqual(r.status_code,200);self.assertLessEqual(len(r.json()['points']),2000)
    def test_unregistered_documents(self):
        for id in ['unknown','AGENTS.md','..%2FAGENTS.md']:self.assertEqual(self.get('/web-api/document/'+id).status_code,404)
        self.assertEqual(self.get('/web-api/basic/screen/M07').status_code,404)
    def test_static_summary_date_not_silent(self):self.assertEqual(self.get('/web-api/table/basic_statistics?date_from=2026-01-01').status_code,400)
    def test_farm_filters_download(self):
        r=self.get('/web-api/download/basic_farm_statistics?business_id=2&product_id=10&farm_id=11');self.assertEqual(r.status_code,200);d=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))));self.assertEqual(len(d),1);self.assertEqual(d[0]['farm_id'],'11')
    def test_sort_and_search_saved_r2(self):
        d=self.get('/web-api/table/basic_regression_saved',params={'q':'배합사료','sort':'r2','direction':'desc'}).json();self.assertEqual(d['total'],12);self.assertEqual(float(d['rows'][0]['r2']),max(float(r['r2']) for r in rows(VIEW/'regression_saved.csv') if '배합사료' in r['product_name']))
    def test_glossary_and_column_terms_complete(self):
        cfg=self.get('/web-api/config').json();ids={t['term_id'] for t in cfg['glossary']};self.assertGreaterEqual(len(ids),61)
        for menu in ['M02','M03','M04','M05','M06']:self.assertTrue(set(self.get('/web-api/basic/screen/'+menu).json()['term_ids'])<=ids)
        for item in cfg['datasets']:
            if item.get('basic'):self.assertTrue(set(item.get('column_terms',{}).values())<=ids)
    def test_no_analysis_or_model_loading(self):
        self.get('/web-api/basic/plot/consumption?product_id=1');self.assertTrue(all(g.call_count==0 for g in self.guards));self.assertEqual(self.app.state.resources.service.models.loads,0);self.assertIsNone(self.app.state.resources._bundle)
    def test_openapi_still_same(self):
        expected=json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'));self.assertEqual(self.get('/openapi.json').json(),expected)
    def test_updated_web_assets_revalidate(self):
        r=self.get('/static/js/components/glossary.js?v=52');self.assertEqual(r.status_code,200);self.assertEqual(r.headers['cache-control'],'no-cache');self.assertIn('t.word_meanings,t.definition',r.text);self.assertRegex(self.get('/').text,r'app\.js\?v=\d+')

if __name__=='__main__':unittest.main()
