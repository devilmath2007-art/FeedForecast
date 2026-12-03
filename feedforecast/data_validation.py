# 학습 안내: 모델 입력과 재고 입력의 구조·상태·수량을 검증하는 공통 경계다.
# 학습 관점: PK/FK·NULL / 확정 시각 / 재고 마감.
"""기존 날짜·FK·사업자·수량 규칙을 공통 경계에서 적용한다."""
from . import _legacy
from .exceptions import AnalysisError
from .contracts import Status
from .data_loader import schema

# bundle과 스키마 설정을 받아 운영 normalize 결과 사전을 반환한다. 위반은 코드가 있는 AnalysisError다.
# 예측만이면 핵심5개, inventory=True이면22개 표와 재고 마감이 필요하다.
def validate(bundle,settings,*,inventory=False):
    import numpy as np
    e=_legacy.operational();required=list(schema(settings)) if inventory else e.TABLES
    absent=[t for t in required if t not in bundle.frames]
    if absent:raise AnalysisError('INPUT_MISSING','필수 자료 없음: '+str(absent),Status.DATA_INSUFFICIENT,{'tables':absent})
    spec=schema(settings)
    for t,state,timecol in [('orders','order_status','ordered_at'),('purchase_orders','purchase_order_status','ordered_at'),('receipts','receipt_status','received_at'),('shipments','shipment_status','shipped_at')]:
        if t in bundle.frames and state in bundle.frames[t]:
            d=bundle.frames[t]
            if timecol not in d:raise AnalysisError('SCHEMA_INVALID',t+'.'+timecol)
            if not d[state].isin(['DRAFT','CONFIRMED','CANCELLED']).all():raise AnalysisError('INVALID_STATUS',t+'.'+state)
            if d.loc[d[state]=='CONFIRMED',timecol].isna().any():raise AnalysisError('REQUIRED_VALUE_MISSING',t+' 확정 시각')
    for t in required:
        d=bundle.frames[t]
        for col,r in spec[t]['columns'].items():
            if col in d and r['type'].startswith('NUMBER') and ',' not in r['type']:
                from .value_types import integer_series
                integer_series(d[col],int(r['type'].split('(')[1].split(')')[0]),t+'.'+col)
        # 필수값·PK/FK·유한 수량을 검사하되 기존 DB 기본값 허용 계약을 유지한다. 식별자는 float 경유 없이 검증한다.
        if inventory:
            missing=set(spec[t]['columns'])-set(d)
            if missing:raise AnalysisError('SCHEMA_INVALID',t+' 컬럼 누락: '+str(sorted(missing)))
            for col,r in spec[t]['columns'].items():
                if r.get('nn') and 'default' not in r and d[col].isna().any():raise AnalysisError('REQUIRED_VALUE_MISSING',t+'.'+col)
                if r.get('pk') and (d[col].isna().any() or not d[col].is_unique):raise AnalysisError('DUPLICATE_OR_NULL_ID',t+'.'+col)
                if r.get('fk'):
                    target=r['fk'];key=next(k for k,v in spec[target]['columns'].items() if v.get('pk'))
                    if not d[col].dropna().isin(bundle.frames[target][key]).all():raise AnalysisError('FK_INVALID',t+'.'+col)
                if r['type'].startswith('NUMBER') and ',' in r['type'] and not np.isfinite(d[col].dropna().to_numpy(dtype=float)).all():raise AnalysisError('INVALID_QUANTITY',t+'.'+col)
    # 기존 정규화가 농가·상품 소속과 확정 주문 양수/소비 비음수 및 일별 중복을 추가 검사한다.
    n=e.normalize(bundle.frames,bundle.metadata)
    if inventory:
        if not bundle.metadata.get('inventory_coverage',{}).get('complete_through'):raise AnalysisError('INVENTORY_CLOSURE_UNKNOWN','재고 관련 마감 범위 없음',Status.DATA_INSUFFICIENT)
        positive={'purchase_order_items':'ordered_qty_kg','receipt_items':'received_qty_kg','shipment_items':'shipped_qty_kg'}
        for t,col in positive.items():
            if not bundle.frames[t][col].gt(0).all():raise AnalysisError('QUANTITY_INVALID',t+' 양수 수량 필요')
    return n
