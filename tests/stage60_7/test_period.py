import unittest,csv,io,json
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
from contextlib import ExitStack
from feedforecast import AnalysisService
import pandas as pd
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast.web_result_store import WebResultStore
from feedforecast.web_period import calculate,options
ROOT=Path(__file__).resolve().parents[2]
class PeriodTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.store=WebResultStore(ROOT);cls.guards=ExitStack();cls.blocked=[cls.guards.enter_context(patch.object(AnalysisService,name,side_effect=AssertionError('no analysis/training'))) for name in ['train_candidate','forecast_demand','project_inventory','evaluate_forecast']]
 @classmethod
 def tearDownClass(cls):
  cls.guards.close()
  for mock in cls.blocked:assert mock.call_count==0
 def test_01_common_window_null_and_sample_variance(self):
  d,_=calculate(self.store,'daily',business_id='1',product_id='1',date_from='2021-11-22',date_to='2021-11-23');s,_=calculate(self.store,'statistics',business_id='1',product_id='1',date_from='2021-11-22',date_to='2021-11-23')
  self.assertEqual(list(d.observed_days),[1,1]);self.assertEqual(s.days.iloc[0],2);self.assertAlmostEqual(s.variance_kg2.iloc[0],(79.55-15.05)**2/2)
  with TestClient(create_app()) as c:
   r=c.get('/web-api/table/period67_statistics',params=dict(product_id='1',date_from='2021-11-24',date_to='2021-11-24')).json()['rows'][0];self.assertEqual(r['total_kg'],'0.0');self.assertIsNone(r['std_kg']);self.assertIsNone(r['cv_percent'])
 def test_02_dashboard_past_and_future_are_separate(self):
  with TestClient(create_app()) as c:
   html=c.get('/').text;self.assertIn('past-filters',html);self.assertIn('미래 예측 상세 시작일',html);self.assertIn('과거 관측기간 분석',html)
   before=c.get('/web-api/dashboard').json()['metrics'];c.get('/web-api/table/period67_daily',params=dict(product_id='1',date_from='2026-11-01',date_to='2026-11-07'));self.assertEqual(c.get('/web-api/dashboard').json()['metrics'],before)
 def test_03_versions_and_filtered_overview(self):
  for v,n in [('V2',3),('V3',9),('V4',27)]:
   o=options(self.store,v);self.assertEqual(len(o['products']),n);self.assertEqual(o['version'],v)
   with TestClient(create_app()) as client:
    response=client.get('/web-api/period/options',params={'version':v});self.assertEqual(response.status_code,200,response.text);self.assertEqual(len(response.json()['products']),n)
  d,_=calculate(self.store,'overview',version='V2',business_id='B001',product_id='P001',farm_id='F001',date_from='2018-01-01',date_to='2018-01-09');self.assertEqual(d.farm_count.iloc[0],1);self.assertEqual(d.product_count.iloc[0],1);self.assertEqual(d.observed_days.iloc[0],9)
 def test_04_partial_month_year_table_plot_csv_equal(self):
  params=dict(business_id='1',product_id='1',date_from='2021-12-20',date_to='2022-01-05')
  daily,_=calculate(self.store,'daily',**params)
  with TestClient(create_app()) as c:
   for name in ['monthly','yearly']:
    table=c.get('/web-api/table/period67_'+name,params=params).json();plot=c.get('/web-api/period/plot/period67_'+name,params=params).json();raw=c.get('/web-api/download/period67_'+name,params=params)
    rows=list(csv.DictReader(io.StringIO(raw.content.decode('utf-8-sig'))));self.assertEqual(sum(int(r['observed_days']) for r in rows),17);self.assertEqual(len(rows),2)
    self.assertAlmostEqual(sum(float(r['demand_kg']) for r in rows),daily.demand_kg.sum());self.assertEqual([r['demand_kg'] for r in rows],[r['demand_kg'] for r in table['rows']]);self.assertAlmostEqual(sum(p['values']['demand_kg'] for p in plot['points']),daily.demand_kg.sum())
 def test_05_selected_statistics_match_daily_and_metric_units(self):
  d,_=calculate(self.store,'daily',product_id='1',date_from='2026-11-01',date_to='2026-11-21');s,_=calculate(self.store,'statistics',product_id='1',date_from='2026-11-01',date_to='2026-11-21');self.assertAlmostEqual(s.mean_kg.iloc[0],d.demand_kg.mean());self.assertAlmostEqual(s.std_kg.iloc[0],d.demand_kg.std(ddof=1))
  with TestClient(create_app()) as c:
   for metric,unit in [('variance_kg2','kg²'),('cv_percent','%'),('days','일')]:self.assertEqual(c.get('/web-api/period/plot/period67_statistics',params=dict(product_id='1',metric=metric)).json()['y_label'],unit)
 def test_06_period_correlation_and_prior_ma(self):
  with TestClient(create_app()) as c:
   p=dict(product_id='1',business_id='1',other_product_id='2',date_from='2026-11-01',date_to='2026-11-07');t=c.get('/web-api/table/period67_correlation',params=p).json();g=c.get('/web-api/period/plot/period67_correlation',params=p).json();self.assertEqual(t['total'],7);self.assertEqual(g['stats']['sample_count'],7);self.assertAlmostEqual(float(t['rows'][0]['pearson_r']),g['stats']['pearson_r'])
   p['date_to']=p['date_from'];t=c.get('/web-api/table/period67_correlation',params=p).json();self.assertIsNone(t['rows'][0]['pearson_r'])
   m=c.get('/web-api/table/period67_moving',params=dict(product_id='1',date_from='2021-11-29',date_to='2021-11-29')).json()['rows'][0];self.assertAlmostEqual(float(m['ma7_kg']),215.74285714285716);self.assertIsNone(m['ma30_kg'])
 def test_07_farm_period_isolated_events_consumption(self):
  d,_=calculate(self.store,'farms',business_id='1',farm_id='1',product_id='1',date_from='2026-11-01',date_to='2026-11-21');r=d.iloc[0];self.assertEqual(r.observed_days,21);self.assertEqual(r.consumption_days,21)
  o,c=__import__('feedforecast.web_period',fromlist=['transactions']).transactions(self.store,'V4');o=o[(o.farm_id=='1')&(o.product_id=='1')&o.date.between('2026-11-01','2026-11-21')];self.assertAlmostEqual(r.order_total_kg,o.demand_kg.sum());self.assertEqual(r.order_days,o.date.nunique())
  short,_=calculate(self.store,'farms',farm_id='1',product_id='1',date_from='2026-11-01',date_to='2026-11-01');self.assertTrue(__import__('pandas').isna(short.interval_mean.iloc[0]));self.assertTrue(__import__('pandas').isna(short.interval_std.iloc[0]))
 def test_08_importance_graph_uses_same_filtered_saved_rows(self):
  with TestClient(create_app()) as c:
   p=dict(model='RF-A',business_id='1',product_id='1');t=c.get('/web-api/table/research55_053',params={**p,'page_size':100}).json();g=c.get('/web-api/research/plot/research55_053',params=p).json();self.assertEqual(len(g['series']),1);self.assertEqual(g['series'][0]['label'],'RF-A')
   expected={r['feature']:float(r['importance']) for r in t['rows']};self.assertEqual({r['x']:r['values']['s0'] for r in g['points']},expected)
 def test_09_names_preserve_original_identifiers(self):
  with TestClient(create_app()) as c:
   r=c.get('/web-api/table/period67_daily',params=dict(product_id='1',date_from='2026-11-21',date_to='2026-11-21')).json()['rows'][0];self.assertEqual(r['product_id'],'1');self.assertEqual(r['business_id'],'1');self.assertEqual(r['product_name'],'육성기용 볏짚');self.assertIn('유통업체',r['business_name'])
   v=c.get('/web-api/table/period67_overview',params=dict(version='V2',farm_id='F001',product_id='P001',date_from='2018-01-01',date_to='2018-01-02')).json()['rows'][0];self.assertEqual(v['business_id'],'B001')
 def test_10_zero_cv_null_consumption_and_same_day_events(self):
  calendar=pd.DataFrame({'business_id':['1']*3,'product_id':['1']*3,'date':pd.date_range('2026-11-01',periods=3),'demand_kg':[0.,0.,0.]})
  with patch('feedforecast.web_period.daily_source',return_value=(calendar,'fixture')):
   d,_=calculate(self.store,'statistics',product_id='1');self.assertEqual(d.std_kg.iloc[0],0);self.assertTrue(pd.isna(d.cv_percent.iloc[0]));self.assertEqual(d.days.iloc[0],3)
   missing=calendar.copy();missing['demand_kg']=float('nan')
   with patch('feedforecast.web_period.daily_source',return_value=(missing,'fixture')):
    missing_stats,_=calculate(self.store,'statistics',product_id='1');self.assertTrue(pd.isna(missing_stats.total_kg.iloc[0]));self.assertEqual(missing_stats.days.iloc[0],0)
   orders=pd.DataFrame({'business_id':['1']*3,'farm_id':['1']*3,'product_id':['1']*3,'date':pd.to_datetime(['2026-11-01','2026-11-01','2026-11-03']),'demand_kg':[2.,3.,4.]});consumption=pd.DataFrame({'business_id':['1'],'farm_id':['1'],'product_id':['1'],'date':pd.to_datetime(['2026-11-01']),'consumed_kg':[float('nan')]})
   with patch('feedforecast.web_period.transactions',return_value=(orders,consumption)):
    d,_=calculate(self.store,'farms',farm_id='1',product_id='1');r=d.iloc[0];self.assertEqual(r.order_days,2);self.assertEqual(r.interval_mean,2);self.assertEqual(r.order_total_kg,9);self.assertEqual(r.consumption_days,0);self.assertTrue(pd.isna(r.consumption_total_kg));self.assertTrue(pd.isna(r.interval_std))
if __name__=='__main__':unittest.main()
