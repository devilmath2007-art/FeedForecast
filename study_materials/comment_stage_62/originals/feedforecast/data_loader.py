"""CSV는 한 번 읽고, 외부 표/레코드도 같은 InputData로 변환한다."""
import copy,hashlib,json,io
from pathlib import Path
from .config import Settings
from .contracts import InputData,json_safe
from .exceptions import AnalysisError
from .contracts import Status

def schema(settings=None):return json.loads((settings or Settings()).schema_path.read_text(encoding='utf-8'))

def fingerprint(frames,metadata):
    import pandas as pd
    h=hashlib.sha256()
    for name,d in sorted(frames.items()):
        h.update(name.encode());h.update(str(list(d.columns)).encode());h.update(str(list(d.dtypes.astype(str))).encode());h.update(pd.util.hash_pandas_object(d,index=True).to_numpy().tobytes())
    h.update(json.dumps(json_safe(metadata),sort_keys=True,ensure_ascii=False).encode());return h.hexdigest()

def demand_identity(bundle):
    keys=['farms','products','orders','order_items','farm_daily_consumptions'];meta={k:bundle.metadata.get(k) for k in ['coverage','data_policy']}
    return fingerprint({k:bundle.frames[k] for k in keys if k in bundle.frames},meta)

def coerce_types(frames,settings=None):
    import pandas as pd
    result={};spec=schema(settings)
    for table,frame in frames.items():
        d=frame.copy(deep=True)
        if table in spec:
            ordered=[col for col in spec[table]['columns'] if col in d]+[col for col in d if col not in spec[table]['columns']];d=d.reindex(columns=ordered)
        for col,r in spec.get(table,{}).get('columns',{}).items():
            if col not in d:continue
            values=d[col].replace('',float('nan'));typ=r['type']
            try:
                if typ.startswith('NUMBER') and ',' not in typ:
                    from .value_types import integer_series
                    d[col]=integer_series(values,int(typ.split('(')[1].split(')')[0]),table+'.'+col)
                elif typ.startswith('NUMBER'):d[col]=pd.to_numeric(values,errors='raise')
                elif typ.startswith(('DATE','TIMESTAMP')):d[col]=pd.to_datetime(values,errors='raise')
                elif typ.startswith(('CHAR','VARCHAR')):d[col]=values.astype('string')
            except (ValueError,TypeError) as exc:raise AnalysisError('INVALID_DATE' if typ.startswith(('DATE','TIMESTAMP')) else 'INVALID_TYPE',table+'.'+col+': '+str(exc)) from exc
        result[table]=d
    return result

def from_frames(frames,metadata,settings=None,*,source=None):
    import pandas as pd
    settings=settings or Settings();spec=schema(settings);converted={}
    for name,data in frames.items():
        converted[name]=data.copy(deep=True) if isinstance(data,pd.DataFrame) else pd.DataFrame(data,dtype=object,columns=list(spec[name]['columns']) if not data and name in spec else None)
    converted=coerce_types(converted,settings);meta=copy.deepcopy(metadata or {})
    return InputData(converted,meta,fingerprint(converted,meta),copy.deepcopy(source or {'kind':'DATAFRAME_OR_RECORDS'}))

def load_csv(settings=None,*,directory=None,metadata=None):
    import pandas as pd
    settings=settings or Settings()
    if directory is None and metadata is None:
        from .data_versions import selected
        selection=selected(settings)
        if selection:
            directory,approval=selection;metadata=approval['metadata']
    folder=Path(directory or settings.data_dir);spec=schema(settings);frames={};hashes={} 
    for name in spec:
        path=folder/(name+'.csv')
        if not path.exists():raise AnalysisError('FILE_NOT_FOUND',str(path),Status.DATA_INSUFFICIENT)
        raw=path.read_bytes();hashes[name]=hashlib.sha256(raw).hexdigest();frames[name]=pd.read_csv(io.BytesIO(raw),encoding='utf-8-sig',dtype=str,keep_default_na=False)
    if metadata is None:
        proof=json.loads((settings.project_root/'data/oracle_v4/reports/reproducibility.json').read_text(encoding='utf-8'))
        if proof.get('status')!='PASS' or any(hashes[n]!=proof['hashes'].get(n+'.csv') for n in spec):raise AnalysisError('COMPLETENESS_UNKNOWN','인증 V4와 다릅니다. 외부 수집기의 마감 메타데이터를 전달하세요.',Status.DATA_INSUFFICIENT)
        audit=pd.read_csv(settings.project_root/'data/oracle_v3/reports/date_checks.csv');row=audit[(audit.file=='integrated/daily_demand.csv')&(audit.column=='date')]
        if len(row)!=1 or not row[['shift_ok','weekday_ok','daily_counts_ok']].all().all():raise AnalysisError('COMPLETENESS_UNKNOWN','생성 범위 증빙 불완전',Status.DATA_INSUFFICIENT)
        start=str(row.iloc[0].new_min);end=str(row.iloc[0].new_max)
        metadata=dict(coverage={s:dict(complete_from=start,complete_through=end,incomplete_dates=[]) for s in ['orders','consumption']},inventory_coverage=dict(complete_through=end,evidence='인증V4 22CSV 전체 해시와 생성범위',status_snapshot_assumption=True),data_policy=dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']),evidence=dict(kind='CERTIFIED_V4_FULL_SIMULATION'))
        ref=settings.project_root/'data/oracle_v4/reports/reference';multiple=pd.read_csv(ref/'v3_supplier_product_policy.csv');review=pd.read_csv(ref/'v2_inventory_policy.csv')
        metadata['reference_policy']=dict(multiple_by_base_feed={str(k):float(g.order_multiple_kg.iloc[0]) for k,g in multiple.groupby('product_id') if g.order_multiple_kg.nunique()==1},review_days=int(review.replenishment_cycle_days.iloc[0]) if review.replenishment_cycle_days.nunique()==1 else None,source=str(ref),operationally_approved=False)
    return from_frames(frames,metadata,settings,source=dict(kind='CSV',directory=str(folder.resolve()),csv_files_read=len(frames),file_sha256=hashes))

def load_saved_forecast(bundle,settings=None,*,directory=None):
    """기존 결과를 읽고 예측/학습 없이 재고 분석으로 전달한다."""
    import pandas as pd
    from .contracts import AnalysisResult
    from .model_manager import ModelManager
    import time
    from pathlib import PureWindowsPath
    started=time.monotonic();settings=settings or Settings()
    if directory is None:
        pointer=json.loads((settings.project_root/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))
        # 43단계: 과거 pointer의 PC 절대경로 대신 현재 프로젝트의 같은 실행을 찾는다.
        # CSV/모델/계산은 바꾸지 않으며 명시적인 directory 인자는 그대로 지원한다.
        runs=(settings.project_root/'data/processed_v4/date_rule_39_1/runs').resolve()
        directory=(runs/pointer['version']/pointer['forecast_base_date']/PureWindowsPath(pointer['archive_directory']).name).resolve()
        if not directory.is_relative_to(runs):raise AnalysisError('SAVED_FORECAST_PATH_INVALID','현재 프로젝트의 실행 경로가 필요합니다.')
    folder=Path(directory).resolve()
    if (folder/'forecast_manifest.json').is_file():
        from .saved_forecast import load_portable
        result=load_portable(folder,bundle,settings);result.elapsed_seconds=time.monotonic()-started;return result
    info=json.loads((folder/'execution_39_1.json').read_text(encoding='utf-8'));manager=ModelManager(settings);model,_=manager.info(info['version'])
    # 과거 CSV에는 요청 fingerprint가 없으므로 인증된 원 입력과 직접 대조한다.
    # 새 요청에 과거 결과의 식별자를 붙여 다른 날짜/자료를 섞는 것을 금지한다.
    proof=json.loads((settings.project_root/'data/oracle_v4/reports/reproducibility.json').read_text(encoding='utf-8'));reference={}
    for table in _demand_tables():
        raw=(settings.project_root/'data/oracle_v4'/(table+'.csv')).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=proof['hashes'].get(table+'.csv'):raise AnalysisError('SAVED_FORECAST_INPUT_UNVERIFIABLE','인증 원 입력 해시 불일치')
        reference[table]=pd.read_csv(io.BytesIO(raw),encoding='utf-8-sig',dtype=str,keep_default_na=False)
    reference=coerce_types(reference,settings)
    if fingerprint(reference,{})!=fingerprint({t:bundle.frames[t] for t in reference},{}):raise AnalysisError('INPUT_VERSION_MISMATCH','39-1 저장 예측은 인증된 동일 주문/소비 입력에만 재사용할 수 있습니다.')
    from .data_validation import validate
    from .date_manager import resolve
    base,_,_=resolve(validate(bundle,settings),as_of=info['forecast_base_date'])
    if str(base.date())!=info['forecast_base_date'] or bundle.metadata.get('data_policy')!=model['training_data_policy']:raise AnalysisError('INPUT_VERSION_MISMATCH','자료 마감/출처 정책 불일치')
    result=AnalysisResult(Status.OK,'saved_forecast',data_id=bundle.data_id,forecast_base_date=info['forecast_base_date'],forecast_start=info['forecast_from'],forecast_end=info['forecast_to'],model_name=model['model_name'],model_version=model['version'],training_to=model['training_to'],policies=dict(demand_input_id=demand_identity(bundle),source='39-1 CSV 재사용'),data={key:pd.read_csv(folder/name,parse_dates=cols) for key,name,cols in [('farm','future_farm_demand_forecast_39_1.csv',['forecast_base_date','forecast_date','last_order_date']),('product','future_product_demand_forecast_39_1.csv',['forecast_base_date','forecast_date']),('weekly','future_weekly_demand_forecast_39_1.csv',['forecast_base_date','forecast_from','forecast_to'])]})
    result._runtime={'model_metadata':model};result.elapsed_seconds=time.monotonic()-started;return result

def _demand_tables():return ['farms','products','orders','order_items','farm_daily_consumptions']
