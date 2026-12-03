# 학습 안내: 하나의 전체 예측과 같은 입력으로 재고→위험→부분발주를 연결하는 실행 조정기다.
# 학습 관점: 예측1회/저장재사용 / 전체/부분 분리 / 같은 기준일·버전.
"""54단계 조정: 동일한 전체 예측을 한 번 확보하여 기존 서비스 체인을 호출한다."""
import uuid
from .contracts import AnalysisResult,Status
from .data_loader import load_saved_forecast
from .web_result_store import WebDataError

INVENTORY_OPERATIONS={'inventory','inventory_risk','purchase','inventory_scenarios'}

# compute는 새 추론1회, legacy/실행ID는 검증된 저장 재사용이다. 전체 완료 예측만 허용하고 모델·기준일이 요청과 같아야 한다.
def obtain_forecast(jobs,bundle,scope,source):
    r=jobs.resources
    if source=='compute':
        forecast=r.require(r.service.forecast_demand(bundle,as_of=scope['forecast_base_date']))
        provenance=dict(source='computed_once',source_run_id=forecast.run_id,prediction_executed=True)
    elif source=='legacy':
        forecast=load_saved_forecast(bundle,r.settings)
        pointer=jobs.store.json('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json')
        provenance=dict(source='verified_saved_39_1',source_run_id=pointer['archive_directory'].replace('\\','/').split('/')[-1],prediction_executed=False)
    else:
        saved=jobs.info(source)
        if saved['state']!='COMPLETED' or saved['scope']['is_partial'] or 'forecast' not in saved['operations']:
            raise WebDataError('재고 입력은 완료된 전체 예측이어야 합니다. 부분 농가·상품 결과는 사용할 수 없습니다.',409)
        entry=next((t for t in saved['tables'] if t['id'].endswith('_farm')),None)
        if entry is None:raise WebDataError('전체 예측 표가 없습니다.',409)
        # 허용된 실행 ID의 검증된 결과 폴더만 사용. 원본 PC 경로로 우회하지 않는다.
        jobs.registered(entry['id']);folder=jobs.store.local(entry['path']).parent
        forecast=load_saved_forecast(bundle,r.settings,directory=folder)
        provenance=dict(source='portable_v2',source_run_id=source,prediction_executed=False)
    model,_=r.service.models.info()
    if forecast.model_version!=model['version'] or forecast.forecast_base_date!=scope['forecast_base_date']:
        raise WebDataError('선택 예측과 현재 모델 또는 요청 기준일이 다릅니다.',409)
    return forecast,provenance

# 재고 계산 후 사업자/상품/시나리오의 표시·저장 범위만 자른 사본을 반환한다. 일부 농가 수요로 전체 창고 재고를 계산하지 않는다.
def select_tables(tables,scope):
    """재고 계산은 전체 수요로 수행한 뒤 사업자/상품/시나리오를 표시·저장 범위로 선택한다."""
    result={}
    for name,frame in tables.items():
        d=frame.copy(deep=True)
        for key in ['business_id','product_id']:
            column=key if key in d else key+'_before' if key+'_before' in d else None
            if scope.get(key) and column:d=d[d[column].astype(str)==scope[key]]
        if 'scenario' in d:d=d[d.scenario.isin(scope['scenarios'])]
        result[name]=d
    return result

# 같은 forecast/context를 단계마다 공유하고 선택 범위의 요약을 다시 집계한다. 결과·출처·단계 목록을 반환하며 actual_order_created=False다.
def execute(jobs,bundle,scope,operations,source,forecast=None,provenance=None):
    r=jobs.resources
    if forecast is None:forecast,provenance=obtain_forecast(jobs,bundle,scope,source)
    elif provenance is None:provenance=dict(source='same_batch_forecast',source_run_id=forecast.run_id,prediction_executed=True)
    # 같은 예측 객체와 컨텍스트로만 하위 단계로 진행. 중간 단계별 재예측 없음.
    projection=r.require(r.service.project_inventory(bundle,forecast=forecast,as_of=scope['forecast_base_date']))
    raw={f'inventory_{k}':v for k,v in projection.data.items()}
    stages=[dict(operation='inventory',status=projection.status.value,elapsed_seconds=projection.elapsed_seconds)]
    warnings=list(projection.warnings);missing=[]
    if operations & {'inventory_risk','purchase','inventory_scenarios'}:
        risk=r.require(r.service.analyze_inventory_risk(projection))
        raw.update({f'risk_{k}':v for k,v in risk.data.items()})
        stages.append(dict(operation='inventory_risk',status=risk.status.value,elapsed_seconds=risk.elapsed_seconds))
    if 'purchase' in operations:
        purchase=r.require(r.service.recommend_purchase(risk));raw.update({f'purchase_{k}':v for k,v in purchase.data.items()})
        stages.append(dict(operation='purchase',status=purchase.status.value,elapsed_seconds=purchase.elapsed_seconds));warnings=purchase.warnings;missing=purchase.missing
    data=select_tables(raw,scope)
    # 사업자/전체 요약은 선택된 상품에서 다시 집계: 일부 상품 필터와 전체 요약 혼합 방지.
    if 'risk_product' in data:
        p=data['risk_product'];agg=dict(shortage_products=('inventory_risk',lambda x:int(x.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda x:int(x.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum'))
        data['risk_business']=p.groupby(['scenario','business_id'],as_index=False).agg(**agg)
        data['risk_scenarios']=p.groupby('scenario',as_index=False).agg(**agg)
    result=forecast.child('web_inventory_analysis',status=Status.PARTIAL if 'purchase' in operations else Status.WARNING,data=data,warnings=warnings,missing=missing,policies={**projection.policies,'web_scope':scope,'forecast_dependency':provenance,'stages':stages,'actual_order_created':False})
    result.run_id=uuid.uuid4().hex
    return result,provenance,stages
