"""41단계 표준 unittest. 작은 거래 예제는 메모리에만 존재한다."""
import unittest,json,copy,time,tempfile,subprocess,sys,importlib,pkgutil,warnings
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import numpy as np
import pandas as pd
from feedforecast import Settings,AnalysisService,AnalysisResult,Status
from feedforecast import _legacy
from feedforecast.data_loader import from_frames,load_csv,load_saved_forecast,demand_identity,fingerprint,schema
from feedforecast.outputs import export_result

OBSERVED={'regressions':[],'timings':[]}
warnings.filterwarnings('ignore',message='Timestamp.dayofweek is deprecated.*')

def fixture():
    ns=_legacy.pure_definitions('inventory_stage40_tests.py',['fixture'],dict(json=json,np=np,pd=pd,a=SimpleNamespace(ROOT=Settings().project_root)))
    frames,pf,ff,m,meta=ns['fixture']();spec=schema()
    for t,d in frames.items():
        for col,r in spec[t]['columns'].items():
            if r.get('nn') and 'default' not in r and r['type'].startswith(('CHAR','VARCHAR')) and len(d):d[col]=d[col].astype(object).fillna('테스트')
    bundle=from_frames(frames,meta);result=AnalysisResult(Status.OK,'fixture_forecast',data_id=bundle.data_id,forecast_base_date=str(pd.Timestamp(pf.forecast_base_date.iloc[0]).date()),forecast_start=str(pd.Timestamp(pf.forecast_date.min()).date()),forecast_end=str(pd.Timestamp(pf.forecast_date.max()).date()),model_name=m['model_name'],model_version=m['version'],training_to=m['training_to'],data=dict(farm=ff,product=pf,weekly=pd.DataFrame()),policies={'demand_input_id':demand_identity(bundle)})
    result._runtime={'model_metadata':m};return bundle,result

def metric_frames():
    base=pd.Timestamp('2020-01-01');keys=pd.DataFrame(dict(business_id=[1]*7,product_id=[1]*7,origin_date=[base]*7,forecast_date=pd.date_range(base+pd.Timedelta(days=1),periods=7),horizon_day=range(1,8)))
    p=keys.assign(predicted_kg=[12.,18.,35.,35.,60.,60.,70.]);a=keys.assign(actual_kg=[10.,20.,30.,40.,50.,60.,70.]);return p,a

class ContractTests(unittest.TestCase):
    def setUp(self):self.service=AnalysisService();self.bundle,self.forecast=fixture()
    def test_01_normal_dataframe(self):self.assertTrue(self.service.validate_input_data(self.bundle,inventory=True).succeeded)
    def test_02_missing_column(self):
        f={k:v.copy() for k,v in self.bundle.frames.items()};f['products']=f['products'].drop(columns='product_id');self.assertEqual(self.service.validate_input_data(f,self.bundle.metadata).status,Status.INVALID_INPUT)
    def test_03_bad_date(self):
        f={k:v.copy() for k,v in self.bundle.frames.items()};f['orders']['ordered_at']=f['orders'].ordered_at.astype(object);f['orders'].loc[0,'ordered_at']='invalid';r=self.service.validate_input_data(f,self.bundle.metadata);self.assertEqual(r.error['code'],'INVALID_DATE')
    def test_04_duplicate(self):
        f={k:v.copy() for k,v in self.bundle.frames.items()};f['orders']=pd.concat([f['orders'],f['orders'].iloc[[0]]]);self.assertEqual(self.service.validate_input_data(f,self.bundle.metadata).status,Status.INVALID_INPUT)
    def test_05_unknown_completion(self):
        b=self.bundle.clone();b.metadata.pop('coverage');self.assertEqual(self.service.resolve_forecast_base_date(b).status,Status.DATA_INSUFFICIENT)
    def test_06_incomplete_day(self):
        b=self.bundle.clone();b.metadata['coverage']['orders']['incomplete_dates']=[self.forecast.forecast_base_date];r=self.service.resolve_forecast_base_date(b);self.assertEqual(r.forecast_base_date,'2032-02-27')
    def test_07_missing_consumption_not_zero(self):
        b=self.bundle.clone();b.frames['farm_daily_consumptions']=b.frames['farm_daily_consumptions'].iloc[:-1];self.assertEqual(self.service.resolve_forecast_base_date(b).forecast_base_date,'2032-02-27')
    def test_08_short_history(self):
        b=self.bundle.clone();begin=pd.Timestamp(self.forecast.forecast_base_date)-pd.Timedelta(days=9)
        for s in ['orders','consumption']:b.metadata['coverage'][s]['complete_from']=str(begin.date())
        self.assertEqual(self.service.resolve_forecast_base_date(b).status,Status.DATA_INSUFFICIENT)
    def test_09_records(self):
        records={k:v.to_dict('records') for k,v in self.bundle.frames.items()};self.assertTrue(self.service.validate_input_data(records,self.bundle.metadata,inventory=True).succeeded)
    def test_10_source_not_mutated(self):
        old=fingerprint(self.bundle.frames,self.bundle.metadata);r=self.service.project_inventory(self.bundle,forecast=self.forecast);self.assertTrue(r.succeeded,r.error);self.assertEqual(old,fingerprint(self.bundle.frames,self.bundle.metadata))
    def test_11_cross_tenant(self):
        b=self.bundle.clone();b.frames['products'].loc[0,'business_id']=2;self.assertEqual(self.service.validate_input_data(b).status,Status.INVALID_INPUT)
    def test_12_required_confirmed_timestamp(self):
        b=self.bundle.clone();b.frames['orders'].loc[0,'ordered_at']=pd.NaT;self.assertEqual(self.service.validate_input_data(b).status,Status.INVALID_INPUT)
    def test_13_integer_id(self):
        f={k:v.copy() for k,v in self.bundle.frames.items()};f['farms']['farm_id']=f['farms'].farm_id.astype(float);f['farms'].loc[0,'farm_id']=1.5;self.assertEqual(self.service.validate_input_data(f,self.bundle.metadata).status,Status.INVALID_INPUT)
    def test_14_latest_not_system_day(self):self.assertEqual(self.service.resolve_forecast_base_date(self.bundle).forecast_base_date,'2032-02-28')
    def test_15_model_date_equal_rejected(self):
        from feedforecast.date_manager import validate_model_dates
        with self.assertRaises(Exception):validate_model_dates({'training_from':'2032-01-01','training_to':'2032-02-28'},'2032-02-28')
    def test_16_training_window_strict(self):
        from feedforecast.data_validation import validate
        from feedforecast.date_manager import training_window
        base,cut,_,_=training_window(validate(self.bundle,Settings()));self.assertLess(cut,base)
    def test_17_future_movement_excluded(self):
        b=self.bundle.clone();row=b.frames['stock_movements'].iloc[[0]].copy();row['movement_id']=999;row['idempotency_key']='FUTURE';row['quantity_delta_kg']=999;row['occurred_at']=pd.Timestamp(self.forecast.forecast_base_date)+pd.Timedelta(days=1);b.frames['stock_movements']=pd.concat([b.frames['stock_movements'],row]);p=self.service.project_inventory(b,forecast=self.forecast);self.assertTrue(p.succeeded,p.error);self.assertEqual(p.data['available'].book_stock_kg.sum(),12)
    def test_18_month_year_leap(self):
        from feedforecast.date_manager import forecast_period
        for value,end in [('2032-02-28','2032-03-06'),('2032-12-31','2033-01-07'),('2033-04-30','2033-05-07')]:self.assertEqual(str(forecast_period(value)[-1].date()),end)
    def test_19_reuse_forecast_without_predict(self):
        with patch('feedforecast.demand_forecast.compute',side_effect=AssertionError('불필요 예측')):r=self.service.run_full_analysis(self.bundle,forecast=self.forecast)
        self.assertEqual(r.status,Status.PARTIAL,r.error)
    def test_20_independent_stages(self):
        p=self.service.project_inventory(self.bundle,forecast=self.forecast);r=self.service.analyze_inventory_risk(p);q=self.service.recommend_purchase(r);self.assertTrue(p.succeeded and r.succeeded and q.succeeded);self.assertEqual(q.status,Status.PARTIAL);self.assertTrue(q.data['recommendations'].final_recommended_qty_kg.isna().all())
    def test_21_data_version_mismatch(self):
        b=self.bundle.clone();b.frames['farm_daily_consumptions'].loc[0,'consumed_kg']+=1;r=self.service.project_inventory(b,forecast=self.forecast);self.assertEqual(r.error['code'],'INPUT_VERSION_MISMATCH')
    def test_22_requests_not_mixed(self):
        b=self.bundle.clone();b.frames['stock_movements'].loc[0,'quantity_delta_kg']+=10
        one=self.service.project_inventory(self.bundle,forecast=self.forecast);two=self.service.project_inventory(b,forecast=self.forecast);self.assertEqual(two.data['available'].book_stock_kg.sum()-one.data['available'].book_stock_kg.sum(),10);self.assertNotEqual(one.data_id,two.data_id)
    def test_23_concurrent_request_isolation(self):
        from concurrent.futures import ThreadPoolExecutor
        b=self.bundle.clone();b.frames['stock_movements'].loc[0,'quantity_delta_kg']+=10
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda x:self.service.project_inventory(x,forecast=self.forecast),[self.bundle,b]))
        self.assertEqual([r.data['available'].book_stock_kg.sum() for r in results],[12,22])
    def test_24_structured_json(self):
        r=self.service.project_inventory(self.bundle,forecast=self.forecast);json.dumps(r.to_dict(),allow_nan=False,ensure_ascii=False)
    def test_25_opt_in_export(self):
        result=AnalysisResult(Status.PARTIAL,'math_only',data={'numbers':pd.DataFrame({'value':[0.,np.nan]})})
        with tempfile.TemporaryDirectory(prefix='feedforecast41_') as d:
            root=Path(d).resolve();self.assertEqual(root.parent,Path(tempfile.gettempdir()).resolve());self.assertTrue(root.name.startswith('feedforecast41_'));renderer=Mock();p=export_result(result,Settings(),directory=root,renderer=renderer);self.assertTrue((p/'numbers.csv').exists());renderer.assert_called_once()
    def test_26_training_connection_only(self):
        with tempfile.TemporaryDirectory(prefix='feedforecast41_') as d:
            root=Path(d).resolve();self.assertEqual(root.parent,Path(tempfile.gettempdir()).resolve());self.assertTrue(root.name.startswith('feedforecast41_'));service=AnalysisService(Settings(staging_dir=root));trainer=Mock(return_value={'version':'TEST_CANDIDATE'});r=service.train_candidate(self.bundle,trainer=trainer);self.assertTrue(r.succeeded);self.assertFalse(r.data['activated']);trainer.assert_called_once();self.assertEqual(len(list(root.iterdir())),0)
    def test_27_training_cannot_target_operating(self):
        trainer=Mock();r=self.service.train_candidate(self.bundle,output_root=Settings().model_dir,trainer=trainer);self.assertFalse(r.succeeded);trainer.assert_not_called()
    def test_28_no_silent_failure(self):
        r=self.service.analyze_inventory_risk(AnalysisResult(Status.FAILED,'x'));self.assertFalse(r.succeeded);self.assertIsNotNone(r.error)
    def test_29_missing_file(self):
        s=AnalysisService(Settings(data_dir=Settings().project_root/'nonexistent_stage41_input'));r=s.forecast_demand();self.assertEqual(r.status,Status.DATA_INSUFFICIENT)
    def test_30_missing_model(self):
        s=AnalysisService(Settings(model_version='NONEXISTENT_STAGE41'));self.assertEqual(s.get_model_info().status,Status.MODEL_UNAVAILABLE)
    def test_31_unsupported_product(self):
        b=self.bundle.clone();r=b.frames['products'].iloc[[0]].copy();r['product_id']=900000;r['product_code']='P999-G';b.frames['products']=pd.concat([b.frames['products'],r]);result=self.service.forecast_demand(b);self.assertEqual(result.error['code'],'MODEL_RETRAIN_REQUIRED')
    def test_32_research_model_never_selected(self):
        root=Settings().project_root/'data/validation_models_v4_40_4/2026-08';s=AnalysisService(Settings(model_dir=root));r=s.get_model_info(verify_files=False);self.assertEqual(r.error['code'],'RESEARCH_ONLY')
    def test_33_version_metadata_mismatch(self):
        real=AnalysisService().get_model_info(verify_files=False).data['metadata']
        with tempfile.TemporaryDirectory(prefix='feedforecast41_') as d:
            root=Path(d).resolve();self.assertEqual(root.parent,Path(tempfile.gettempdir()).resolve());self.assertTrue(root.name.startswith('feedforecast41_'));p=root/'wrong_version';p.mkdir();(p/'metadata.json').write_text(json.dumps(real),encoding='utf-8');r=AnalysisService(Settings(model_dir=root,model_version='wrong_version')).get_model_info(verify_files=False);self.assertEqual(r.error['code'],'MODEL_VERSION_MISMATCH')
    def test_34_feature_contract_mismatch(self):
        real=AnalysisService().get_model_info(verify_files=False).data['metadata'];real['features']=list(reversed(real['features']))
        with tempfile.TemporaryDirectory(prefix='feedforecast41_') as d:
            root=Path(d).resolve();self.assertEqual(root.parent,Path(tempfile.gettempdir()).resolve());self.assertTrue(root.name.startswith('feedforecast41_'));p=root/real['version'];p.mkdir();(p/'metadata.json').write_text(json.dumps(real),encoding='utf-8');r=AnalysisService(Settings(model_dir=root)).get_model_info(version=real['version'],verify_files=False);self.assertEqual(r.status,Status.MODEL_UNAVAILABLE)

    def test_69_base_day_observation_is_feature(self):
        d=np.zeros(60);c=np.ones(60);fn=_legacy.feature_base();before=fn(d,c,np.array([59]))[0];d[-1]=19;c[-1]=8;after=fn(d,c,np.array([59]))[0]
        self.assertEqual(after[0,0],19);self.assertFalse(np.array_equal(before,after))
    def test_70_future_observations_cannot_change_features(self):
        from feedforecast.data_validation import validate
        e=_legacy.operational();n=validate(self.bundle,Settings());base,start,_=e.choose_origin(n);before=e.prepare(n,base,start)
        n=copy.deepcopy(n);c=n['consumption'].iloc[[-1]].copy();c['date']=base+pd.Timedelta(days=1);c['consumed_kg']=99999;n['consumption']=pd.concat([n['consumption'],c]);after=e.prepare(n,base,start)
        self.assertEqual(before['fingerprint'],after['fingerprint']);np.testing.assert_array_equal(_legacy.base_features()(before,[59]),_legacy.base_features()(after,[59]))

class EvaluationTests(unittest.TestCase):
    def setUp(self):self.service=AnalysisService();self.p,self.a=metric_frames()
    def result(self):return self.service.evaluate_forecast(self.p,self.a,actual_complete_through='2020-01-08',actual_confirmed=True)
    def test_35_mae(self):self.assertAlmostEqual(self.result().data['overall'].iloc[0].MAE,24/7)
    def test_36_rmse(self):self.assertAlmostEqual(self.result().data['overall'].iloc[0].RMSE,np.sqrt(158/7))
    def test_37_bias(self):self.assertAlmostEqual(self.result().data['overall'].iloc[0].Bias,10/7)
    def test_38_wape(self):self.assertAlmostEqual(self.result().data['overall'].iloc[0].WAPE,24/280*100)
    def test_39_week(self):self.assertAlmostEqual(self.result().data['overall'].iloc[0].MAE_7days,10)
    def test_40_wape_zero(self):self.a.actual_kg=0;self.assertTrue(np.isnan(self.result().data['overall'].iloc[0].WAPE))
    def test_41_actual_unknown(self):r=self.service.evaluate_forecast(self.p,self.a,actual_complete_through='2020-01-08',actual_confirmed=False);self.assertEqual(r.status,Status.DATA_INSUFFICIENT)
    def test_42_actual_missing(self):r=self.service.evaluate_forecast(self.p,None,actual_complete_through='2020-01-08',actual_confirmed=True);self.assertEqual(r.status,Status.DATA_INSUFFICIENT)
    def test_43_key_mismatch(self):self.a.loc[0,'business_id']=2;self.assertEqual(self.result().error['code'],'EVALUATION_KEY_MISMATCH')
    def test_44_future_actual(self):r=self.service.evaluate_forecast(self.p,self.a,actual_complete_through='2020-01-07',actual_confirmed=True);self.assertEqual(r.status,Status.DATA_INSUFFICIENT)
    def test_45_multiple_models(self):
        self.p=pd.concat([self.p.assign(model='A'),self.p.assign(model='B')]);r=self.result();self.assertTrue(r.succeeded,r.error);self.assertEqual(len(r.data['overall']),4)
    def test_46_duplicate_key(self):self.p=pd.concat([self.p,self.p.iloc[[0]]]);self.assertEqual(self.result().status,Status.INVALID_INPUT)
    def test_47_partial_week_not_week_metric(self):self.p=self.p.iloc[:-1];self.assertEqual(self.result().status,Status.DATA_INSUFFICIENT)
    def test_48_business_sum_first(self):
        self.p=pd.concat([self.p,self.p.assign(product_id=2)]);self.a=pd.concat([self.a,self.a.assign(product_id=2)]);self.assertAlmostEqual(self.result().data['business'].iloc[0].MAE,48/7)

    def test_74_classification_metrics(self):
        self.a.actual_kg=[0,20,0,40,0,60,0];self.p['order_probability']=[.1,.9,.8,.9,.1,.2,.1]
        r=self.result();self.assertTrue(r.succeeded,r.error);m=r.data['classification'].iloc[0];self.assertAlmostEqual(m.Accuracy,5/7);self.assertEqual(m.FP,1);self.assertEqual(m.FN,1)

class StructureTests(unittest.TestCase):
    def test_49_import_no_effects(self):
        code="""import time,json,pkgutil,importlib
from pathlib import Path
from unittest.mock import patch
started=time.perf_counter()
with patch.object(Path,'mkdir',side_effect=AssertionError('mkdir')),patch.object(Path,'write_text',side_effect=AssertionError('write')),patch.object(Path,'write_bytes',side_effect=AssertionError('write')):
 import feedforecast
 for info in pkgutil.iter_modules(feedforecast.__path__):importlib.import_module('feedforecast.'+info.name)
 from feedforecast import _legacy
 assert not _legacy._modules
print(json.dumps({'import_seconds':time.perf_counter()-started,'analysis_triggered':False}))"""
        result=subprocess.run([sys.executable,'-B','-c',code],cwd=Settings().project_root,text=True,capture_output=True,encoding='utf-8');self.assertEqual(result.returncode,0,result.stderr);OBSERVED['timings'].append(dict(operation='package_import_fresh_process',seconds=json.loads(result.stdout)['import_seconds']))

class RealRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=time.monotonic();cls.bundle=load_csv();OBSERVED['timings'].append(dict(operation='data_preparation_22_csv_once',seconds=time.monotonic()-t));cls.service=AnalysisService()
        t=time.monotonic();cls.info=cls.service.get_model_info(load=True);OBSERVED['timings'].append(dict(operation='model_metadata_hash_and_54_loads',seconds=time.monotonic()-t));assert cls.info.succeeded,cls.info.error
        engine=_legacy.operational();cls.before=fingerprint(cls.bundle.frames,cls.bundle.metadata)
        from feedforecast import demand_forecast
        original=demand_forecast.compute
        csv_original=pd.DataFrame.to_csv
        def no_csv_write(frame,path_or_buf=None,*args,**kwargs):
            if path_or_buf is not None:raise AssertionError('default CSV write forbidden')
            return csv_original(frame,path_or_buf,*args,**kwargs)
        with patch.object(engine.RandomForestClassifier,'fit',side_effect=AssertionError('fit forbidden')),patch.object(engine.RandomForestRegressor,'fit',side_effect=AssertionError('fit forbidden')),patch.object(engine,'train',side_effect=AssertionError('train forbidden')),patch.object(Path,'mkdir',side_effect=AssertionError('default analysis mkdir forbidden')),patch.object(pd.DataFrame,'to_csv',new=no_csv_write):
            t=time.monotonic();cls.forecast=cls.service.forecast_demand(cls.bundle);OBSERVED['timings'].append(dict(operation='demand_forecast_warm_models',seconds=time.monotonic()-t));assert cls.forecast.succeeded,cls.forecast.error
            with patch('feedforecast.demand_forecast.compute',wraps=original) as wrapped:
                t=time.monotonic();cls.full=cls.service.run_full_analysis(cls.bundle);OBSERVED['timings'].append(dict(operation='full_analysis_shared_data_models',seconds=time.monotonic()-t));assert cls.full.succeeded,cls.full.error;assert wrapped.call_count==1
            t=time.monotonic();cls.projection=cls.service.project_inventory(cls.bundle,forecast=cls.forecast);OBSERVED['timings'].append(dict(operation='inventory_all_7_scenarios',seconds=time.monotonic()-t));assert cls.projection.succeeded,cls.projection.error
            t=time.monotonic();cls.risk=cls.service.analyze_inventory_risk(cls.projection);OBSERVED['timings'].append(dict(operation='inventory_risk',seconds=time.monotonic()-t));assert cls.risk.succeeded,cls.risk.error
            t=time.monotonic();cls.purchase=cls.service.recommend_purchase(cls.risk);OBSERVED['timings'].append(dict(operation='purchase_analysis',seconds=time.monotonic()-t));assert cls.purchase.succeeded,cls.purchase.error
        cls.forecast_dir=Path(json.loads((Settings().project_root/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))['archive_directory']);cls.inventory_dir=Path(json.loads((Settings().project_root/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'))['folder'])
    def compare(self,label,new,path,keys):
        old=pd.read_csv(path);a=new.copy(deep=True);b=old.copy(deep=True)
        dates=[col for col in a if any(word in col for word in ['_date','_at','expires_on','manufactured_on','first_safety_breach']) and col in b]
        for col in dates:
            a[col]=pd.to_datetime(a[col],errors='raise');b[col]=pd.to_datetime(b[col],errors='raise')
        a=a.sort_values(keys).reset_index(drop=True);b=b.sort_values(keys).reset_index(drop=True);self.assertEqual(len(a),len(b),label);common=[col for col in a if col in b];maxdiff=0.
        for col in common:
            if pd.api.types.is_numeric_dtype(a[col]) and not pd.api.types.is_bool_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
                x=a[col].to_numpy(float);y=b[col].to_numpy(float);self.assertTrue(np.allclose(x,y,rtol=0,atol=1e-7,equal_nan=True),label+' '+col);diff=np.abs(x-y);maxdiff=max(maxdiff,float(np.nanmax(diff)) if np.isfinite(diff).any() else 0.)
            else:self.assertTrue(((a[col]==b[col])|(a[col].isna()&b[col].isna())).all(),label+' '+col)
        OBSERVED['regressions'].append(dict(dataset=label,rows=len(a),compared_columns=len(common),max_absolute_numeric_difference=maxdiff,absolute_tolerance_kg=1e-7,exact_dates_and_states=True,status='PASS'))
    def test_50_farm(self):self.compare('forecast_farm',self.forecast.data['farm'],self.forecast_dir/'future_farm_demand_forecast_39_1.csv',['farm_id','product_id','forecast_date'])
    def test_51_product(self):self.compare('forecast_product',self.forecast.data['product'],self.forecast_dir/'future_product_demand_forecast_39_1.csv',['product_id','forecast_date'])
    def test_52_week(self):self.compare('forecast_weekly',self.forecast.data['weekly'],self.forecast_dir/'future_weekly_demand_forecast_39_1.csv',['product_id'])
    def test_53_lots(self):self.compare('inventory_lots',self.projection.data['lot_balance'],self.inventory_dir/'inventory_lot_balance_v4.csv',['lot_id'])
    def test_54_available(self):self.compare('inventory_available',self.projection.data['available'],self.inventory_dir/'inventory_available_stock_v4.csv',['product_id'])
    def test_55_receipts(self):self.compare('pending_receipts',self.projection.data['expected_receipts'],self.inventory_dir/'inventory_expected_receipts_v4.csv',['purchase_order_item_id'])
    def test_56_pending_shipments(self):self.compare('pending_shipments',self.projection.data['pending_shipments'],self.inventory_dir/'inventory_pending_shipments_v4.csv',['order_item_id'])
    def test_57_projection(self):self.compare('all_7_scenario_projection',self.projection.data['daily'],self.inventory_dir/'inventory_all_scenario_projection_v4.csv',['scenario','product_id','analysis_date'])
    def test_58_product_risk(self):self.compare('product_risk',self.risk.data['product'],self.inventory_dir/'inventory_risk_by_product_v4.csv',['scenario','product_id'])
    def test_59_scenarios(self):self.compare('scenario_comparison',self.risk.data['scenarios'],self.inventory_dir/'inventory_scenario_comparison_v4.csv',['scenario'])
    def test_60_recommendations(self):self.compare('recommendations',self.purchase.data['recommendations'],self.inventory_dir/'purchase_recommendation_v4.csv',['scenario','product_id'])
    def test_61_suppliers(self):self.compare('supplier_candidates',self.purchase.data['candidates'],self.inventory_dir/'purchase_supplier_candidates_v4.csv',['supplier_product_id'])
    def test_62_effect(self):self.compare('recommendation_effect_projection',self.purchase.data['projection_with_recommendation'],self.inventory_dir/'purchase_recommendation_projection_v4.csv',['scenario','product_id','analysis_date'])
    def test_63_same_input_same_results(self):pd.testing.assert_frame_equal(self.forecast.data['product'],self.full.data['forecast']['product'],check_exact=False,atol=1e-7,rtol=0)
    def test_64_model_loads_only_once(self):self.assertEqual(self.service.models.loads,54)
    def test_65_input_not_changed(self):self.assertEqual(self.before,fingerprint(self.bundle.frames,self.bundle.metadata))
    def test_66_structured_full_result(self):json.dumps(self.full.to_dict(),allow_nan=False,ensure_ascii=False)
    def test_67_partial_not_final_orders(self):self.assertEqual(self.full.status,Status.PARTIAL);self.assertTrue(self.full.data['purchase']['recommendations'].final_recommended_qty_kg.isna().all())
    def test_68_saved_forecast_adapter(self):
        saved=load_saved_forecast(self.bundle);self.assertEqual(saved.model_version,self.forecast.model_version);self.assertAlmostEqual(saved.data['product'].predicted_kg.sum(),self.forecast.data['product'].predicted_kg.sum(),places=7)
    def test_71_saved_forecast_rejects_other_data(self):
        b=self.bundle.clone();b.frames['farm_daily_consumptions'].loc[0,'consumed_kg']+=1
        with self.assertRaisesRegex(Exception,'동일 주문/소비'):load_saved_forecast(b)
    def test_72_business_risk(self):self.compare('business_risk',self.risk.data['business'],self.inventory_dir/'inventory_risk_by_business_v4.csv',['scenario','business_id'])
    def test_73_purchase_before_after(self):self.compare('recommendation_before_after',self.purchase.data['comparison'],self.inventory_dir/'purchase_recommendation_effect_v4.csv',['scenario','product_id'])

if __name__=='__main__':unittest.main(verbosity=2)

