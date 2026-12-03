"""원본 접근을 차단한 별도 프로세스에서 저장/이동/재사용을 검증한다."""
import sys,os,json,tempfile,shutil,time
from pathlib import Path
root=Path(sys.argv[1]).resolve();original=Path(sys.argv[2]).resolve();control=root/'.verification';denied=[]
def audit(event,args):
    if event in ['open','os.listdir','os.scandir'] and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).resolve()
        if p==original or p.is_relative_to(original):
            denied.append(str(p));raise PermissionError('original blocked')
sys.addaudithook(audit);sys.path.insert(0,str(root))
import pandas as pd
from unittest.mock import patch
from feedforecast import Settings,AnalysisService
from feedforecast.data_loader import load_csv,load_saved_forecast,from_frames,fingerprint
from feedforecast.outputs import export_result
from feedforecast import _legacy
from feedforecast.exceptions import AnalysisError
settings=Settings(project_root=root);checks=[]
def check(name,value):
    checks.append(dict(name=name,status='PASS' if value else 'FAIL'))
    assert value,name
e=_legacy.operational()
with patch.object(e,'train',side_effect=AssertionError('no training')),patch.object(e.RandomForestClassifier,'fit',side_effect=AssertionError('no fit')),patch.object(e.RandomForestRegressor,'fit',side_effect=AssertionError('no fit')),patch('feedforecast.demand_forecast.compute',side_effect=AssertionError('no prediction')):
    b=load_csv(settings);old=load_saved_forecast(b,settings)
    check('legacy_elapsed_positive',old.elapsed_seconds>0)
    frames=from_frames(b.frames,b.metadata,settings)
    check('csv_and_dataframe_identity',frames.data_id==b.data_id)
    with tempfile.TemporaryDirectory(prefix='portable_',dir=control) as temp:
        temp=Path(temp);source=temp/'source';source.mkdir();destination=temp/'moved';destination.mkdir()
        folder=export_result(old,settings,directory=source)
        manifest=json.loads((folder/'forecast_manifest.json').read_text(encoding='utf-8'))
        check('relative_table_references',all(not Path(x['path']).is_absolute() and '\\' not in x['path'] for x in manifest['tables'].values()))
        moved=destination/folder.name;shutil.move(str(folder),str(moved))
        check('original_output_absent',not folder.exists())
        # 감사용 경로는 실제 원본 프로젝트를 가리켜도 읽지 않아야 한다.
        manifest['audit']['absolute_directory']=str(original/'not_used')
        (moved/'forecast_manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        new=load_saved_forecast(b,settings,directory=moved)
        for key in ['farm','product','weekly']:
            pd.testing.assert_frame_equal(old.data[key],new.data[key],check_dtype=False,check_exact=False,rtol=0,atol=1e-7)
            check('portable_roundtrip_'+key,True)
        check('portable_elapsed_positive',new.elapsed_seconds>0)
        changed=b.clone();changed.frames['farm_daily_consumptions'].loc[0,'consumed_kg']+=1
        try:load_saved_forecast(changed,settings,directory=moved);code=None
        except AnalysisError as exc:code=exc.code
        check('new_input_mismatch_rejected',code=='INPUT_VERSION_MISMATCH')
        # 신규 저장 형식도 동일 재고/위험/발주 계산에 재사용할 수 있다.
        s=AnalysisService(settings);a=s.run_full_analysis(b,forecast=old);c=s.run_full_analysis(b,forecast=new)
        check('both_saved_formats_full_partial',a.status.value==c.status.value=='PARTIAL')
        count=0
        for stage in ['forecast','inventory','risk','purchase']:
            for key,value in a.data[stage].items():
                if isinstance(value,pd.DataFrame):
                    pd.testing.assert_frame_equal(value,c.data[stage][key],check_dtype=False,check_exact=False,rtol=0,atol=1e-7);count+=1
        check('all_saved_format_output_tables_equal',count>=15)
        # 변조 파일과 범위 탈출, 지원하지 않는 버전은 fail closed.
        csv=moved/manifest['tables']['product']['path'];raw=csv.read_bytes();csv.write_bytes(raw+b'\n')
        try:load_saved_forecast(b,settings,directory=moved);code=None
        except AnalysisError as exc:code=exc.code
        check('tampered_csv_rejected',code=='SAVED_FORECAST_INTEGRITY_FAILED');csv.write_bytes(raw)
        for invalid in ['../outside.csv','C:/original/outside.csv']:
            bad=json.loads(json.dumps(manifest));bad['tables']['product']['path']=invalid
            (moved/'forecast_manifest.json').write_text(json.dumps(bad))
            try:load_saved_forecast(b,settings,directory=moved);code=None
            except AnalysisError as exc:code=exc.code
            check('escape_rejected_'+invalid,code=='SAVED_FORECAST_PATH_INVALID')
        bad=json.loads(json.dumps(manifest));bad['format_version']=999;(moved/'forecast_manifest.json').write_text(json.dumps(bad))
        try:load_saved_forecast(b,settings,directory=moved);code=None
        except AnalysisError as exc:code=exc.code
        check('unknown_format_rejected',code=='SAVED_FORECAST_FORMAT_INVALID')
check('original_access_attempts_zero',not denied)
print(json.dumps(dict(checks=checks,original_access_denied=denied,compared_tables=count,training=False,prediction=False),ensure_ascii=False))
