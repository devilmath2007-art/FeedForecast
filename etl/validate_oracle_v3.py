# 학습 안내: V3 Oracle CSV의 스키마·소속·거래·수량·날짜·원본 보존을 검증한다.
# 학습 관점: 십진 정밀도 / 참조 무결성 / 재고 보존식 / CSV 검증의 한계.
"""생성된 CSV를 다시 읽어 검증한다. --strict는 실패 시 종료 코드 1.
Oracle 서버 적재 검증과는 별개이며 기본값 생략 규약을 적용한다.
"""
from decimal import Decimal
import hashlib, json, re, sys
import pandas as pd
from v3_common import *


# 저장 CSV를 독립적으로 다시 읽어 검사 결과와 보고서를 작성한다. 실제 Oracle 제약조건 적용·적재 성공을 증명하는 검사는 아니다.
def main():
    REPORT.mkdir(parents=True,exist_ok=True)
    # 모든 컬럼을 문자열로 읽고 빈 문자열을 유지한다. 자료형 검사 전에 앞자리 0과 미입력 원문이 추론으로 바뀌는 것을 막는다.
    frames={t:pd.read_csv(OUT/(t+'.csv'),dtype=str,keep_default_na=False,encoding='utf-8-sig') for t in SCHEMA}
    checks=[]
    # 검사 이름·참/거짓·근거를 결과 행으로 모은다. 반환값 대신 누적 결과표로 전체 통과 여부를 판단한다.
    def check(name,ok,detail='',table='전체'):
        checks.append(dict(table=table,check=name,status='PASS' if bool(ok) else 'FAIL',detail=str(detail)))
    def num(t,c): return pd.to_numeric(frames[t][c])
    # 스키마 기본키로 참조 조회용 인덱스를 만든다. 이후 map을 연결해 농가·상품·공급업체의 소속과 거래 계보를 대조한다.
    def indexed(t,key=None):
        if key is None:key=next(c for c,r in SCHEMA[t]['columns'].items() if r.get('pk'))
        return frames[t].set_index(key)
    # kg 수량을 100배한 정수로 비교하여 소수 둘째 자리 합계의 부동소수 오차를 줄인다. 식별자 전체를 수치화하는 함수가 아니다.
    def q(s): return pd.to_numeric(s).mul(100).round().astype('int64')
    def eq(a,b): return bool((a.to_numpy()==b.to_numpy()).all())
    for t,spec in SCHEMA.items():
        d=frames[t];check('컬럼명/순서/개수',list(d)==list(spec['columns']),f'{len(d)}행, {len(d.columns)}열',t)
        check('UTF-8-SIG BOM',(OUT/(t+'.csv')).read_bytes().startswith(b'\xef\xbb\xbf'),table=t)
        for c,r in spec['columns'].items():
            values=d.loc[d[c]!='',c];typ=r['type']; missing=int((d[c]=='').sum())
            if r['nn']:
                check(f'NOT NULL {c}',missing==0 or 'default' in r,f'빈값 {missing}; 기본값 생략 허용={r.get("default", "없음")}',t)
            if r.get('pk') or r.get('unique'):check(f'UNIQUE {c}',not values.duplicated().any(),table=t)
            if r.get('fk'):
                target=r['fk'];pk=next(k for k,v in SCHEMA[target]['columns'].items() if v.get('pk'))
                check(f'FK {c} → {target}',values.isin(frames[target][pk]).all(),table=t)
            # NUMBER(p,s)는 정수부 최대 p−s자리와 소수부 s자리를 뜻한다. Decimal로 유한성·소수 자릿수·범위를 각각 검사한다.
            if typ.startswith('NUMBER'):
                m=re.match(r'NUMBER\((\d+)(?:,(\d+))?\)',typ);precision=int(m[1]);scale=int(m[2] or 0);bad=[]
                for x in values:
                    try:
                        dec=Decimal(x); scaled=dec*(10**scale)
                        if not dec.is_finite() or scaled!=scaled.to_integral_value() or abs(dec)>=Decimal(10)**(precision-scale):bad.append(x)
                    except Exception:bad.append(x)
                check(f'자료형/정밀도 {c}',not bad,f'오류 {len(bad)}',t)
            elif typ.startswith(('VARCHAR2','CHAR')):
                limit=int(re.search(r'\((\d+)',typ)[1]);check(f'문자 길이 {c}',values.str.len().le(limit).all(),table=t)
            elif typ.startswith(('DATE','TIMESTAMP')):
                dates=pd.to_datetime(values,errors='coerce');check(f'날짜 자료형 {c}',dates.notna().all(),table=t)
                if typ=='DATE':check(f'자정 {c}',(dates==dates.dt.normalize()).all(),table=t)
            if c=='is_active':check('활성 코드',values.isin(['Y','N']).all(),table=t)
        for uk in spec.get('unique',[]):check('복합 UK '+','.join(uk),not d.duplicated(uk).any(),table=t)
    allowed={('accounts','role'):['MASTER','BUSINESS'],('products','supply_status'):['AVAILABLE','BLOCKED'],('farm_feed_profiles','data_source'):['REPORTED','SIMULATED'],('farm_daily_consumptions','data_source'):['REPORTED','SIMULATED'],('purchase_orders','purchase_order_status'):['DRAFT','CONFIRMED','CANCELLED'],('receipts','receipt_status'):['DRAFT','CONFIRMED','CANCELLED'],('orders','order_status'):['DRAFT','CONFIRMED','CANCELLED'],('orders','data_source'):['ACTUAL','SIMULATED'],('shipments','shipment_status'):['DRAFT','CONFIRMED','CANCELLED'],('lots','quality_status'):['AVAILABLE','BLOCKED'],('forecast_configs','model_code'):['BASELINE','RANDOM_FOREST','LSTM'],('forecast_runs','training_data_source'):['ACTUAL','SIMULATED','MIXED'],('forecast_runs','run_status'):['RUNNING','SUCCEEDED','FAILED']}
    for (t,c),codes in allowed.items():check('CHECK '+c,frames[t][c].isin(codes).all(),table=t)
    # 상세 주문·발주·입출고는 양수, 안전재고·소비량은 0 허용이다. NULL·실제 0·양수 조건을 같은 규칙으로 처리하지 않는다.
    positive={'products':['package_weight_kg'],'purchase_order_items':['ordered_qty_kg'],'receipt_items':['received_qty_kg'],'order_items':['ordered_qty_kg'],'shipment_items':['shipped_qty_kg'],'forecast_configs':['horizon_days'],'forecast_runs':['applied_horizon_days']}
    nonnegative={'products':['safety_stock_kg'],'farms':['delivery_lead_days'],'supplier_products':['lead_time_days'],'farm_feed_profiles':['reported_stock_kg'],'farm_daily_consumptions':['consumed_kg'],'forecast_results':['predicted_demand_kg'],'forecast_runs':['evaluation_mae_kg','evaluation_rmse_kg']}
    for rules,positive_only in [(positive,True),(nonnegative,False)]:
        for t,cols in rules.items():
            for c in cols:
                s=pd.to_numeric(frames[t].loc[frames[t][c]!='',c]);check('CHECK 수량 '+c,(s>0 if positive_only else s>=0).all(),table=t)
    check('CHECK 원장 증감 0 금지',num('stock_movements','quantity_delta_kg').ne(0).all())
    for t,state,reason in [('products','supply_status','supply_block_reason'),('lots','quality_status','block_reason')]:
        d=frames[t];check('CHECK 차단 사유',(d.loc[d[state]=='BLOCKED',reason]!='').all(),table=t)
    accounts=frames['accounts'];check('CHECK 역할/사업자',(((accounts.role=='MASTER')&(accounts.business_id==''))|((accounts.role=='BUSINESS')&(accounts.business_id!=''))).all())
    for t,state,time in [('orders','order_status','ordered_at'),('purchase_orders','purchase_order_status','ordered_at'),('receipts','receipt_status','received_at'),('shipments','shipment_status','shipped_at')]:
        d=frames[t];check('CHECK 확정 시각',(d.loc[d[state]=='CONFIRMED',time]!='').all(),table=t)
    products=indexed('products');farms=indexed('farms');suppliers=indexed('suppliers');lots=indexed('lots');mov=indexed('stock_movements');orders=indexed('orders');oi=indexed('order_items');poi=indexed('purchase_order_items');sp=indexed('supplier_products');receipts=indexed('receipts');ships=indexed('shipments');po=indexed('purchase_orders')
    for t,n in [('businesses',3),('products',9),('farms',30),('suppliers',6),('supplier_products',18),('forecast_configs',18)]:check('확정 행 수',len(frames[t])==n,f'{len(frames[t])} / {n}',t)
    check('상품 종류 3종',products.product_code.nunique()==3 and products.product_name.nunique()==3)
    check('사업자별 상품 3/농가 10/공급업체 2',all((d.groupby('business_id').size()==n).all() and d.business_id.nunique()==3 for d,n in [(products,3),(farms,10),(suppliers,2)]))
    check('공급업체별 3종',(sp.groupby('supplier_id').size()==3).all())
    check('상품 ALL 및 포장 중량',products.feeding_stage.eq('ALL').all() and eq(pd.to_numeric(products.package_weight_kg),products.product_code.map({'P001':20,'P002':25,'P003':500})))
    for t,fcol,pcol in [('farm_daily_consumptions','farm_id','product_id'),('farm_feed_profiles','farm_id','product_id')]:
        d=frames[t];check('농가/상품 사업자 일치',eq(d[fcol].map(farms.business_id),d[pcol].map(products.business_id)),table=t)
    check('공급업체/상품 사업자 일치',eq(sp.supplier_id.map(suppliers.business_id),sp.product_id.map(products.business_id)))
    check('주문 농가/상품 사업자 일치',eq(oi.order_id.map(orders.farm_id).map(farms.business_id),oi.product_id.map(products.business_id)))
    ps=frames['product_substitutes'];check('대체 동일 사업자 및 자기참조 금지',eq(ps.product_id.map(products.business_id),ps.substitute_product_id.map(products.business_id)) and ps.product_id.ne(ps.substitute_product_id).all())
    check('발주별 공급업체 단일',poi.assign(supplier=poi.supplier_product_id.map(sp.supplier_id)).groupby('purchase_order_id').supplier.nunique().le(1).all())
    ri=frames['receipt_items'];si=frames['shipment_items']
    check('입고별 공급업체 단일',ri.assign(supplier=ri.purchase_order_item_id.map(poi.supplier_product_id).map(sp.supplier_id)).groupby('receipt_id').supplier.nunique().le(1).all())
    check('출고별 주문 단일',si.assign(order=si.order_item_id.map(oi.order_id)).groupby('shipment_id').order.nunique().le(1).all())
    check('입고 발주상품/LOT 상품 일치',eq(ri.purchase_order_item_id.map(poi.supplier_product_id).map(sp.product_id),ri.lot_id.map(lots.product_id)))
    check('출고 주문상품/LOT 상품 일치',eq(si.order_item_id.map(oi.product_id),si.lot_id.map(lots.product_id)))
    # 입고 상세는 원장의 양수 증감, 출고 상세는 음수 증감과 같아야 한다. LOT 참조도 함께 대조하여 합계만 맞는 잘못된 연결을 찾는다.
    for d,quantity,sign in [(ri,'received_qty_kg',1),(si,'shipped_qty_kg',-1)]:
        check('확정 상세 원장 필수',(d.movement_id!='').all())
        check('상세 원장 LOT 일치',eq(d.lot_id,d.movement_id.map(mov.lot_id)))
        check('상세 원장 수량 일치',eq(q(d[quantity])*sign,q(d.movement_id.map(mov.quantity_delta_kg))))
    check('입출고 원장 중복 사용 없음',set(ri.movement_id).isdisjoint(si.movement_id))
    unlinked=mov.loc[~mov.index.isin(set(ri.movement_id)|set(si.movement_id))];check('초기/조정 사유 필수',unlinked.reason.ne('').all())
    check('초기 원장 9행',len(unlinked)==9)
    received=ri.assign(c=q(ri.received_qty_kg)).groupby('purchase_order_item_id').c.sum().reindex(poi.index,fill_value=0)
    shipped=si.assign(c=q(si.shipped_qty_kg)).groupby('order_item_id').c.sum().reindex(oi.index,fill_value=0)
    prem=q(poi.ordered_qty_kg)-received;orem=q(oi.ordered_qty_kg)-shipped
    check('발주 초과입고 없음',prem.ge(0).all());check('주문 초과출고 없음',orem.ge(0).all())
    balances=mov.assign(c=q(mov.quantity_delta_kg)).groupby('lot_id').c.sum().reindex(lots.index,fill_value=0)
    # 각 LOT의 원장 행 순서대로 증감을 누적한다. 최종 잔량이 양수여도 중간 음수가 발생할 수 있으므로 별도 검사한다.
    running=frames['stock_movements'].assign(c=q(frames['stock_movements'].quantity_delta_kg)).groupby('lot_id',sort=False).c.cumsum()
    check('LOT 최종 음수 없음',balances.ge(0).all());check('LOT 원장 순서별 음수 없음',running.ge(0).all())
    check('초기+입고-출고=현재 재고',q(unlinked.quantity_delta_kg).sum()+q(ri.received_qty_kg).sum()-q(si.shipped_qty_kg).sum()==balances.sum())
    dates=pd.read_csv(REPORT/'date_checks.csv');check('모든 원본 업무일 단일 이동/요일/일별 건수',dates[['shift_ok','weekday_ok','daily_counts_ok']].all().all(),f'{len(dates)}개 날짜 컬럼')
    check('이동 전후 1826일',((pd.Timestamp('2022-12-31')-pd.Timestamp('2018-01-01')).days+1)==((pd.Timestamp(END)-pd.Timestamp(START)).days+1)==1826)
    fc=frames['farm_daily_consumptions'];check('소비기간/일별 건수',fc.usage_date.min()==START and fc.usage_date.max()==END and fc.groupby('usage_date').size().eq(90).all() and fc.usage_date.nunique()==1826)
    check('주문→납품예정 시간순서',(orders.expected_delivery_date>=orders.ordered_at).all())
    check('발주→입고예정 시간순서',(poi.expected_receipt_date>=poi.purchase_order_id.map(po.ordered_at)).all())
    check('발주→실제입고 시간순서',(ri.receipt_id.map(receipts.received_at)>=ri.purchase_order_item_id.map(poi.purchase_order_id).map(po.ordered_at)).all())
    check('주문→출고 및 요청일 시간순서',(si.shipment_id.map(ships.shipped_at)>=si.order_item_id.map(oi.order_id).map(orders.ordered_at)).all() and (si.shipment_id.map(ships.shipped_at)>=si.order_item_id.map(oi.order_id).map(orders.expected_delivery_date)).all())
    check('입고→출고 시간순서',(si.shipment_id.map(ships.shipped_at)>=si.lot_id.map(lots.quality_status_changed_at)).all())
    check('입고→유통기한',(lots.expires_on>=lots.quality_status_changed_at).all())
    manufactured=lots[lots.manufactured_on!=''];check('제조→유통기한',(manufactured.manufactured_on<=manufactured.expires_on).all(),'제조일 근거 없음: NULL 유지')
    check('출고 당시 유통기한',(si.shipment_id.map(ships.shipped_at)<=si.lot_id.map(lots.expires_on)).all())
    for t,orig,col,pairs in [('orders','customer_orders','order_id',[('order_date','ordered_at'),('requested_delivery_date','expected_delivery_date')]),('purchase_orders','purchase_orders','purchase_order_id',[('purchase_date','ordered_at')]),('receipts','receipts','receipt_id',[('receipt_date','received_at')]),('shipments','shipments','shipment_id',[('shipment_date','shipped_at')]),('stock_movements','stock_movements',None,[('movement_date','occurred_at')]),('farm_daily_consumptions','farm_daily_consumption',None,[('date','usage_date')])]:
        old=load(orig,'original' if orig=='farm_daily_consumption' else 'integrated');new=frames[t]
        for a,b in pairs:check('출력 업무일 +1421 '+b,eq(shift(old[a]),new[b]),table=t)
    old_o=load('customer_orders');old_po=load('purchase_orders');old_rc=load('receipts');old_sh=load('shipments');old_lo=load('lots');old_mv=load('stock_movements');old_co=load('farm_daily_consumption','original');old_cur=load('current_inventory')
    # 원본의 업무 완료 여부 및 모든 직접 참조를 숫자 ID 대응과 대조한다.
    old_lot_bal=old_mv.assign(g=(old_mv.quantity_change_kg*1000).round().astype('int64')).groupby('lot_id').g.sum()
    expected_lot=pd.Series([cents(old_lot_bal.get(lid,0)/1000) for lid in old_lo.lot_id])
    check('원본 LOT별 재고 반올림값 보존',eq(balances.reindex([str(i+1) for i in range(len(old_lo))]),expected_lot))
    check('완료/미출고 주문 건수 보존',eq(orem.eq(0),old_o.remaining_kg.eq(0)),f'미출고 {(orem>0).sum()}건')
    check('완료/미입고 발주 건수 보존',eq(prem.eq(0),old_po.remaining_kg.eq(0)),f'미입고 {(prem>0).sum()}건')
    order_lookup=dict(zip(old_o.order_id,[str(i+1) for i in range(len(old_o))]))
    po_lookup=dict(zip(old_po.purchase_order_id,[str(i+1) for i in range(len(old_po))]))
    lot_lookup=dict(zip(old_lo.lot_id,[str(i+1) for i in range(len(old_lo))]))
    check('원본 출고 주문/LOT 참조 보존',eq(si.order_item_id,old_sh.order_id.map(order_lookup)) and eq(si.lot_id,old_sh.lot_id.map(lot_lookup)))
    check('원본 입고 발주/LOT 참조 보존',eq(ri.purchase_order_item_id,old_rc.purchase_order_id.map(po_lookup)) and eq(ri.lot_id,old_rc.lot_id.map(lot_lookup)))
    check('원본 원장 LOT/행 순서 보존',eq(frames['stock_movements'].lot_id,old_mv.lot_id.map(lot_lookup)))
    check('출고 당시 상품/LOT 활성/품질',si.lot_id.map(lots.quality_status).eq('AVAILABLE').all() and si.lot_id.map(lots.product_id).map(products.supply_status).eq('AVAILABLE').all() and si.lot_id.map(lots.product_id).map(products.is_active).eq('Y').all())
    for folder in ['original','integrated']:
        for path in (OUT/'audit_shifted'/folder).glob('*.csv'):
            a=pd.read_csv(ROOT/'data'/folder/path.name,dtype=str,keep_default_na=False)
            z=pd.read_csv(path,dtype=str,keep_default_na=False)
            ordinary=[c for c in a if c!='date' and not c.endswith('_date')]
            check('날짜 감사본 비날짜 원본 보존',a[ordinary].equals(z[ordinary]),f'{folder}/{path.name}')
    assignment=pd.read_csv(REPORT/'supplier_reassignment.csv');policy=pd.read_csv(REPORT/'supplier_product_policy.csv')
    check('공급업체 재배정 소속 일치',assignment.business_id.eq(assignment.new_supplier_business).all())
    check('상품별 납기/발주 단위 보존',assignment.lead_time_days.eq(assignment.new_lead_time_days).all() and assignment.old_order_multiple_kg.eq(assignment.new_order_multiple_kg).all())
    check('기존 발주 ID/수량/연결 보존',eq(assignment.purchase_order_id,old_po.purchase_order_id) and eq(assignment.ordered_kg,old_po.ordered_kg) and assignment.receipt_movements_matched.all())
    check('예정입고 간격 보존',eq((pd.to_datetime(poi.expected_receipt_date)-pd.to_datetime(poi.purchase_order_id.map(po.ordered_at))).dt.days,old_po.lead_time_days))
    # 재고를 임의 보정하지 않는다. 둘째 자리 반올림/상세 배분에 의한 차이를 원본과 대조한다.
    comparisons=[]
    # 원본·변환 kg를 Decimal로 비교하여 반올림·출고 배분 차이를 기록한다. 차이를 숨기려고 재고를 임의 보정하지 않는다.
    def compare(label,a,b,scope='전체'):
        a=Decimal(str(a));b=Decimal(str(b));comparisons.append(dict(metric=label,scope=scope,v2_kg=str(a),v3_kg=str(b),difference_kg=str(b-a),cause='동일' if a==b else 'NUMBER(*,2) 정밀도 및 출고 상세 배분; 원본 보존'))
    # 원본 수량을 천분의 kg 정수 합계로 모은 뒤 kg로 돌린다. V3의 0.01kg 저장 정밀도와 구분하여 차이를 보고한다.
    def total(s):return Decimal(str(int((s*1000).round().sum())))/1000
    compare('소비량',total(old_co.consumption_kg),Decimal(int(q(fc.consumed_kg).sum()))/100)
    compare('주문량',total(old_o.ordered_kg),Decimal(int(q(oi.ordered_qty_kg).sum()))/100)
    compare('발주량',total(old_po.ordered_kg),Decimal(int(q(poi.ordered_qty_kg).sum()))/100)
    compare('입고량',total(old_rc.receipt_kg),Decimal(int(q(ri.received_qty_kg).sum()))/100)
    compare('출고량',total(old_sh.shipment_kg),Decimal(int(q(si.shipped_qty_kg).sum()))/100)
    compare('미입고량',total(old_po.remaining_kg),Decimal(int(prem.sum()))/100)
    compare('미출고량',total(old_o.remaining_kg),Decimal(int(orem.sum()))/100)
    compare('초기재고',total(old_mv.loc[old_mv.movement_type=='INITIAL','quantity_change_kg']),Decimal(int(q(unlinked.quantity_delta_kg).sum()))/100)
    compare('최종재고',total(old_cur.closing_stock_kg),Decimal(int(balances.sum()))/100)
    for p in ['P001','P002','P003']:
        compare('소비량',total(old_co.loc[old_co.product_id==p,'consumption_kg']),Decimal(int(q(fc.loc[fc.product_id.map(products.product_code)==p,'consumed_kg']).sum()))/100,p)
        compare('주문량',total(old_o.loc[old_o.product_id==p,'ordered_kg']),Decimal(int(q(oi.loc[oi.product_id.map(products.product_code)==p,'ordered_qty_kg']).sum()))/100,p)
    for b in ['B001','B002','B003']:
        compare('주문량',total(old_o.loc[old_o.business_id==b,'ordered_kg']),Decimal(int(q(oi.loc[oi.product_id.map(products.business_id)==str(int(b[1:])),'ordered_qty_kg']).sum()))/100,b)
    save(pd.DataFrame(comparisons),REPORT/'v2_v3_comparison.csv')
    # 거래별 원본과 변환 수량 차이도 남겨 전체 합계에 숨기지 않는다.
    rounding=[]
    for table,old,cold,cnew in [('farm_daily_consumptions',old_co,'consumption_kg','consumed_kg'),('order_items',old_o,'ordered_kg','ordered_qty_kg'),('purchase_order_items',old_po,'ordered_kg','ordered_qty_kg'),('receipt_items',old_rc,'receipt_kg','received_qty_kg'),('shipment_items',old_sh,'shipment_kg','shipped_qty_kg')]:
        original=(old[cold]*1000).round().astype('int64');new=q(frames[table][cnew])*10;diff=new-original
        check('수량 변환 행수/최대차',len(old)==len(frames[table]) and diff.abs().le(14 if table=='order_items' else 9 if table in ['shipment_items','farm_daily_consumptions'] else 5).all(),f'최대 {diff.abs().max()/1000:.3f}kg',table)
        rounding.extend(dict(table=table,source_row=i+1,old_kg=original.iloc[i]/1000,new_kg=new.iloc[i]/1000,difference_kg=diff.iloc[i]/1000) for i in range(len(old)) if diff.iloc[i]!=0)
    pd.DataFrame(rounding).to_csv(REPORT/'rounding_differences.csv',index=False,encoding='utf-8-sig',float_format='%.3f')
    inventory=lots[['product_id','lot_number','expires_on','quality_status']].copy();inventory['balance_kg']=balances/100;inventory['business_id']=inventory.product_id.map(products.business_id);inventory['product_code']=inventory.product_id.map(products.product_code)
    # 이 두 날짜는 고정된 마감 잔량에 유통기한·품질 조건을 적용하는 역사적 시나리오다. 이후 실거래나 미래 수요가 반영된 재고 예측은 아니다.
    for day in ['2026-11-26','2026-12-03']:
        good=(inventory.expires_on>=day)&inventory.quality_status.eq('AVAILABLE')&inventory.product_id.map(products.supply_status).eq('AVAILABLE')&inventory.product_id.map(products.is_active).eq('Y')
        inventory[f'available_{day}_kg']=inventory.balance_kg.where(good,0);inventory[f'expired_{day}_kg']=inventory.balance_kg.where(inventory.expires_on<day,0)
    save(inventory.reset_index(),REPORT/'lot_inventory_status.csv')
    summary=inventory.groupby(['business_id','product_id','product_code'],as_index=False).sum(numeric_only=True)
    summary['v2_closing_stock_kg']=[float(old_cur.loc[(old_cur.business_id==f'B{int(b):03d}')&(old_cur.product_id==p),'closing_stock_kg'].iloc[0]) for b,p in zip(summary.business_id,summary.product_code)]
    summary['difference_kg']=summary.balance_kg-summary.v2_closing_stock_kg
    summary['safety_stock_kg']=summary.product_id.map(products.safety_stock_kg).astype(float)
    for day in ['2026-11-26','2026-12-03']:
        summary[f'safety_shortage_{day}_kg']=(summary.safety_stock_kg-summary[f'available_{day}_kg']).clip(lower=0)
    summary.to_csv(REPORT/'inventory_summary.csv',index=False,encoding='utf-8-sig',float_format='%.3f')
    remaining=poi.copy();remaining['remaining_kg']=prem/100;remaining['overdue_2026-11-26']=remaining.expected_receipt_date<'2026-11-26';remaining['overdue_2026-12-03']=remaining.expected_receipt_date<'2026-12-03';save(remaining.loc[prem>0].reset_index(),REPORT/'pending_receipts.csv')
    pending=oi.copy();pending['remaining_kg']=orem/100;pending['expected_delivery_date']=pending.order_id.map(orders.expected_delivery_date);pending['overdue_2026-11-26']=pending.expected_delivery_date<'2026-11-26';pending['overdue_2026-12-03']=pending.expected_delivery_date<'2026-12-03';save(pending.loc[orem>0].reset_index(),REPORT/'pending_shipments.csv')
    # 원본 해시 검증은 원본과 분석 프로그램, 설계서 및 재사용 코드까지 포함한다.
    hashes=json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8'))
    check('V2/원본/분석/HWP/기존 ETL 보존',all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==v for p,v in hashes.items()),f'{len(hashes)}개 파일')
    check('보류 계정/대체/농가잔량/예측 실행·결과 빈 CSV',all(len(frames[t])==0 for t in ['accounts','product_substitutes','farm_feed_profiles','forecast_runs','forecast_results']))
    result=pd.DataFrame(checks);save(result,REPORT/'validation_checks.csv')
    failures=result[result.status=='FAIL'];rows=[]
    for t,d in frames.items():
        subset=result[result.table==t];rows.append(dict(table=t,rows=len(d),checks=len(subset),failures=int((subset.status=='FAIL').sum()),status='PASS' if not (subset.status=='FAIL').any() else 'FAIL'))
    save(pd.DataFrame(rows),REPORT/'table_summary.csv')
    status='CSV_CHECKS_PASSED' if failures.empty else 'CSV_CHECKS_FAILED'
    (REPORT/'validation_summary.json').write_text(json.dumps(dict(status=status,checks=len(result),passed=int((result.status=='PASS').sum()),failed=len(failures),supplier_reassigned=int(assignment.old_supplier_id.ne(assignment.new_supplier_id).sum()),inventory_kg=float(balances.sum()/100),available_2026_11_26_kg=round(float(inventory['available_2026-11-26_kg'].sum()),2),available_2026_12_03_kg=round(float(inventory['available_2026-12-03_kg'].sum()),2)),ensure_ascii=False,indent=2),encoding='utf-8')
    report=['# Oracle V3 실제 CSV 검증 보고서','',f'- 결과: {status}',f'- 검증 {len(result)}개: 통과 {(result.status=="PASS").sum()} / 실패 {len(failures)}','- Oracle 접속/DDL 실행/적재는 수행하지 않음. CSV 빈 기본값은 INSERT 컬럼 생략 규약으로 검증.','', '## 테이블별 실제 행 수','', '| 테이블 | 행 수 | 상태 |','|---|---:|---|']
    report += [f'| {r["table"]} | {r["rows"]:,} | {r["status"]} |' for r in rows]
    report += ['', '## 오류 및 해결 상태','']
    report += ['검증 오류 없음. Oracle 실제 적재 검증은 미실시.'] if failures.empty else [f'- {r.table}: {r.check}: {r.detail} (미해결)' for r in failures.itertuples()]
    report += ['', '## 주요 수량 비교 (kg)','', '| 항목 | V2 | V3 | 차이 |','|---|---:|---:|---:|']
    report += [f'| {x["metric"]} | {x["v2_kg"]} | {x["v3_kg"]} | {x["difference_kg"]} |' for x in comparisons if x['scope']=='전체']
    report += ['', '## 공급업체 정책', '',f'- 공급업체 6행, 공급상품 18행. 발주 {len(assignment)}건 중 {assignment.old_supplier_id.ne(assignment.new_supplier_id).sum()}건 공급업체 재배정.', '- 기존 상품별 1차/2차 업체 선택을 새 소속 업체의 1차/2차에 대응. 3/5일, 2/4일, 4/6일 및 발주 배수 1000/2000/2000kg 보존.', '- supplier_reassignment.csv에 발주별 기존/신규 업체, 사업자, 납기, 발주 배수, 입고/LOT 연결 기록. 수량의 2자리 표현 변경은 공급업체 재배정과 별개.', '', '## 날짜 및 유통기한', '', '- 2018-01-01~2022-12-31 → 2021-11-22~2026-11-21. +1421일(203주), 1826일 유지.', '- 날짜 간격/요일/행 수/거래 순서 보존. 월/계절 경계는 변경됨. 모형화된 월별 수요를 현재 계절의 실제 수요로 해석하면 안 됨.', '- 원본은 만료를 모델링하지 않았음. V3 모의 보관기한: 볏짚 365일, 배합사료 180일, 사일리지 365일(입고일부터). 법정·실측 유통기한이 아니며 제품 보관조건을 확정한 운영 기준 아님.', '- 제조일은 근거 없어 NULL. 품질 상태 AVAILABLE은 기존 무차단 시뮬레이션 가정의 초기값. 기존 만료 기록은 없음. 유통기한만 연장하거나 재고를 추가하지 않음.', '- 유통기한 당일 포함( expires_on >= 기준일 ) 가정. 실제 당일 출고 정책은 팀 확정 필요.', '- 두 기준일 재고는 2026-11-21 마감 수량을 고정한 시나리오. 이후 실거래/미래 입고/예측 소비를 생성하지 않았으므로 실제 미래 재고를 뜻하지 않음.', '', '## 기준일 재고', '', '| 기준일 | 전체 재고 kg | 가용 kg | 만료 kg |','|---|---:|---:|---:|']
    report += [f'| {day} | {balances.sum()/100:.2f} | {inventory[f"available_{day}_kg"].sum():.2f} | {inventory[f"expired_{day}_kg"].sum():.2f} |' for day in ['2026-11-26','2026-12-03']]
    report += ['', f'- 만료 LOT(잔량 0 포함): 2026-11-26 {(lots.expires_on<"2026-11-26").sum()}개, 2026-12-03 {(lots.expires_on<"2026-12-03").sum()}개. 해당 LOT 잔량 합계는 위 만료 kg 참조.', f'- 미입고 {(prem>0).sum()}건 {prem.sum()/100:.2f}kg, 미출고 {(orem>0).sum()}건 {orem.sum()/100:.2f}kg. 기준일 이전 약속일은 지연 건으로 확인해야 하며 이번 변환에서 예정일을 변경하지 않음.']
    report += ['', '- 사업자·상품별 안전재고 부족량은 inventory_summary.csv 참조. 미입고/미출고 약속일 경과는 pending_*.csv로 보고하며 임의로 예정일을 뒤로 미루지 않음.', '', '## 보류 및 팀 협의', '', '- accounts: 비밀번호 정책/해시 미확정으로 0행. 평문/임의 해시 없음.', '- product_substitutes: 검증된 관계 없음으로 0행.', '- farm_feed_profiles: 농가 보고 재고 없음으로 0행. 0kg를 임의 생성하지 않음.', '- forecast_runs/results: 실행 전 0행. 모델 개발/실행 없음.', '- 상품 설정은 사용자 승인 모의값: feeding_stage ALL, 포장 중량 20/25/500kg. 원 거래 kg에 곱하거나 나누지 않음.', '- LOT 원본은 제조 단위가 아닌 입고 단위. 제조 단위 추적 자료 확보 전 실물 제조 LOT라고 해석하지 말 것.', '- 소수 둘째 자리 제약으로 수량을 비트 단위까지 동일하게 보존할 수 없음. 소비량은 사업자/상품 합계를 보존하는 최대 잔여 배분, 출고는 각 행 절사/올림 범위 안의 정수 센트 흐름 배분을 사용. 주문량은 배분 출고+원본 미출고량의 2자리 표현값. 초기/입고는 HALF_UP, LOT 기말재고는 원본의 HALF_UP 값으로 보존. 최대 행별 차이와 원본 비교를 rounding_differences.csv에 공개. 센트 흐름 배분으로 완료 주문과 소진 LOT의 상태를 보존함. 원본 수량은 변경하지 않음.', '- 실제 Oracle 버전/최종 DDL/IDENTITY 및 기본값 처리/유통기한 당일 기준을 팀에서 확인 후 적재.']
    report += ['', '## 파일 목록과 후속 작업', '', '- 전체 생성/재사용 파일 목록 및 SHA-256: reports/output_manifest.csv. 기존 businesses.csv는 검증 후 재사용이며 기존 사업자 ETL과 analysis는 수정하지 않음.', '- 실행 방법·생성 기준: ../README.md. 컬럼 대응·ID 대응·원본 프로파일·수량 비교·날짜 이동·재고 상태의 CSV 상세자료를 함께 제공.', '- Oracle 입력 순서/기본값/IDENTITY 충돌 방지 전략: oracle_load_order.md.', '- 다음 작업은 최종 DDL/적재 도구를 확정하고 별도 테스트 스키마에서 기본값 생략·명시 ID 입력·자동 채번 동기화 및 실제 제약 검증. 이번 작업에서는 실행하지 않음.']
    (REPORT/'validation_report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    metadata_path=REPORT/'build_metadata.json'
    if metadata_path.exists():
        metadata=json.loads(metadata_path.read_text(encoding='utf-8'));metadata['status']=status
        metadata_path.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    outputs=[]
    for base in [OUT,ROOT/'etl']:
        for path in sorted(base.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts or path.name in ['output_manifest.csv','01_business_transform.py']:continue
            outputs.append(dict(path=str(path.relative_to(ROOT)),action='기존 검증 재사용' if path==OUT/'businesses.csv' else '신규 생성/재실행 덮어쓰기',bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    save(pd.DataFrame(outputs),REPORT/'output_manifest.csv')
    print(json.dumps(dict(status=status,checks=len(result),failed=len(failures)),ensure_ascii=False))
    if not failures.empty: print(failures.to_string(index=False))
    if '--strict' in sys.argv and not failures.empty:sys.exit(1)

if __name__=='__main__': main()
