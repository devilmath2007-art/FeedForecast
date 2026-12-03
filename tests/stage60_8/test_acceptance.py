"""Isolated real input snapshots and existing model; never edits operational input."""
import copy,csv,hashlib,json,shutil,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from feedforecast import Settings,AnalysisService
from feedforecast.data_loader import load_csv,schema,load_saved_forecast
from feedforecast.data_versions import approve,activate,selected,digest
from feedforecast.web_freshness import data_signatures,compare
from feedforecast.web_result_store import WebResultStore
from feedforecast.web_jobs import WebJobs
from api.dependencies import Resources
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'data/processed_v4/data_acceptance_stage_60_8'

class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='t68 test ',dir=ROOT)
        cls.root=Path(cls.tmp.name);cls.settings=Settings(project_root=cls.root)
        for rel in ['data/oracle_v4','data/operational_models_v4_39_1','web']:
            shutil.copytree(ROOT/rel,cls.root/rel)
        for rel in ['etl/oracle_v3_schema.json','data/oracle_v3/reports/date_checks.csv','data/original/farm_monthly_herd.csv']:
            p=cls.root/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,p)
        from pathlib import PureWindowsPath
        pointer=Path('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json')
        m=json.loads((ROOT/pointer).read_text(encoding='utf-8'))
        target=cls.root/pointer;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/pointer,target)
        run=pointer.parent/'runs'/m['version']/m['forecast_base_date']/PureWindowsPath(m['archive_directory']).name
        shutil.copytree(ROOT/run,cls.root/run)
        cls.parent=load_csv(cls.settings);cls.before=data_signatures(cls.settings,cls.root)
        cls.candidate=cls.root/'incoming trial';shutil.copytree(cls.settings.data_dir,cls.candidate,ignore=shutil.ignore_patterns('reports'))
        cls.meta={k:copy.deepcopy(cls.parent.metadata[k]) for k in ['coverage','data_policy']}
        cls.base='2026-11-23'
        for value in cls.meta['coverage'].values():value['complete_through']=cls.base
        c=cls.parent.frames['farm_daily_consumptions'];last=c[c.usage_date==c.usage_date.max()].copy();next_id=int(c.consumption_id.max())+1
        cols=list(schema(cls.settings)['farm_daily_consumptions']['columns'])
        with (cls.candidate/'farm_daily_consumptions.csv').open('a',encoding='utf-8',newline='') as f:
            w=csv.writer(f)
            for day in ['2026-11-22','2026-11-23']:
                for row in last.to_dict('records'):
                    w.writerow([str(next_id) if col=='consumption_id' else day if col=='usage_date' else '' if pd.isna(row[col]) else row[col] for col in cols]);next_id+=1
        order_id=int(cls.parent.frames['orders'].order_id.max())+1;item_id=int(cls.parent.frames['order_items'].order_item_id.max())+1
        with (cls.candidate/'orders.csv').open('a',encoding='utf-8',newline='') as f:csv.writer(f).writerow([str(order_id),'1','2026-11-22','2026-11-24','CONFIRMED','SIMULATED','',''])
        with (cls.candidate/'order_items.csv').open('a',encoding='utf-8',newline='') as f:csv.writer(f).writerow([str(item_id),str(order_id),'1','123.45'])
        cls.new_order_id=order_id
    @classmethod
    def tearDownClass(cls):
        assert cls.root.resolve().parent==ROOT.resolve() and cls.root.name.startswith('t68 test ')
        cls.tmp.cleanup()
    def reject(self,mutate,table=None,metadata=None):
        p=self.candidate/(table+'.csv') if table else None;raw=p.read_bytes() if p else None
        try:
            if p:mutate(p)
            with self.assertRaises(Exception):approve(self.settings,self.candidate,metadata or self.meta,version='reject_'+__import__('uuid').uuid4().hex,reviewer='isolated test',evidence='synthetic closed day attestation')
            self.assertFalse((self.root/'data/approved_versions/active.json').exists())
        finally:
            if p:p.write_bytes(raw)
    def test_01_reject_schema_id_owner_null_duplicate_and_gaps(self):
        cases=[
          ('schema','orders',lambda p:p.write_text(p.read_text(encoding='utf-8-sig').replace('order_id,','wrong_id,',1),encoding='utf-8')),
          ('duplicate_id','order_items',lambda p:p.write_text(p.read_text(encoding='utf-8-sig')+p.read_text(encoding='utf-8-sig').splitlines()[-1]+'\n',encoding='utf-8')),
          ('null_quantity','order_items',lambda p:p.write_text(p.read_text(encoding='utf-8-sig').replace(',123.45',','),encoding='utf-8')),
          ('wrong_owner','order_items',lambda p:p.write_text(p.read_text(encoding='utf-8-sig').replace(',1,123.45',',10,123.45'),encoding='utf-8')),
          ('unknown_id','order_items',lambda p:p.write_text(p.read_text(encoding='utf-8-sig').replace(',1,123.45',',9999,123.45'),encoding='utf-8')),
          ('old_row_edit','products',lambda p:p.write_bytes(p.read_bytes().replace('P001-G'.encode(),b'P001-X',1))),
          ('consumption_gap','farm_daily_consumptions',lambda p:p.write_text('\n'.join(p.read_text(encoding='utf-8-sig').splitlines()[:-1])+'\n',encoding='utf-8')),
          ('negative','order_items',lambda p:p.write_text(p.read_text(encoding='utf-8-sig').replace(',123.45',',-123.45'),encoding='utf-8')),
        ]
        for name,t,fn in cases:
            with self.subTest(case=name):self.reject(fn,t)
        bad=copy.deepcopy(self.meta);bad['coverage']['orders']['complete_through']='2026-11-20';self.reject(None,metadata=bad)
        bad=copy.deepcopy(self.meta);bad['coverage']['orders']['incomplete_dates']=['2026-11-22'];self.reject(None,metadata=bad)
    def test_02_approval_activation_actual_prediction_storage_reload(self):
        from feedforecast.outputs import export_result
        original_open=Path.open
        def guarded_open(path,*args,**kwargs):
            resolved=path.resolve()
            if resolved.is_relative_to(ROOT/'data') and not resolved.is_relative_to(OUT):raise AssertionError('original project data access blocked: '+str(path))
            return original_open(path,*args,**kwargs)
        with patch.object(Path,'open',guarded_open),patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('NO TRAINING')) as train:
            # Unapproved candidate fails the existing certification boundary.
            with self.assertRaises(Exception):load_csv(self.settings,directory=self.candidate)
            r=Resources(self.settings);store=WebResultStore(self.root);jobs=WebJobs(r,store,self.root/'data/processed_v4/web_runs_stage_53');store.job_lookup=jobs.registered
            try:
                from fastapi.testclient import TestClient
                from api.main import create_app
                with TestClient(create_app(self.settings)) as client:
                    legacy_before=client.get('/web-api/forecast/view').json()
                    self.assertNotIn('error',legacy_before)
                old=r.bundle();old_check=jobs.check();self.assertEqual(old_check['supported_base_to'],'2026-11-21')
                info=approve(self.settings,self.candidate,self.meta,version='trial_v4_next',reviewer='isolated test reviewer',evidence='TEST ONLY: all farm/product consumption observed; orders closed including zero-order dates')
                self.assertEqual(info['common_complete_through'],self.base)
                self.assertIsNone(selected(self.settings));self.assertEqual(r.bundle().data_id,old.data_id)
                self.assertEqual(compare({'source_hashes':self.before,'model_version':info['model_version'],'scope':{'is_partial':False}},{'source_hashes':data_signatures(self.settings,self.root),'model_version':info['model_version']})['state'],'SAME')
                activate(self.settings,'trial_v4_next',reviewer='isolated test reviewer')
                b=r.bundle();check=jobs.check();self.assertEqual(check['supported_base_to'],self.base);self.assertEqual(check['forecast_base_date'],self.base);self.assertLess(check['training_to'],self.base);self.assertEqual(check['input_version'],'trial_v4_next')
                changed=compare({'source_hashes':self.before,'model_version':info['model_version'],'scope':{'is_partial':False}},{'source_hashes':data_signatures(self.settings,self.root),'model_version':info['model_version']});self.assertEqual(changed['state'],'CHANGED')
                with self.assertRaises(Exception):jobs.check('2026-11-24')
                with self.assertRaises(Exception):jobs.check(check['training_to'])
                start=time.perf_counter();submitted=jobs.submit({'operations':['forecast'],'forecast_base_date':self.base})
                deadline=time.monotonic()+180
                while time.monotonic()<deadline:
                    done=jobs.info(submitted['run_id'])
                    if done['state'] not in ['QUEUED','RUNNING']:break
                    time.sleep(.1)
                self.assertEqual(done['state'],'COMPLETED',done.get('error'));self.assertEqual(done['input_version'],'trial_v4_next')
                product=next(t for t in done['tables'] if t['title']=='product');table=store.table(product['id'],page_size=200)
                self.assertEqual(table['total'],27*7)
                old_run=(jobs.root/done['run_id']/'job.json').read_bytes()
                export=(jobs.root/done['run_id']/'exports');manifest=next(export.rglob('forecast_manifest.json'))
                saved=load_saved_forecast(b,self.settings,directory=manifest.parent)
                self.assertEqual(saved.forecast_base_date,self.base);self.assertEqual(len(saved.data['farm']),270*7)
                self.assertEqual(saved.data['product'].forecast_date.min(),pd.Timestamp('2026-11-24'))
                pd.testing.assert_frame_equal(saved.data['product'][['predicted_kg']].reset_index(drop=True),pd.read_csv(store.local(product['path']))[['predicted_kg']],check_exact=False,rtol=1e-12)
                jobs.close();jobs=WebJobs(r,store,jobs.root);store.job_lookup=jobs.registered
                self.assertEqual(store.table(product['id'],page_size=200)['total'],189);self.assertEqual((jobs.root/done['run_id']/'job.json').read_bytes(),old_run)
                self.assertEqual(compare(done,{'source_hashes':data_signatures(self.settings,self.root),'model_version':info['model_version']})['state'],'SAME')
                partial=copy.deepcopy(done);partial['scope']={'is_partial':True,'farm_id':'1'};self.assertEqual(compare(partial,{'source_hashes':data_signatures(self.settings,self.root),'model_version':info['model_version']})['stored_scope'],'PARTIAL')
                with patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('GET must not predict')),TestClient(create_app(self.settings)) as client:
                    http_check=client.get('/web-api/execution/check');self.assertEqual(http_check.status_code,200)
                    self.assertEqual(http_check.json()['supported_base_to'],self.base)
                    http_view=client.get('/web-api/forecast/view',params={'run_id':done['run_id']});self.assertEqual(http_view.status_code,200)
                    self.assertEqual(http_view.json()['metadata']['input_version'],'trial_v4_next')
                    self.assertEqual(http_view.json()['forecast_from'],'2026-11-24')
                    fresh=client.get('/web-api/freshness',params={'kind':'forecast','run_id':done['run_id']});self.assertEqual(fresh.json()['state'],'SAME')
                    legacy_after=client.get('/web-api/forecast/view').json()
                    self.assertEqual(legacy_before['total_kg'],legacy_after['total_kg']);self.assertEqual(legacy_before['daily'],legacy_after['daily'])
                # Snapshot integrity is checked again on every resource access.
                path=self.root/'data/approved_versions/trial_v4_next/orders.csv';raw=path.read_bytes();path.write_bytes(raw+b'\n')
                with self.assertRaises(Exception):r.bundle()
                path.write_bytes(raw)
                self.assertFalse((jobs.root/'latest.json').exists());self.assertEqual(train.call_count,0)
                summary=dict(previous_base=old_check['supported_base_to'],extended_base=check['supported_base_to'],forecast_from=saved.forecast_start,forecast_to=saved.forecast_end,model_version=saved.model_version,training_to=saved.training_to,product_rows=189,farm_rows=len(saved.data['farm']),job_elapsed_seconds=done['elapsed_seconds'],test_elapsed_seconds=time.perf_counter()-start,run_id=done['run_id'],approval_without_activation='SAME',after_activation='CHANGED',saved_after_activation='SAME',automatic_training_calls=train.call_count,source_root_access_for_data=False)
                OUT.mkdir(exist_ok=True);(OUT/'integration_evidence.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
                shutil.copytree(manifest.parent,OUT/'test_saved_forecasts'/done['run_id']);shutil.copy2(jobs.root/done['run_id']/'job.json',OUT/'test_saved_forecasts'/done['run_id']/'web_job_evidence.json');shutil.copy2(self.root/'data/approved_versions/trial_v4_next/approval.json',OUT/'test_approval.json')
            finally:jobs.close();r.close()
