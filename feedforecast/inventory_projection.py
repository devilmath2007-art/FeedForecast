# 학습 안내: 검증된 같은 입력 예측과 재고 마감을 연결해 시나리오별7일 재고를 계산한다.
# 학습 관점: 예측 재사용 / 별도 재고 마감 / 가용/장부·FEFO.
"""40-1 계산 함수를 호출하며 파일/보고서 생성은 하지 않는다."""
import copy,time
from . import _legacy
from .contracts import Status
from .data_loader import demand_identity
from .data_validation import validate
from .exceptions import AnalysisError

WARNINGS=['설계 MAX는 총수요 근사이며 신규 예측주문과 기존 미출고의 독립 수요 합산 시나리오를 함께 검토합니다.','등록/변경 이력과 미래 LOT 품질·유통기한이 부족해 시점 스냅샷/가용성 가정을 사용합니다.','지연 미입고는 BASE에서 제외하며 지연 납품 다음날 처리는 분석 가정입니다.']

# bundle·성공한 forecast·설정을 받아 가용재고/미입고/미출고/일별표를 담은 결과를 반환한다.
# demand_input_id가 다르면 다른 자료의 예측이므로 거부한다. 재고 공통 기준일도 예측 기준일과 같아야 한다.
def compute(bundle,forecast,settings):
    started=time.monotonic();validate(bundle,settings,inventory=True)
    if not forecast.succeeded:raise AnalysisError('FORECAST_UNAVAILABLE','실패한 예측으로 재고를 계산할 수 없습니다.',Status.DATA_INSUFFICIENT)
    if forecast.policies.get('demand_input_id')!=demand_identity(bundle):raise AnalysisError('INPUT_VERSION_MISMATCH','예측과 현재 주문/소비 데이터 식별정보가 다릅니다.')
    a=_legacy.inventory(settings.schema_path);model=copy.deepcopy(forecast._runtime.get('model_metadata'))
    if model is None:raise AnalysisError('MODEL_METADATA_MISSING','기존 예측 재사용에는 모델 메타데이터가 필요합니다.',Status.MODEL_UNAVAILABLE)
    ctx=a.context(bundle.frames,forecast.data['product'],forecast.data['farm'],model,bundle.metadata)
    if str(ctx['base'].date())!=forecast.forecast_base_date:raise AnalysisError('FORECAST_BASE_MISMATCH','수요와 재고 기준일 불일치')
    state=a.current_and_pending(ctx);frames=[];expiry=[];shift=[]
    # 각 시나리오는 같은 현재 상태에서 계산한다. 품질·유통기한·지연 회수·MAX 수요는 분석 가정이므로 WARNING을 유지한다.
    for scenario in settings.scenarios:
        if scenario not in a.SCENARIOS:raise AnalysisError('SCENARIO_UNSUPPORTED',scenario)
        d,ex,outside=a.project(ctx,state,scenario);frames.append(d);ex['scenario']=scenario;expiry.append(ex)
        if len(outside):shift.append(outside)
    import pandas as pd
    projection=pd.concat(frames,ignore_index=True)
    result=forecast.child('project_inventory',status=Status.WARNING,data_id=bundle.data_id,data=dict(lot_balance=state['lots'].copy(deep=True),available=state['available'].copy(deep=True),expected_receipts=state['pending'].copy(deep=True),pending_shipments=state['backlog'].copy(deep=True),daily=projection.copy(deep=True),expiry=pd.concat(expiry,ignore_index=True),shipping_conversion=pd.concat(shift,ignore_index=True) if shift else pd.DataFrame()),warnings=list(WARNINGS),policies={**forecast.policies,'scenarios':list(settings.scenarios),'expiry_day_inclusive':True,'lot_allocation':'FEFO_ANALYSIS_ASSUMPTION','demand_policy':'BASE_MAX','same_day_arrival_before_demand':True},elapsed_seconds=time.monotonic()-started)
    result._runtime=dict(context=ctx,state=state,projection=projection);return result
