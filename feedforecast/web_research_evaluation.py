# 학습 안내: 선택된 과거 저장 예측과 정본 실제량을 대조하여 평가 지표만 재집계한다.
# 학습 관점: 평가 실제값 / 자료 무결성 / 재평가와 재학습의 차이.
"""선택한 과거 저장 예측을 정본 test 실제값과 대조해 기존 평가 서비스를 호출한다."""
import csv,hashlib,json
import pandas as pd
from .web_result_store import WebDataError

# 입력은 실행 조정 객체와 연구 요청이며 반환은 평가 결과·근거 사전이다. 새로운 예측이나 학습은 수행하지 않는다.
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
    # 사업자·상품·예측 날짜 키로 정본 주문 kg를 연결한다. 실제값 누락이나 저장 실제량 불일치를 허용하면 서로 다른 자료의 성능을 비교하게 되므로 거부한다.
    for r in selected:
        key=(r['business_id'],r['product_id'],r['forecast_date'][:10]);value=truth.get(key)
        if value is None:raise WebDataError('정본 평가 실제값이 없는 미래/범위 밖 예측입니다.',409)
        if abs(float(r['actual_kg'])-float(value))>1e-8:raise WebDataError('저장 예측의 실제량과 V4 정본이 다릅니다.',409)
        actual.append({k:r[k] for k in ['business_id','product_id','origin_date','forecast_date','horizon_day']}|{'actual_kg':float(value)})
    # 이 평가 경계에서는 기존 코드가 지정 컬럼을 int64로 변환한다. 범용 문자열 식별자 보존 규약 전체를 대신하는 변환은 아니다.
    for c in ['business_id','product_id','horizon_day']:forecast[c]=forecast[c].astype('int64')
    for c in ['predicted_kg','actual_kg']:forecast[c]=pd.to_numeric(forecast[c])
    actual=pd.DataFrame(actual)
    for c in ['business_id','product_id','horizon_day']:actual[c]=actual[c].astype('int64')
    # 정본 실제량이 확정된 범위에서 기존 평가 서비스를 호출한다. 직렬화 모델 버전은 저장 CSV만으로 확인할 수 없어 미확인으로 남긴다.
    result=jobs.resources.require(jobs.resources.service.evaluate_forecast(forecast,actual,actual_complete_through=spec['actual_complete_through'],actual_confirmed=True))
    # 전후 입력 해시를 비교하여 평가 도중 저장 자료가 바뀐 결과를 완료 근거로 등록하지 않는다.
    after={x.relative_to(store.root).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sources}
    if before!=after:raise WebDataError('평가 중 저장 자료가 바뀌었습니다.',409)
    result.operation='web_research_evaluation';result.forecast_base_date=origin;result.model_name=model;result.model_version=None
    result.data={f'evaluation_{k}':v for k,v in result.data.items()};result.policies.update(source_dataset_id=identifier,actual_source=spec['actual_source'],research_not_operational=True,serialized_model_version_known=False)
    result.data_id=hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest()
    evidence=dict(data_id=result.data_id,source_hashes=before,model_version=None,research_model=model,forecast_base_date=origin,data_version='V4',evaluation_actual_complete_through=spec['actual_complete_through'],analysis_status=result.status.value,analysis_warnings=['기존 저장 예측의 선택 원점 지표 재집계. 모델 재학습·예측·연구 재실행 없음. 직렬화 모델 버전은 이 CSV에 기록되지 않아 미확인.'])
    return result,evidence
