# 학습 안내: V3 총량과 거래 계보를 보존하면서 사료를 세 성장 단계 상품으로 나눈다.
# 학습 관점: 성장 단계 기여 / 총량 보존 / LOT 역산 / 0kg 상세 제외.
"""V3 수량을 센트 단위로 정확히 보존하여 성장 단계 27상품으로 확장한다."""
from collections import defaultdict
import shutil,json
from v4_common import *
from replay_original_v4 import replay


# 기존 파일 보호→원본 생성 기여 재현→소비·주문 배분→LOT·입출고·원장 연결→감사 대응표 저장 순서다. 이번 주석 작업에서는 호출하지 않는다.
def main():
    before=protect();raw_stage=replay();src={t:read(t) for t in SCHEMA};frames={};lineage=[];rounding=[]
    def emit(t,d):frames[t]=table(t,d)
    def copy(t):shutil.copyfile(V3/(t+'.csv'),OUT/(t+'.csv'));frames[t]=src[t].copy()
    for t in ['businesses','accounts','farms','suppliers','forecast_runs','forecast_results','orders','purchase_orders','receipts','shipments','product_substitutes','farm_feed_profiles']:copy(t)
    oldp=src['products'].set_index('product_id');farms=src['farms'].set_index('farm_id');orders=src['orders'].set_index('order_id');oi=src['order_items'].set_index('order_item_id')
    # 원상품 ID와 성장 단계 인덱스의 조합으로 새 상품 ID를 만든다. 원본 농가 코드는 농가명 끝의 코드와 연결한다.
    pmap={(int(p),s):(int(p)-1)*3+s+1 for p in oldp.index for s in range(3)}
    farm_codes=farms.farm_name.str.extract(r'(F\d+)$')[0].to_dict()
    products=[];mapping=[]
    # 안전재고는 최초 30일의 사업자/사료별 성장 단계 소비 기여로 배분한다.
    stage_weights=defaultdict(lambda:np.zeros(3))
    cons=src['farm_daily_consumptions'];cons_alloc={};accum=defaultdict(lambda:np.zeros(3,dtype='int64'))
    order_lookup={};order_alloc={};consrows=[]
    for r in src['order_items'].itertuples():
        o=orders.loc[r.order_id];order_lookup[int(o.farm_id),int(r.product_id),str(o.ordered_at)]=int(r.order_item_id)
    for r in cons.itertuples():
        p=int(r.product_id);date=str(r.usage_date);original_date=(pd.Timestamp(date)-pd.Timedelta(days=1421)).strftime('%Y-%m-%d')
        # 이동 날짜를 1,421일 되돌린 키로 원본 단계별 생성 기여를 찾는다. 총 소비 kg는 그대로 두고 세 단계 상대 기여로 나눈다.
        w=raw_stage[original_date,farm_codes[r.farm_id],oldp.loc[p,'product_code']]
        total=cents(r.consumed_kg);parts=allocate(total,w);cons_alloc[int(r.consumption_id)]=parts
        if original_date<='2018-01-30':stage_weights[p]+=w
        for s,amount in enumerate(parts):
            row=r._asdict();row.pop('Index',None);row.update(consumption_id=len(consrows)+1,product_id=pmap[p,s],consumed_kg=int(amount)/100);consrows.append(row)
            exact=total*w[s]/w.sum() if w.sum() else 0
            rounding.append(dict(table='farm_daily_consumptions',old_id=r.consumption_id,stage=STAGES[s],exact_cents=exact,allocated_cents=int(amount),difference_cents=amount-exact))
        key=(int(r.farm_id),p);accum[key]+=parts
        item=order_lookup.get((key[0],p,date))
        if item is not None:
            # 직전 주문 이후 누적된 단계별 소비 배분을 가중치로 원주문을 분할하고 누적값을 초기화한다. 소비량과 주문량은 같은 값으로 대체하지 않는다.
            order_alloc[item]=allocate(cents(oi.loc[item,'ordered_qty_kg']),accum[key]);accum[key]=np.zeros(3,dtype='int64')
    assert len(order_alloc)==len(oi),'원본 소비기간과 주문 연결 누락'
    emit('farm_daily_consumptions',consrows)
    for p,row in oldp.iterrows():
        # 안전재고 총량도 초기 단계 기여로 나눈다. 세 상품에 기존 안전재고를 각각 복사하여 합계를 세 배로 만들지 않는다.
        safe=allocate(cents(row.safety_stock_kg),stage_weights[int(p)])
        for s in range(3):
            r=row.to_dict();r.update(product_id=pmap[int(p),s],product_code=f'{row.product_code}-{SUFFIX[s]}',product_name=f'{LABEL[s]}용 {row.product_name}',feeding_stage=STAGES[s],safety_stock_kg=int(safe[s])/100);products.append(r)
            mapping.append(dict(business_id=row.business_id,old_product_id=p,old_product_code=row.product_code,new_product_id=r['product_id'],product_code=r['product_code'],product_name=r['product_name'],feeding_stage=STAGES[s],package_weight_kg=row.package_weight_kg,safety_stock_kg=r['safety_stock_kg']))
    emit('products',products);save(pd.DataFrame(mapping),REPORT/'product_id_mapping.csv')
    # 주문 상세를 나누고 동일 원주문의 출고를 남은 단계별 주문 한도 안에서 배분한다.
    item_rows=[];oimap={}
    for r in src['order_items'].itertuples():
        for s,amount in enumerate(order_alloc[r.order_item_id]):
            if not amount:continue
            new=len(item_rows)+1;oimap[r.order_item_id,s]=new
            item_rows.append(dict(order_item_id=new,order_id=r.order_id,product_id=pmap[r.product_id,s],ordered_qty_kg=int(amount)/100))
            lineage.append(dict(table='order_items',old_id=r.order_item_id,new_id=new,stage=STAGES[s],quantity_cents=int(amount)))
    emit('order_items',item_rows)
    # 출고를 단계별 남은 주문 한도에 맞춰 나누고 차감한다. 양수 제약이 있는 상세는 배분값 0인 단계를 건너뛴다.
    remaining={k:v.copy() for k,v in order_alloc.items()};shipment_alloc={};lot_out=defaultdict(lambda:np.zeros(3,dtype='int64'))
    for r in src['shipment_items'].itertuples():
        total=cents(r.shipped_qty_kg);cap=remaining[r.order_item_id];parts=allocate(total,cap)
        assert (parts<=cap).all();remaining[r.order_item_id]-=parts;shipment_alloc[r.shipment_item_id]=parts;lot_out[r.lot_id]+=parts
    # LOT 입고를 독립 가정으로 나누지 않는다. 실제 배분 출고+원 LOT 잔량으로 역산한다.
    movements=src['stock_movements'];mv_byid=movements.set_index('movement_id');lot_balance=movements.assign(c=cseries(movements.quantity_delta_kg)).groupby('lot_id').c.sum()
    lot_initial=movements[movements.quantity_delta_kg.astype(float)>0].assign(c=lambda d:cseries(d.quantity_delta_kg)).groupby('lot_id').c.sum()
    lot_alloc={};lot_residual={};lmap={};lotrows=[]
    for r in src['lots'].itertuples():
        # 각 LOT의 단계별 유입=배분 출고 누계+배분 최종 잔량으로 역산한다. 입고를 독립 비율로 나누면 출고 단계와 연결되지 않을 수 있다.
        residual=allocate(int(lot_balance.get(r.lot_id,0)),stage_weights[int(r.product_id)])
        parts=lot_out[r.lot_id]+residual;assert parts.sum()==lot_initial[r.lot_id]
        lot_alloc[r.lot_id]=parts;lot_residual[r.lot_id]=residual
        for s,amount in enumerate(parts):
            if not amount:continue
            new=len(lotrows)+1;lmap[r.lot_id,s]=new;row=r._asdict();row.pop('Index',None)
            row.update(lot_id=new,product_id=pmap[r.product_id,s],lot_number=f'{r.lot_number}-{SUFFIX[s]}');lotrows.append(row)
            lineage.append(dict(table='lots',old_id=r.lot_id,new_id=new,stage=STAGES[s],quantity_cents=int(amount)))
    emit('lots',lotrows)
    # 입고 상세의 단계 수량은 해당 LOT의 실제 유입으로 확정한다.
    receipt_alloc={r.receipt_item_id:lot_alloc[r.lot_id] for r in src['receipt_items'].itertuples()}
    po_received=defaultdict(lambda:np.zeros(3,dtype='int64'))
    for r in src['receipt_items'].itertuples():po_received[r.purchase_order_item_id]+=receipt_alloc[r.receipt_item_id]
    sp=src['supplier_products'].set_index('supplier_product_id');po_alloc={};poimap={};po_rows=[]
    sp_rows=[];spmap={}
    for old,row in sp.iterrows():
        for s in range(3):
            new=len(sp_rows)+1;spmap[old,s]=new;r=row.to_dict();r.update(supplier_product_id=new,product_id=pmap[int(row.product_id),s]);sp_rows.append(r)
    emit('supplier_products',sp_rows)
    for r in src['purchase_order_items'].itertuples():
        total=cents(r.ordered_qty_kg);received=po_received[r.purchase_order_item_id];p=int(sp.loc[r.supplier_product_id,'product_id'])
        # 발주는 이미 연결된 단계별 입고 수량을 먼저 확보하고 미입고 잔량만 추가 배분한다. 단계별 발주량이 원상품 발주 배수와 같다는 가정은 하지 않는다.
        parts=received+allocate(int(total-received.sum()),stage_weights[p]);po_alloc[r.purchase_order_item_id]=parts
        for s,amount in enumerate(parts):
            if not amount:continue
            new=len(po_rows)+1;poimap[r.purchase_order_item_id,s]=new
            po_rows.append(dict(purchase_order_item_id=new,purchase_order_id=r.purchase_order_id,supplier_product_id=spmap[r.supplier_product_id,s],ordered_qty_kg=int(amount)/100,expected_receipt_date=r.expected_receipt_date))
            lineage.append(dict(table='purchase_order_items',old_id=r.purchase_order_item_id,new_id=new,stage=STAGES[s],quantity_cents=int(amount)))
    emit('purchase_order_items',po_rows)
    # 원장 참조를 구원장 ID+성장단계로 일관되게 확장한다.
    # 구원장 ID와 성장 단계로 새 원장·상세·LOT 참조를 일관되게 확장한다. 수량 부호와 멱등 키도 같은 분할을 따라간다.
    receipt_mv={r.movement_id:receipt_alloc[r.receipt_item_id] for r in src['receipt_items'].itertuples()}
    shipment_mv={r.movement_id:shipment_alloc[r.shipment_item_id] for r in src['shipment_items'].itertuples()}
    mrows=[];mmap={}
    for r in movements.itertuples():
        parts=receipt_mv.get(r.movement_id)
        if parts is None:parts=shipment_mv.get(r.movement_id)
        if parts is None:parts=lot_alloc[r.lot_id]
        sign=1 if float(r.quantity_delta_kg)>0 else -1
        assert parts.sum()==abs(cents(r.quantity_delta_kg))
        for s,amount in enumerate(parts):
            if not amount:continue
            new=len(mrows)+1;mmap[r.movement_id,s]=new
            mrows.append(dict(movement_id=new,lot_id=lmap[r.lot_id,s],quantity_delta_kg=sign*int(amount)/100,idempotency_key=f'V4:{r.movement_id}:{SUFFIX[s]}',reason=r.reason,occurred_at=r.occurred_at))
            lineage.append(dict(table='stock_movements',old_id=r.movement_id,new_id=new,stage=STAGES[s],quantity_cents=sign*int(amount)))
    emit('stock_movements',mrows)
    rrows=[]
    for r in src['receipt_items'].itertuples():
        for s,amount in enumerate(receipt_alloc[r.receipt_item_id]):
            if not amount:continue
            new=len(rrows)+1;rrows.append(dict(receipt_item_id=new,receipt_id=r.receipt_id,purchase_order_item_id=poimap[r.purchase_order_item_id,s],lot_id=lmap[r.lot_id,s],received_qty_kg=int(amount)/100,movement_id=mmap[r.movement_id,s]))
            lineage.append(dict(table='receipt_items',old_id=r.receipt_item_id,new_id=new,stage=STAGES[s],quantity_cents=int(amount)))
    emit('receipt_items',rrows)
    srows=[]
    for r in src['shipment_items'].itertuples():
        for s,amount in enumerate(shipment_alloc[r.shipment_item_id]):
            if not amount:continue
            new=len(srows)+1;srows.append(dict(shipment_item_id=new,shipment_id=r.shipment_id,order_item_id=oimap[r.order_item_id,s],lot_id=lmap[r.lot_id,s],shipped_qty_kg=int(amount)/100,movement_id=mmap[r.movement_id,s]))
            lineage.append(dict(table='shipment_items',old_id=r.shipment_item_id,new_id=new,stage=STAGES[s],quantity_cents=int(amount)))
    emit('shipment_items',srows)
    config=[]
    for r in src['forecast_configs'].itertuples():
        for s in range(3):
            row=r._asdict();row.pop('Index',None);row.update(config_id=len(config)+1,product_id=pmap[r.product_id,s]);config.append(row)
    emit('forecast_configs',config)
    # 원거래→새 거래의 단계별 0.01kg 수량과 반올림 차이를 감사 자료로 남긴다. 변환 결과가 실제 업무 거래나 새 수요 예측을 의미하지는 않는다.
    save(pd.DataFrame(lineage),REPORT/'transaction_id_mapping.csv')
    save(pd.DataFrame(rounding),REPORT/'rounding_differences.csv','%.8f')
    # 원본 날짜의 성장 단계별 생성 기여를 사용한 배분 근거를 기록한다.
    save(pd.DataFrame([dict(old_product_id=p,**{STAGES[i]:float(w[i]) for i in range(3)}) for p,w in stage_weights.items()]),REPORT/'allocation_weights.csv','%.10f')
    assert protected()==before
    print(json.dumps({'tables':{t:len(d) for t,d in frames.items()},'protected_files':len(before)},ensure_ascii=False))

if __name__=='__main__':main()
