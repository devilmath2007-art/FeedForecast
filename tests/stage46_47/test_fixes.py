"""수정 범위 회귀. 실제 가중치는 학습하지 않으며 저장 시험은 임시 폴더만 쓴다."""
import io,json,tempfile,unittest,copy,time
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from feedforecast import AnalysisResult,Status,Settings
from feedforecast.data_loader import coerce_types,from_frames,load_csv,load_saved_forecast,schema
from feedforecast.value_types import integer_value
from feedforecast.saved_forecast import local_file
from feedforecast.exceptions import AnalysisError
from api.dependencies import render
from api.schemas import AnalysisRequest


class TypeTests(unittest.TestCase):
    def test_large_integer_and_null_records(self):
        value=9999999999999999999
        b=from_frames({'orders':[{'order_id':value},{'order_id':None}]},{})
        self.assertEqual(b.frames['orders'].order_id.iloc[0],value)
        self.assertTrue(pd.isna(b.frames['orders'].order_id.iloc[1]))

    def test_adjacent_large_ids_remain_distinct(self):
        d=coerce_types({'farms':pd.DataFrame({'farm_id':['9007199254740992','9007199254740993']})})['farms']
        self.assertEqual(d.farm_id.tolist(),[9007199254740992,9007199254740993])

    def test_integer_invalid_inputs(self):
        for v in ['1.5',True,10**19,float(2**53+2),float('inf'),'NaN']:
            with self.subTest(v=v),self.assertRaises(ValueError):integer_value(v)

    def test_zero_is_not_null(self):
        d=from_frames({'orders':[{'order_id':0},{'order_id':None}]},{}).frames['orders']
        self.assertEqual(d.order_id.iloc[0],0);self.assertTrue(pd.isna(d.order_id.iloc[1]))

    def test_string_tokens_preserved(self):
        d=coerce_types({'businesses':pd.DataFrame({'business_number':['0000000001','NA','NULL',''], 'contact_number':['0012',None,'0','']})})['businesses']
        self.assertEqual(d.business_number.iloc[:3].tolist(),['0000000001','NA','NULL'])
        self.assertTrue(pd.isna(d.business_number.iloc[3]));self.assertEqual(d.contact_number.iloc[2],'0')

    def test_csv_records_consistency(self):
        # 실제 CSV 진입점을 사용하되 시험 자료 22표는 임시 경로에만 작성한다.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for table,spec in schema().items():
                pd.DataFrame(columns=list(spec['columns'])).to_csv(root/(table+'.csv'),index=False)
            text='business_id,business_number,contact_number\n9999999999999999999,0000000001,0012\n0,NA,\n'
            (root/'businesses.csv').write_text(text,encoding='utf-8')
            csv=load_csv(directory=root,metadata={}).frames['businesses']
            records=from_frames({'businesses':[{'business_id':9999999999999999999,'business_number':'0000000001','contact_number':'0012'},{'business_id':0,'business_number':'NA','contact_number':None}]},{}).frames['businesses']
            pd.testing.assert_frame_equal(csv,records)

    def test_fractional_dataframe_rejected(self):
        with self.assertRaises(AnalysisError):coerce_types({'farms':pd.DataFrame({'farm_id':[1.5]})})

    def test_v4_business_number(self):
        self.assertEqual(load_csv().frames['businesses'].business_number.iloc[0],'0000000001')

    def test_direct_bundle_validation_rejects_unsafe_float(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'stage41'))
        from test_package import fixture
        from feedforecast.data_validation import validate
        bundle,_=fixture();bundle.frames['farms']['farm_id']=float(2**53+2)
        with self.assertRaises(AnalysisError):validate(bundle,Settings())


class TimeTests(unittest.TestCase):
    def test_child_preserves_elapsed_and_override(self):
        r=AnalysisResult(Status.OK,'one',elapsed_seconds=1.234)
        self.assertEqual(r.child('two').elapsed_seconds,1.234)
        self.assertEqual(r.child('two',elapsed_seconds=2.).elapsed_seconds,2.)

    def test_render_preserves_service_elapsed(self):
        p=pd.DataFrame({'business_id':[1],'product_id':[1],'predicted_kg':[2.]})
        r=AnalysisResult(Status.OK,'forecast_demand',data=dict(product=p,weekly=p,farm=p),elapsed_seconds=.123)
        self.assertEqual(render(r,AnalysisRequest())['elapsed_seconds'],.123)


class PathTests(unittest.TestCase):
    def test_relative_reference_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();(root/'ok.csv').write_text('x')
            self.assertEqual(local_file(root,'ok.csv'),root/'ok.csv')
            for name in ['../ok.csv','C:/old/ok.csv','C:\\old\\ok.csv','/old/ok.csv','..\\ok.csv','missing.csv']:
                with self.subTest(name=name),self.assertRaises(AnalysisError):local_file(root,name)

    def test_missing_copy_never_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'data/processed_v4/date_rule_39_1';p.mkdir(parents=True)
            old=json.loads((Settings().project_root/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))
            (p/'latest_forecast_39_1.json').write_text(json.dumps(old))
            with self.assertRaises(FileNotFoundError):load_saved_forecast(None,Settings(project_root=root))

    def test_legacy_run_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'data/processed_v4/date_rule_39_1';p.mkdir(parents=True)
            (p/'latest_forecast_39_1.json').write_text(json.dumps(dict(version='../../../../../escape',forecast_base_date='2026-11-21',archive_directory='x')))
            with self.assertRaises(AnalysisError):load_saved_forecast(None,Settings(project_root=root))


if __name__=='__main__':unittest.main()
