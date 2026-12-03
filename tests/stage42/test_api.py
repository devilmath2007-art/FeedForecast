"""42단계 기본 API/오류/JSON 시험. 운영 자료 오류는 대역으로만 만든다."""
import json,sys,unittest,subprocess,pkgutil,importlib
from pathlib import Path
from datetime import date,datetime
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisResult,Status

def evaluation_body(zero=False):
    return {'predictions':[dict(business_id=1,product_id=1,origin_date='2020-01-01',forecast_date=f'2020-01-{i+1:02}',horizon_day=i,predicted_kg=float(i+1)) for i in range(1,8)],'actuals':[dict(business_id=1,product_id=1,origin_date='2020-01-01',forecast_date=f'2020-01-{i+1:02}',horizon_day=i,actual_kg=0. if zero else float(i)) for i in range(1,8)],'actual_complete_through':'2020-01-08','actual_confirmed':True}

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(create_app(),raise_server_exceptions=False);cls.client.__enter__();cls.r=cls.client.app.state.resources
    @classmethod
    def tearDownClass(cls):cls.client.__exit__(None,None,None)
    def post(self,body,path='/api/v1/forecast/demand'):return self.client.post(path,json=body)
    def test_01_health_light(self):
        with patch.object(self.r,'bundle',side_effect=AssertionError('health must not load')):self.assertEqual(self.client.get('/health').status_code,200)
    def test_02_openapi(self):
        d=self.client.get('/openapi.json').json();self.assertEqual(d['info']['title'],'FeedForecast AI Analysis API');self.assertEqual(len(d['paths']),10);self.assertNotIn('train',json.dumps(list(d['paths'])))
    def test_03_docs(self):self.assertEqual(self.client.get('/docs').status_code,200)
    def test_04_redoc(self):self.assertEqual(self.client.get('/redoc').status_code,200)
    def test_05_data_status(self):
        d=self.client.get('/api/v1/data/status').json();self.assertEqual(d['forecast_base_date'],'2026-11-21');self.assertEqual(d['data']['product_count'],27)
    def test_06_model(self):self.assertEqual(self.client.get('/api/v1/models/current').json()['data']['model_count'],54)
    def test_07_status(self):self.assertTrue(self.client.get('/api/v1/status').json()['data']['ready'])
    def test_08_missing_body(self):self.assertEqual(self.client.post('/api/v1/forecast/demand').status_code,422)
    def test_09_bad_date(self):self.assertEqual(self.post({'forecast_base_date':'bad'}).status_code,422)
    def test_10_unsupported_period(self):self.assertEqual(self.post({'horizon_days':8}).status_code,422)
    def test_11_bool_period(self):self.assertEqual(self.post({'horizon_days':True}).status_code,422)
    def test_12_bad_id_type(self):self.assertEqual(self.post({'business_id':'1'}).status_code,422)
    def test_13_unknown_business(self):self.assertEqual(self.post({'business_id':999999}).status_code,404)
    def test_14_unknown_product(self):self.assertEqual(self.post({'product_id':999999}).status_code,404)
    def test_15_tenant_mismatch(self):self.assertEqual(self.post({'business_id':2,'product_id':1}).status_code,400)
    def test_16_equal_training_date(self):self.assertEqual(self.post({'forecast_base_date':'2026-11-20'}).status_code,409)
    def test_17_earlier_training_date(self):self.assertEqual(self.post({'forecast_base_date':'2026-11-19'}).status_code,409)
    def test_18_future_incomplete(self):self.assertEqual(self.post({'forecast_base_date':'2026-11-22'}).status_code,409)
    def test_19_unknown_path_input(self):self.assertEqual(self.post({'model_path':'C:/not/trusted.joblib'}).status_code,422)
    def test_20_bad_scenario(self):self.assertEqual(self.post({'scenarios':['MADE_UP']}).status_code,422)
    def test_21_evaluation(self):
        d=self.post(evaluation_body(),'/api/v1/evaluation/forecast').json();self.assertEqual(d['status'],'OK');self.assertEqual(d['data']['overall'][0]['MAE'],1.)
    def test_22_wape_undefined(self):
        d=self.post(evaluation_body(True),'/api/v1/evaluation/forecast').json();self.assertIsNone(d['data']['overall'][0]['WAPE']);self.assertTrue(d['warnings'])
    def test_23_unconfirmed(self):
        b=evaluation_body();b['actual_confirmed']=False;self.assertEqual(self.post(b,'/api/v1/evaluation/forecast').status_code,503)
    def test_24_evaluation_keys(self):
        b=evaluation_body();b['actuals'][0]['business_id']=2;self.assertEqual(self.post(b,'/api/v1/evaluation/forecast').status_code,400)
    def test_25_json_types(self):
        import pandas as pd,numpy as np
        r=AnalysisResult(Status.OK,'json',data={'df':pd.DataFrame({'x':[np.nan]}),'date':date(2020,1,1),'datetime':datetime(2020,1,1),'timestamp':pd.Timestamp('2020-01-01'),'int':np.int64(3),'float':np.float64(3.125),'bool':np.bool_(True),'nat':pd.NaT,'inf':np.inf,'none':None})
        d=r.to_dict();json.dumps(d,allow_nan=False);self.assertIsNone(d['data']['inf']);self.assertEqual(d['data']['float'],3.125)
    def test_26_missing_data_no_path(self):
        with patch.object(self.r,'bundle',side_effect=FileNotFoundError('C:\\secret\\connection.txt')):
            d=self.post({});self.assertEqual(d.status_code,503);self.assertNotIn('secret',d.text);self.assertNotIn('Traceback',d.text)
    def test_27_unavailable_model(self):
        failure=AnalysisResult(Status.MODEL_UNAVAILABLE,'forecast_demand',error={'code':'MODEL_NOT_FOUND','message':'C:\\secret\\model.joblib'})
        with patch.object(self.r.service,'forecast_demand',return_value=failure):
            d=self.post({});self.assertEqual(d.status_code,503);self.assertNotIn('secret',d.text)
    def test_28_internal_error(self):
        with patch.object(self.r,'bundle',side_effect=RuntimeError('C:\\secret\\internal')):
            d=self.post({});self.assertEqual(d.status_code,500);self.assertNotIn('secret',d.text)
    def test_29_unknown_endpoint(self):self.assertEqual(self.client.get('/not-an-api').status_code,404)
    def test_30_no_training_route(self):self.assertEqual(self.client.post('/api/v1/models/train',json={}).status_code,404)
    def test_31_evaluation_missing(self):self.assertEqual(self.post({},'/api/v1/evaluation/forecast').status_code,422)
    def test_32_changed_input_reloads_or_fails(self):
        with patch('api.dependencies.hashlib.sha256') as h,patch('api.dependencies.load_csv',side_effect=FileNotFoundError('missing')):
            h.return_value.hexdigest.return_value='DIFFERENT'
            d=self.client.get('/api/v1/data/status');self.assertEqual(d.status_code,503)
    def test_33_no_cors(self):self.assertNotIn('access-control-allow-origin',self.client.get('/health',headers={'Origin':'http://example.com'}).headers)
    def test_34_import_no_server(self):
        code="import pkgutil,importlib,api;from unittest.mock import patch;from pathlib import Path\nwith patch('uvicorn.run',side_effect=AssertionError('server')),patch.object(Path,'mkdir',side_effect=AssertionError('write')):\n import run_api\n for m in pkgutil.walk_packages(api.__path__,api.__name__+'.'):importlib.import_module(m.name)\nfrom api.main import app\nassert not hasattr(app.state,'resources')"
        p=subprocess.run([sys.executable,'-B','-c',code],cwd=Path(__file__).resolve().parents[2],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
    def test_35_expiry_scope_without_business_column(self):
        import pandas as pd
        from api.dependencies import projection_view
        from api.schemas import AnalysisRequest
        common=pd.DataFrame({'business_id':[1,2],'product_id':[1,2]})
        data={'available':common.assign(book_stock_kg=[1.,2.],available_stock_kg=[1.,2.]),'expected_receipts':common.assign(overdue=[False,False],remaining_kg=[1.,2.]),'pending_shipments':common.assign(remaining_kg=[1.,2.]),'daily':common,'expiry':pd.DataFrame({'product_id':[1,2]}),'lot_balance':common,'shipping_conversion':common}
        result=projection_view(data,AnalysisRequest(business_id=1))
        self.assertEqual(result['expiry'].product_id.tolist(),[1])

if __name__=='__main__':unittest.main(verbosity=2)
