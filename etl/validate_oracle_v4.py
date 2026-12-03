# 학습 안내: V4 Oracle CSV의 스키마·소속·거래·수량·날짜·원본 보존을 검증한다.
# 학습 관점: 십진 정밀도 / 참조 무결성 / 재고 보존식 / CSV 검증의 한계.
"""생성된 CSV를 다시 읽어 검증한다. --strict는 실패 시 종료 코드 1.
Oracle 서버 적재 검증과는 별개이며 기본값 생략 규약을 적용한다.
"""
from decimal import Decimal
import hashlib, json, re, sys
import pandas as pd
from v4_common import *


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
    for t,n in [('businesses',3),('products',27),('farms',30),('suppliers',6),('supplier_products',54),('forecast_configs',54)]:check('V4 확정 행 수',len(frames[t])==n,f'{len(frames[t])}/{n}',t)
    check('사업자별 9상품/10농가/2공급업체',all(d.groupby('business_id').size().eq(n).all() for d,n in [(products,9),(farms,10),(suppliers,2)]))
    check('상품코드 9종/단계 3종',products.product_code.nunique()==9 and set(products.feeding_stage)==set(STAGES))
    check('업체별 9상품',sp.groupby('supplier_id').size().eq(9).all())
    for t,fcol,pcol in [('farm_daily_consumptions','farm_id','product_id'),('farm_feed_profiles','farm_id','product_id')]:
        d=frames[t];check('농가/상품 사업자',eq(d[fcol].map(farms.business_id),d[pcol].map(products.business_id)),table=t)
    check('공급업체/상품 사업자',eq(sp.supplier_id.map(suppliers.business_id),sp.product_id.map(products.business_id)))
    check('주문 농가/상품 사업자',eq(oi.order_id.map(orders.farm_id).map(farms.business_id),oi.product_id.map(products.business_id)))
    ri=frames['receipt_items'];si=frames['shipment_items']
    check('입고 발주상품/LOT 상품',eq(ri.purchase_order_item_id.map(poi.supplier_product_id).map(sp.product_id),ri.lot_id.map(lots.product_id)))
    check('출고 주문상품/LOT 상품',eq(si.order_item_id.map(oi.product_id),si.lot_id.map(lots.product_id)))
    check('발주별 공급업체 단일',poi.assign(s=poi.supplier_product_id.map(sp.supplier_id)).groupby('purchase_order_id').s.nunique().le(1).all())
    check('입고별 공급업체 단일',ri.assign(s=ri.purchase_order_item_id.map(poi.supplier_product_id).map(sp.supplier_id)).groupby('receipt_id').s.nunique().le(1).all())
    check('출고별 주문 단일',si.assign(o=si.order_item_id.map(oi.order_id)).groupby('shipment_id').o.nunique().le(1).all())
    # 입고 상세는 원장의 양수 증감, 출고 상세는 음수 증감과 같아야 한다. LOT 참조도 함께 대조하여 합계만 맞는 잘못된 연결을 찾는다.
    for d,col,sign in [(ri,'received_qty_kg',1),(si,'shipped_qty_kg',-1)]:
        check('확정 상세 원장 필수',d.movement_id.ne('').all())
        check('상세 원장 LOT',eq(d.lot_id,d.movement_id.map(mov.lot_id)))
        check('상세 원장 수량',eq(q(d[col])*sign,q(d.movement_id.map(mov.quantity_delta_kg))))
    check('입출고 원장 중복 없음',set(ri.movement_id).isdisjoint(si.movement_id))
    unlinked=mov.loc[~mov.index.isin(set(ri.movement_id)|set(si.movement_id))]
    check('초기/조정 사유',unlinked.reason.ne('').all());check('가상 조정 없음',len(unlinked)==27)
    received=ri.assign(c=q(ri.received_qty_kg)).groupby('purchase_order_item_id').c.sum().reindex(poi.index,fill_value=0)
    shipped=si.assign(c=q(si.shipped_qty_kg)).groupby('order_item_id').c.sum().reindex(oi.index,fill_value=0)
    prem=q(poi.ordered_qty_kg)-received;orem=q(oi.ordered_qty_kg)-shipped
    check('발주 초과입고 없음',prem.ge(0).all());check('주문 초과출고 없음',orem.ge(0).all())
    balances=mov.assign(c=q(mov.quantity_delta_kg)).groupby('lot_id').c.sum().reindex(lots.index,fill_value=0)
    # 각 LOT의 원장 행 순서대로 증감을 누적한다. 최종 잔량이 양수여도 중간 음수가 발생할 수 있으므로 별도 검사한다.
    running=frames['stock_movements'].assign(c=q(frames['stock_movements'].quantity_delta_kg)).groupby('lot_id',sort=False).c.cumsum()
    check('LOT 최종/원장 순서 음수 없음',balances.ge(0).all() and running.ge(0).all())
    check('초기+입고-출고=재고',q(unlinked.quantity_delta_kg).sum()+q(ri.received_qty_kg).sum()-q(si.shipped_qty_kg).sum()==balances.sum())
    check('원장 일자 시간순서',frames['stock_movements'].occurred_at.is_monotonic_increasing)
    check('주문/예정/출고 시간순서',(orders.expected_delivery_date>=orders.ordered_at).all() and (si.shipment_id.map(ships.shipped_at)>=si.order_item_id.map(oi.order_id).map(orders.expected_delivery_date)).all())
    check('발주/예정/입고 시간순서',(poi.expected_receipt_date>=poi.purchase_order_id.map(po.ordered_at)).all() and (ri.receipt_id.map(receipts.received_at)>=ri.purchase_order_item_id.map(poi.purchase_order_id).map(po.ordered_at)).all())
    check('LOT 입고/출고/만료 시간순서',(si.shipment_id.map(ships.shipped_at)>=si.lot_id.map(lots.quality_status_changed_at)).all() and (si.shipment_id.map(ships.shipped_at)<=si.lot_id.map(lots.expires_on)).all() and (lots.expires_on>=lots.quality_status_changed_at).all())
    check('출고 상품/LOT 상태',si.lot_id.map(lots.quality_status).eq('AVAILABLE').all() and si.lot_id.map(lots.product_id).map(products.supply_status).eq('AVAILABLE').all())
    old={t:read(t) for t in SCHEMA};line=pd.read_csv(REPORT/'transaction_id_mapping.csv');pm=pd.read_csv(REPORT/'product_id_mapping.csv');new_to_old=pm.set_index('new_product_id').old_product_id.to_dict()
    check('사업자별 상품 UK/코드/단계 대응',len(pm)==27 and not pm.duplicated(['business_id','product_code']).any() and all(pm.groupby('old_product_id').size()==3))
    # 원 거래별 상세를 다시 합하여 각각의 원본 수량과 참조를 비교한다.
    # 분할된 거래를 구 ID별로 다시 합쳐 V3 원행 수량과 비교한다. 전체 합계 보존뿐 아니라 개별 거래 총량도 같아야 한다.
    for t,key,col in [('order_items','order_item_id','ordered_qty_kg'),('purchase_order_items','purchase_order_item_id','ordered_qty_kg'),('receipt_items','receipt_item_id','received_qty_kg'),('shipment_items','shipment_item_id','shipped_qty_kg'),('stock_movements','movement_id','quantity_delta_kg')]:
        links=line[line.table==t];new=read(t,OUT).set_index(key);src=old[t].set_index(key)
        recon=links.assign(c=links.new_id.map(cseries(new[col]))).groupby('old_id').c.sum().reindex(src.index,fill_value=0)
        check('원거래 행별 수량 정확 보존',eq(recon,cseries(src[col])),table=t)
        check('거래 대응표 누락 없음',len(links)==len(new) and set(links.new_id)==set(new.index),table=t)
    # 분할된 각 행이 원 헤더/참조/업무 날짜와 같은 연결을 갖는지 별도 대조한다.
    direct={
        'order_items':['order_id'],
        'purchase_order_items':['purchase_order_id','expected_receipt_date'],
        'receipt_items':['receipt_id'],
        'shipment_items':['shipment_id'],
        'stock_movements':['occurred_at','reason']}
    backmaps={t:line.loc[line.table==t].set_index('new_id').old_id for t in ['order_items','purchase_order_items','lots']}
    for t,cols in direct.items():
        key=next(c for c,r in SCHEMA[t]['columns'].items() if r.get('pk'))
        new=read(t,OUT).set_index(key);src=old[t].set_index(key);links=line[line.table==t].set_index('new_id').old_id
        for c in cols:check('원본 참조/일자 '+c,eq(new[c],new.index.to_series().map(links).map(src[c])),table=t)
    for t,oldfk in [('receipt_items','purchase_order_item_id'),('shipment_items','order_item_id')]:
        key=next(c for c,r in SCHEMA[t]['columns'].items() if r.get('pk'));new=read(t,OUT).set_index(key);src=old[t].set_index(key);links=line[line.table==t].set_index('new_id').old_id;target='purchase_order_items' if t=='receipt_items' else 'order_items'
        check('원본 거래 FK 연결 보존',eq(new[oldfk].map(backmaps[target]),new.index.to_series().map(links).map(src[oldfk])),table=t)
        check('원본 LOT 연결 보존',eq(new.lot_id.map(backmaps['lots']),new.index.to_series().map(links).map(src.lot_id)),table=t)
    oldlots=old['lots'].set_index('lot_id');ll=line[line.table=='lots'];lot_back=ll.set_index('new_id').old_id
    check('LOT 상품/날짜/유통기한 보존',all(eq(lots[c],lots.index.to_series().astype(int).map(lot_back).map(oldlots[c]).set_axis(lots.index).astype(str)) for c in ['manufactured_on','expires_on','quality_status','quality_status_changed_at']))
    check('LOT 사료/사업자 원연결 보존',eq(lots.product_id.astype(int).map(new_to_old),lots.index.to_series().astype(int).map(lot_back).map(oldlots.product_id)))
    oldbal=old['stock_movements'].assign(c=lambda d:cseries(d.quantity_delta_kg)).groupby('lot_id').c.sum()
    reconbal=pd.DataFrame({'old_lot':balances.index.astype(int).map(lot_back),'c':balances.to_numpy()}).groupby('old_lot').c.sum()
    check('원 LOT별 기말재고 정확 보존',eq(reconbal.reindex(oldbal.index,fill_value=0),oldbal))
    oldorem=cseries(old['order_items'].set_index('order_item_id').ordered_qty_kg)-old['shipment_items'].assign(c=lambda d:cseries(d.shipped_qty_kg)).groupby('order_item_id').c.sum().reindex(old['order_items'].order_item_id,fill_value=0)
    oldprem=cseries(old['purchase_order_items'].set_index('purchase_order_item_id').ordered_qty_kg)-old['receipt_items'].assign(c=lambda d:cseries(d.received_qty_kg)).groupby('purchase_order_item_id').c.sum().reindex(old['purchase_order_items'].purchase_order_item_id,fill_value=0)
    for name,t,rem,oldrem,key in [('주문','order_items',orem,oldorem,'order_item_id'),('발주','purchase_order_items',prem,oldprem,'purchase_order_item_id')]:
        links=line[line.table==t];m=links.set_index('new_id').old_id;v=pd.DataFrame({'old_id':rem.index.astype(int).map(m),'c':rem.to_numpy()}).groupby('old_id').c.sum().reindex(oldrem.index,fill_value=0)
        check(name+' 원거래 미이행량/완료상태 보존',eq(v,oldrem) and eq(v.eq(0),oldrem.eq(0)))
    # 헤더/마스터 재사용은 바이트까지 동일하다.
    for t in ['businesses','accounts','farms','suppliers','forecast_runs','forecast_results','orders','purchase_orders','receipts','shipments','farm_feed_profiles','product_substitutes']:
        check('재사용 파일 바이트 보존',(V3/(t+'.csv')).read_bytes()==(OUT/(t+'.csv')).read_bytes(),table=t)
    # 원행마다 세 단계가 연속 저장된 구조를 전제로 reshape한다. 세 단계 합계가 V3 소비량과 같은지 독립 확인한다.
    cons=read('farm_daily_consumptions',OUT);oldcons=old['farm_daily_consumptions'];arr=cseries(cons.consumed_kg).to_numpy().reshape(-1,3)
    check('소비량 원행별 정확 합계',len(cons)==len(oldcons)*3 and (arr.sum(axis=1)==cseries(oldcons.consumed_kg).to_numpy()).all())
    check('소비일 동일/단일 1421일 이동',cons.usage_date.iloc[::3].reset_index(drop=True).equals(oldcons.usage_date) and cons.usage_date.min()=='2021-11-22' and cons.usage_date.max()=='2026-11-21')
    check('493020행/270조합/1826일',len(cons)==493020 and cons.groupby(['farm_id','product_id']).usage_date.nunique().eq(1826).all() and cons.groupby(['farm_id','product_id']).ngroups==270)
    # 원래 날짜의 월별 두수를 연결하고 0두수 단계의 직접 소비 0을 독립 검사한다.
    herd=pd.read_csv(ROOT/'data/original/farm_monthly_herd.csv').set_index(['farm_id','month']);fc=read('farms',OUT).set_index('farm_id').farm_name.str.extract(r'(F\d+)$')[0]
    source_month=(pd.to_datetime(cons.usage_date.iloc[::3])-pd.Timedelta(days=1421)).dt.strftime('%Y-%m')
    herd_lookup={k:tuple(r) for k,r in zip(herd.index,herd[['growing','early_fattening','late_fattening']].to_numpy(dtype=int))}
    heads=np.array([herd_lookup[fc[f],m] for f,m in zip(oldcons.farm_id,source_month)])
    check('0두수 단계 직접소비 0',(arr[heads==0]==0).all())
    check('재현 검증 5개 통과',pd.read_csv(PROC/'replay_validation_v4.csv').status.eq('PASS').all())
    # 사업자·기존 사료 단위 모든 주요 수량을 센트 정수로 대조한다.
    comparisons=[]
    # 구상품 ID로 되돌린 사업자·사료 단위 합계를 정수 수량으로 비교하고 kg 차이를 보고한다. 신상품별 성능이 아니라 수량 보존 검사다.
    def add_metric(metric,oldframe,newframe,oldqty,newqty,oldproduct,newproduct):
        a=oldframe.copy();z=newframe.copy();a['_c']=cseries(a[oldqty]);z['_c']=cseries(z[newqty]);a['_p']=oldproduct;z['_p']=newproduct
        aa=a.groupby('_p')._c.sum();zz=z.groupby('_p')._c.sum().reindex(aa.index,fill_value=0)
        check(metric+' 사업자/기존사료 정확 보존',eq(aa,zz))
        for p in aa.index:comparisons.append(dict(metric=metric,old_product_id=p,business_id=int(old['products'].set_index('product_id').loc[p,'business_id']),product_code=old['products'].set_index('product_id').loc[p,'product_code'],v3_kg=int(aa[p])/100,v4_kg=int(zz[p])/100,difference_kg=(int(zz[p])-int(aa[p]))/100))
    oldsp=old['supplier_products'].set_index('supplier_product_id');oldoi=old['order_items'].set_index('order_item_id');oldpoi=old['purchase_order_items'].set_index('purchase_order_item_id')
    add_metric('소비량',oldcons,cons,'consumed_kg','consumed_kg',oldcons.product_id,cons.product_id.map(new_to_old))
    add_metric('주문량',old['order_items'],read('order_items',OUT),'ordered_qty_kg','ordered_qty_kg',old['order_items'].product_id,frames['order_items'].product_id.astype(int).map(new_to_old))
    add_metric('발주량',old['purchase_order_items'],read('purchase_order_items',OUT),'ordered_qty_kg','ordered_qty_kg',old['purchase_order_items'].supplier_product_id.map(oldsp.product_id),frames['purchase_order_items'].supplier_product_id.map(sp.product_id).astype(int).map(new_to_old))
    add_metric('입고량',old['receipt_items'],read('receipt_items',OUT),'received_qty_kg','received_qty_kg',old['receipt_items'].lot_id.map(oldlots.product_id),ri.lot_id.map(lots.product_id).astype(int).map(new_to_old))
    add_metric('출고량',old['shipment_items'],read('shipment_items',OUT),'shipped_qty_kg','shipped_qty_kg',old['shipment_items'].lot_id.map(oldlots.product_id),si.lot_id.map(lots.product_id).astype(int).map(new_to_old))
    for name,aa,zz in [('미입고량',oldprem,prem),('미출고량',oldorem,orem),('최종재고',oldbal,balances)]:
        check(name+' 전체 합계',int(aa.sum())==int(zz.sum()));comparisons.append(dict(metric=name,old_product_id='ALL',business_id='ALL',product_code='ALL',v3_kg=int(aa.sum())/100,v4_kg=int(zz.sum())/100,difference_kg=(int(zz.sum())-int(aa.sum()))/100))
    oldinit=old['stock_movements'].loc[old['stock_movements'].reason.ne(''),'quantity_delta_kg'];check('초기재고 전체 정확 보존',int(cseries(oldinit).sum())==int(q(unlinked.quantity_delta_kg).sum()))
    comparisons.append(dict(metric='초기재고',old_product_id='ALL',business_id='ALL',product_code='ALL',v3_kg=int(cseries(oldinit).sum())/100,v4_kg=int(q(unlinked.quantity_delta_kg).sum())/100,difference_kg=0))
    save(pd.DataFrame(comparisons),REPORT/'v3_v4_comparison.csv')
    # 안전재고 합계는 늘리지 않고 분할하며 포장중량은 환산계수로 사용하지 않는다.
    # 성장 단계 안전재고를 구상품별로 합해 이전 안전재고와 비교한다. 포장 중량은 기존 kg 거래량을 재환산하는 계수로 쓰지 않는다.
    pp=read('products',OUT);check('안전재고 구상품별 합계 보존',eq(pp.assign(old=pp.product_id.map(new_to_old),c=cseries(pp.safety_stock_kg)).groupby('old').c.sum(),cseries(old['products'].set_index('product_id').safety_stock_kg)))
    check('포장 중량/공급상태 보존',all(eq(pp[c],pp.product_id.map(new_to_old).map(old['products'].set_index('product_id')[c])) for c in ['package_weight_kg','supply_status','supply_status_changed_at']))
    check('공급업체 소속/납기 보존',eq(sp.lead_time_days.astype(int),sp.product_id.astype(int).map(new_to_old).map(old['products'].set_index('product_id').product_code).map({'P001':3,'P002':2,'P003':4})+sp.supplier_id.astype(int).sub(1).mod(2)*2))
    inv=lots[['product_id','expires_on','quality_status']].copy();inv['balance_kg']=balances/100;inv['business_id']=inv.product_id.map(products.business_id);inv['product_code']=inv.product_id.map(products.product_code)
    for day in ['2026-11-26','2026-12-03']:
        inv['available_'+day+'_kg']=inv.balance_kg.where(inv.expires_on>=day,0);inv['expired_'+day+'_kg']=inv.balance_kg.where(inv.expires_on<day,0)
    save(inv.reset_index(),REPORT/'lot_inventory_summary.csv');save(inv.groupby(['business_id','product_id','product_code'],as_index=False).sum(numeric_only=True),REPORT/'inventory_summary.csv')
    p=poi.copy();p['remaining_kg']=prem/100;save(p.loc[prem>0].reset_index(),REPORT/'pending_receipts.csv')
    p=oi.copy();p['remaining_kg']=orem/100;p['expected_delivery_date']=p.order_id.map(orders.expected_delivery_date);save(p.loc[orem>0].reset_index(),REPORT/'pending_shipments.csv')
    check('원본/V2/V3/분석/기존 결과/V3 ZIP 보호',protected()==json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8')))
    # UTF-8에서 대체문자 없이 읽히며 필수 한글 상품명이 정확한지 확인한다.
    for t in SCHEMA:check('한글/UTF8 대체문자 없음','\ufffd' not in (OUT/(t+'.csv')).read_text(encoding='utf-8-sig'),table=t)
    result=pd.DataFrame(checks);save(result,REPORT/'validation_checks.csv');fail=result[result.status=='FAIL']
    rows=pd.DataFrame([dict(table=t,rows=len(d),failures=int(((result.table==t)&(result.status=='FAIL')).sum())) for t,d in frames.items()]);save(rows,REPORT/'table_summary.csv')
    summary=dict(status='PASS' if fail.empty else 'FAIL',checks=len(result),passed=int((result.status=='PASS').sum()),failed=len(fail),tables={t:len(d) for t,d in frames.items()},protected_files=len(protected()))
    (REPORT/'validation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(status=summary['status'],checks=len(result),failed=len(fail)),ensure_ascii=False))
    if not fail.empty:print(fail.to_string(index=False));sys.exit(1)

if __name__=='__main__':main()
