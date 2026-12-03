"""선택한 과거 저장 예측을 정본 test 실제값과 대조해 기존 평가 서비스를 호출한다."""
import csv,hashlib,json
import pandas as pd
from .web_result_store import WebDataError

def compute(jobs,info):
    store=jobs.store;request=info['research_request'];spec=store.json('web/catalog/research_evaluation.json')
    model=request['model'];identifier=request['dataset_id'];origin=request['origin_date']
    if spec['model_sources'].get(model)!=identifier:raise WebDataError('선택 모델과 등록 예측 자료가 다릅니다.',400)
    item=store.registered(identifier,'csv');p=store.resolve(item);actual_path=store.local(spec['actual_source'])
    sources=[p,actual_path];before={x.relative_to(store.root).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sources}
    selected=store.table(identifier,model=model,origin_date=origin,business_id=info['scope']['business_id'],product_id=info['scope']['product_id'],all_rows=True)['rows']
    if not selected:raise WebDataError('선택한 과거 예측 자료가 없습니다.',404)
    if len(selected)>10000:raise WebDataError('평가 범위를 좁히세요.',413)
    forecast=pd.DataFrame(selected);truth={}
    with actual_path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):truth[(r['business_id'],r['product_id'],r['date'])]=r['demand_kg']
    actual=[]
    for r in selected:
        key=(r['business_id'],r['product_id'],r['forecast_date'][:10]);value=truth.get(key)
        if value is None:raise WebDataError('정본 평가 실제값이 없는 미래/범위 밖 예측입니다.',409)
        if abs(float(r['actual_kg'])-float(value))>1e-8:raise WebDataError('저장 예측의 실제량과 V4 정본이 다릅니다.',409)
        actual.append({k:r[k] for k in ['business_id','product_id','origin_date','forecast_date','horizon_day']}|{'actual_kg':float(value)})
    for c in ['business_id','product_id','horizon_day']:forecast[c]=forecast[c].astype('int64')
    for c in ['predicted_kg','actual_kg']:forecast[c]=pd.to_numeric(forecast[c])
    actual=pd.DataFrame(actual)
    for c in ['business_id','product_id','horizon_day']:actual[c]=actual[c].astype('int64')
    result=jobs.resources.require(jobs.resources.service.evaluate_forecast(forecast,actual,actual_complete_through=spec['actual_complete_through'],actual_confirmed=True))
    after={x.relative_to(store.root).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sources}
    if before!=after:raise WebDataError('평가 중 저장 자료가 바뀌었습니다.',409)
    result.operation='web_research_evaluation';result.forecast_base_date=origin;result.model_name=model;result.model_version=None
    result.data={f'evaluation_{k}':v for k,v in result.data.items()};result.policies.update(source_dataset_id=identifier,actual_source=spec['actual_source'],research_not_operational=True,serialized_model_version_known=False)
    result.data_id=hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest()
    evidence=dict(data_id=result.data_id,source_hashes=before,model_version=None,research_model=model,forecast_base_date=origin,data_version='V4',evaluation_actual_complete_through=spec['actual_complete_through'],analysis_status=result.status.value,analysis_warnings=['기존 저장 예측의 선택 원점 지표 재집계. 모델 재학습·예측·연구 재실행 없음. 직렬화 모델 버전은 이 CSV에 기록되지 않아 미확인.'])
    return result,evidence
