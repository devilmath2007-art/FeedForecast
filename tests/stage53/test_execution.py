import csv,json,tempfile,threading,time,unittest,shutil
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import pandas as pd
from fastapi.testclient import TestClient
from api.main import create_app
from api.web_execution_routes import RunRequest
from feedforecast import Settings,AnalysisResult,Status
from feedforecast.web_jobs import WebJobs,atomic
from feedforecast.web_result_store import WebResultStore,WebDataError
ROOT=Path(__file__).resolve().parents[2]

class ContractTests(unittest.TestCase):
    def test_schema(self):
        for q in [dict(operations=['train']),dict(operations=['forecast','forecast']),dict(operations=['forecast'],business_id=1),dict(operations=['forecast'],forecast_base_date='x'),dict(operations=['forecast'],date_from='2026-01-01'),dict(operations=['statistics'],date_from='2026-02-01',date_to='2026-01-01')]:
            with self.assertRaises(ValueError):RunRequest(**q)
        self.assertEqual(RunRequest(operations=['statistics'],product_id='9007199254740993').product_id,'9007199254740993')
    def test_get_no_execution(self):
        with patch('feedforecast.AnalysisService.forecast_demand',side_effect=AssertionError('GET must not predict')),patch('feedforecast.AnalysisService.train_candidate',side_effect=AssertionError('no train')),TestClient(create_app()) as c:
            for path in ['/','/web-api/execution/options','/web-api/execution/runs','/web-api/forecast/view?horizon=1','/web-api/forecast/view?horizon=7']:
                self.assertEqual(c.get(path).status_code,200,path)
            self.assertEqual(c.get('/web-api/forecast/view?horizon=2').status_code,422)
    def test_scope_and_horizon(self):
        with TestClient(create_app()) as c:
            one=c.get('/web-api/forecast/view?horizon=1&farm_id=1&product_id=1').json();seven=c.get('/web-api/forecast/view?horizon=7&farm_id=1&product_id=1').json()
            self.assertEqual(len(one['daily']),1);self.assertEqual(len(seven['daily']),7);self.assertEqual(one['total_kg'],seven['next_day_kg']);self.assertTrue(seven['query_scope']['is_partial'])
            self.assertEqual(c.get('/web-api/forecast/view?farm_id=11&product_id=1').status_code,404)
    def test_origin_protection(self):
        with TestClient(create_app()) as c:self.assertEqual(c.post('/web-api/execution/runs',headers={'Origin':'https://invalid.example'},json={'operations':['forecast']}).status_code,403)
    def test_submission_http_accepted(self):
        with patch.object(WebJobs,'submit',return_value={'state':'QUEUED','run_id':'b'*32}) as submit,TestClient(create_app()) as c:
            response=c.post('/web-api/execution/runs',json={'operations':['forecast'],'product_id':'9007199254740993'})
            self.assertEqual(response.status_code,202);self.assertEqual(submit.call_args.args[0]['product_id'],'9007199254740993')
    def test_openapi_unchanged(self):
        expected=json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
        with TestClient(create_app()) as c:self.assertEqual(c.get('/openapi.json').json(),expected)
    def test_future_observations_do_not_change_model_inputs(self):
        import numpy as np
        from api.dependencies import Resources
        from feedforecast.data_validation import validate
        from feedforecast import _legacy
        r=Resources()
        try:
            n=validate(r.bundle(),r.settings);e=_legacy.operational();base,start,_=e.choose_origin(n)
            a=e.prepare(n,base,start);features=_legacy.base_features()(a,[len(a['dates'])-1])
            mutated=dict(n)
            for name,key in [('events','ordered_qty_kg'),('consumption','consumed_kg')]:
                future=n[name].iloc[:270].copy();future['date']=base+pd.Timedelta(days=1);future[key]=999999999.
                mutated[name]=pd.concat([n[name],future],ignore_index=True)
            b=e.prepare(mutated,base,start)
            np.testing.assert_array_equal(a['demand'],b['demand']);np.testing.assert_array_equal(a['consumption'],b['consumption']);np.testing.assert_array_equal(features,_legacy.base_features()(b,[len(b['dates'])-1]))
        finally:r.close()
    def test_changed_uncertified_input_rejected(self):
        from api.dependencies import Resources
        with tempfile.TemporaryDirectory(dir=ROOT/'data/processed_v4/web_stage_53') as tmp:
            folder=Path(tmp)
            for p in (ROOT/'data/oracle_v4').glob('*.csv'):shutil.copy2(p,folder/p.name)
            with (folder/'products.csv').open('ab') as f:f.write(b'\n')
            r=Resources(Settings(data_dir=folder))
            try:
                with self.assertRaises(Exception) as caught:r.bundle()
                self.assertEqual(caught.exception.code,'COMPLETENESS_UNKNOWN')
            finally:r.close()

class JobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'data/processed_v4/web_stage_53');self.root=Path(self.tmp.name);self.store=WebResultStore(ROOT)
        service=SimpleNamespace(forecast_demand=lambda *a,**kw:self.result())
        self.resources=SimpleNamespace(settings=Settings(),lock=threading.RLock(),bundle=lambda:object(),service=service,require=lambda x:x)
        self.jobs=WebJobs(self.resources,self.store,self.root);self.store.job_lookup=self.jobs.registered
        self.jobs.check=lambda base:dict(forecast_base_date='2026-11-21',source_hashes={},model_version='test',data_id='test',data_version='V4',checked_at='test')
        self.jobs.signatures=lambda:{};self.jobs.validate_scope=lambda b,s:None
    def tearDown(self):self.jobs.close();self.tmp.cleanup()
    def result(self):
        f=pd.DataFrame([dict(business_id=1,product_id=1,farm_id=k,forecast_base_date='2026-11-21',forecast_date='2026-11-22',predicted_kg=1.125) for k in [1,2]])
        p=f.groupby(['business_id','product_id','forecast_base_date','forecast_date'],as_index=False).predicted_kg.sum()
        w=pd.DataFrame([dict(business_id=1,product_id=1,predicted_weekly_kg=2.25,forecast_from='2026-11-22',forecast_to='2026-11-28')])
        return AnalysisResult(Status.OK,'forecast_demand',data=dict(farm=f,product=p,weekly=w),model_version='test',forecast_base_date='2026-11-21')
    def wait(self,id):
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            r=self.jobs.info(id)
            if r['state'] not in ['RUNNING','QUEUED']:return r
            time.sleep(.02)
        self.fail('job timeout')
    def request(self,**kw):return {'operations':['forecast'],**kw}
    def test_duplicate_and_live_elapsed(self):
        ready=threading.Event();release=threading.Event()
        def blocked(*args,**kw):ready.set();release.wait(3);return self.result()
        self.resources.service.forecast_demand=blocked
        r=self.jobs.submit(self.request());self.assertTrue(ready.wait(2))
        try:
            with self.assertRaises(WebDataError):self.jobs.submit(self.request())
            self.assertGreater(self.jobs.info(r['run_id'])['elapsed_seconds'],0)
        finally:release.set()
        self.assertEqual(self.wait(r['run_id'])['state'],'COMPLETED')
    def test_partial_sums_and_immutable(self):
        a=self.wait(self.jobs.submit(self.request())['run_id']);before=(self.root/a['run_id']/'job.json').read_bytes()
        b=self.wait(self.jobs.submit(self.request(farm_id='1'))['run_id']);self.assertTrue(b['scope']['is_partial']);self.assertEqual(before,(self.root/a['run_id']/'job.json').read_bytes())
        t=next(t for t in b['tables'] if t['id'].endswith('_product'));d=self.store.table(t['id']);self.assertEqual(d['rows'][0]['predicted_kg'],'1.125')
        self.assertFalse((self.root/'latest.json').exists())
    def test_error_preserves_previous(self):
        good=self.wait(self.jobs.submit(self.request())['run_id']);raw=(self.root/good['run_id']/'job.json').read_bytes()
        self.resources.service.forecast_demand=lambda *a,**kw:(_ for _ in ()).throw(ValueError('시험 오류'))
        bad=self.wait(self.jobs.submit(self.request())['run_id']);self.assertEqual(bad['state'],'FAILED');self.assertEqual(bad['tables'],[]);self.assertEqual(raw,(self.root/good['run_id']/'job.json').read_bytes())
    def test_integrity(self):
        good=self.wait(self.jobs.submit(self.request())['run_id']);t=good['tables'][0];p=ROOT/t['path'];p.write_text('tampered',encoding='utf-8')
        with self.assertRaises(WebDataError):self.jobs.registered(t['id'])
    def test_reopen_and_moved_root(self):
        good=self.wait(self.jobs.submit(self.request())['run_id']);self.jobs.close();new=WebJobs(self.resources,self.store,self.root)
        try:self.assertEqual(new.info(good['run_id'])['state'],'COMPLETED');self.assertTrue(new.registered(good['tables'][0]['id'])['path'].startswith('data/'))
        finally:new.close()
    def test_project_move_blocks_original_path(self):
        good=self.wait(self.jobs.submit(self.request())['run_id'])
        with tempfile.TemporaryDirectory() as tmp:
            moved=Path(tmp);relative=self.root.relative_to(ROOT);shutil.copytree(self.root,moved/relative)
            newstore=WebResultStore(moved);new=WebJobs(self.resources,newstore,moved/relative)
            original_read=Path.read_bytes
            def safe_read(p):
                self.assertTrue(p.resolve().is_relative_to(moved),'원본 접근 금지');return original_read(p)
            try:
                with patch.object(Path,'read_bytes',safe_read):
                    t=new.registered(good['tables'][0]['id']);self.assertTrue(newstore.local(t['path']).is_relative_to(moved))
            finally:new.close()
    def test_interrupted_recovery(self):
        id='a'*32;p=self.root/id;p.mkdir();atomic(p/'job.json',dict(run_id=id,state='RUNNING',created_at='x',elapsed_seconds=1,scope={},tables=[]))
        new=WebJobs(self.resources,self.store,self.root)
        try:self.assertEqual(new.info(id)['state'],'FAILED')
        finally:new.close()
    def test_path_rejected(self):
        for id in ['../x','C:\\temp','a'*33]:
            with self.assertRaises(WebDataError):self.jobs.folder(id)
    def test_inrun_data_change(self):
        self.jobs.signatures=lambda:{'changed':'hash'};r=self.wait(self.jobs.submit(self.request())['run_id']);self.assertEqual(r['state'],'FAILED');self.assertEqual(r['tables'],[])

if __name__=='__main__':unittest.main()
