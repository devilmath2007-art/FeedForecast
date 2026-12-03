import copy,unittest
import pandas as pd
from feedforecast.data_versions import validate_closure,identifier
class ClosureTests(unittest.TestCase):
 def test_valid_and_unknown_duplicate_tenant_dates(self):
  frames={'farms':pd.DataFrame([{'farm_id':1,'business_id':1}]),'products':pd.DataFrame([{'product_id':1,'business_id':1},{'product_id':2,'business_id':2}])}
  good={'coverage':{k:{'complete_from':'2026-11-21','complete_through':'2026-11-23','incomplete_dates':[]} for k in ['orders','consumption']}}
  validate_closure(good,frames)
  cases=[{'by_business':[{'business_id':'999'}]},{'by_farm_product':[{'farm_id':'1','product_id':'2'}]},{'by_business':[{'business_id':'1'},{'business_id':'1'}]},{'complete_through':'2099-01-01'},{'incomplete_dates':['bad']},{'complete_through':None},{'unknown':1}]
  for value in cases:
   bad=copy.deepcopy(good);bad['coverage']['orders'].update(value)
   with self.subTest(value=value),self.assertRaises(Exception):validate_closure(bad,frames)
 def test_version_path_is_single_identifier(self):
  self.assertEqual(identifier('trial_01'),'trial_01')
  for value in ['../bad','C:/bad','a/b','.',None,'']:
   with self.subTest(value=value),self.assertRaises(Exception):identifier(value)

 def test_existing_quantity_null_zero_and_daily_duplicate_boundary(self):
  from feedforecast import Settings
  from feedforecast.data_loader import from_frames
  from feedforecast.data_validation import validate
  frames={
   'farms':[{'farm_id':'1','business_id':'1'}],
   'products':[{'product_id':'1','business_id':'1','product_code':'P001-G','product_name':'test','feeding_stage':'GROWING'}],
   'orders':[{'order_id':'1','farm_id':'1','ordered_at':'2026-11-22','order_status':'CONFIRMED','data_source':'SIMULATED'}],
   'order_items':[{'order_item_id':'1','order_id':'1','product_id':'1','ordered_qty_kg':'1.00'}],
   'farm_daily_consumptions':[{'farm_id':'1','product_id':'1','usage_date':'2026-11-22','consumed_kg':'0.00','data_source':'SIMULATED'}]}
  policy={'data_policy':{'order_sources':['SIMULATED'],'consumption_sources':['SIMULATED']}}
  valid=validate(from_frames(frames,policy),Settings())
  self.assertEqual(valid['consumption'].consumed_kg.iloc[0],0)
  duplicate=copy.deepcopy(frames);duplicate['farm_daily_consumptions']*=2
  with self.assertRaises(Exception):validate(from_frames(duplicate,policy),Settings())
  missing=copy.deepcopy(frames);missing['farm_daily_consumptions'][0]['consumed_kg']=None
  with self.assertRaises(Exception):validate(from_frames(missing,policy),Settings())
  zero_order=copy.deepcopy(frames);zero_order['order_items'][0]['ordered_qty_kg']='0.00'
  with self.assertRaises(Exception):validate(from_frames(zero_order,policy),Settings())
