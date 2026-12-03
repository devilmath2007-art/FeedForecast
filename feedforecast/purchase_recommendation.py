# 학습 안내: 검증된 위험 결과에서 공급 후보와7일 순수 kg 부분 권장량을 계산한다.
# 학습 관점: 부분 산정 / 최종량 NULL / 실제 발주와 분리.
"""40-3은 순수 kg 부분 산정이며 실제 발주 거래는 생성하지 않는다."""
import time
from . import _legacy
from .contracts import Status
from .exceptions import AnalysisError

# 위험 결과·설정에서 후보/권장/가상 입고 효과 비교 표를 담은 PARTIAL 결과를 반환한다.
# 검토기간·상품별 배수·MOQ·전체 보호기간 수요가 미확정이므로 최종 발주량을 확정하거나 거래를 만들지 않는다.
def compute(risk,settings):
    started=time.monotonic()
    if not risk.succeeded or 'risk' not in risk._runtime:raise AnalysisError('RISK_INPUT_MISSING','검증된 위험 분석 결과가 필요합니다.',Status.DATA_INSUFFICIENT)
    a=_legacy.inventory(settings.schema_path);rt=risk._runtime;rec,candidates,effects,comparison=a.recommend(rt['context'],rt['state'],rt['projection'],rt['risk'])
    result=risk.child('recommend_purchase',status=Status.PARTIAL,data=dict(recommendations=rec,candidates=candidates,projection_with_recommendation=effects,comparison=comparison),warnings=list(risk.warnings)+['운영 검토 주기·신규 상품 발주 단위·MOQ가 미확정이므로7일 부분량만 제공하며 최종 발주량은 확정하지 않습니다.','과거 기준일 분석을 오늘 즉시 실행할 발주 지시로 해석하지 않습니다.'],missing=['approved_review_period','supplier_order_multiple','minimum_order_quantity','full_protection_period_demand'],elapsed_seconds=time.monotonic()-started)
    result._runtime={};return result
