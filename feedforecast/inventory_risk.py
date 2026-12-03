# 학습 안내: 예상 재고의 미충족 수요와 안전재고 미달을 상품·사업자·시나리오로 요약한다.
# 학습 관점: 위험 분류 / kg 합계와 날짜 최소 / 순재고와 실제 부족.
"""40-2 위험 함수를 같은 요청 컨텍스트에 적용한다."""
import time
from . import _legacy
from .contracts import Status
from .exceptions import AnalysisError

# 성공한 projection과 설정을 받아 product/business/scenarios 표를 반환한다. 원 계산 context가 없으면 결과를 이어 만들지 않는다.
# 상품별 최저 순재고 합은 같은 날 전체 최저 순재고와 다를 수 있어 열 이름 의미를 그대로 확인한다.
def compute(projection,settings):
    started=time.monotonic()
    if not projection.succeeded or not all(k in projection._runtime for k in ['context','state','projection']):raise AnalysisError('INVENTORY_INPUT_MISSING','재고 계산 컨텍스트가 필요합니다.',Status.DATA_INSUFFICIENT)
    a=_legacy.inventory(settings.schema_path);ctx=projection._runtime['context'];state=projection._runtime['state'];d=projection._runtime['projection'];risk=a.risk(ctx,state,d)
    business=risk.groupby(['scenario','business_id']).agg(shortage_products=('inventory_risk',lambda x:int(x.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda x:int(x.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum'),min_net_sum_of_product_min_kg=('min_net_stock_kg','sum')).reset_index()
    scenarios=risk.groupby('scenario').agg(shortage_products=('inventory_risk',lambda x:int(x.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda x:int(x.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum')).reset_index()
    result=projection.child('analyze_inventory_risk',status=Status.WARNING,data=dict(product=risk.copy(deep=True),business=business,scenarios=scenarios),elapsed_seconds=time.monotonic()-started);result._runtime={**projection._runtime,'risk':risk};return result

