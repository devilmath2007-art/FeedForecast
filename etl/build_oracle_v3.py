# 학습 안내: V2 거래를 V3 Oracle CSV와 감사 대응표로 변환하고 연결 관계를 검사하는 구축 실행기다.
# 학습 관점: 정밀도 변환 / 네트워크 유량 / 거래 계보 / 공급업체 소속.
"""V2 → Oracle V3 검토용 변환. 미확정 상품 필수값은 숨기지 않는다.
실행: condamin python etl/build_oracle_v3.py (검증도 자동 실행)
"""
from collections import defaultdict
import hashlib, json, re, subprocess, sys
import pandas as pd
from v3_common import *


# 입력 원본·초기 분석·사업자 변환 코드의 바이트 해시를 기록한다. 주석 변경도 감지하는 보존 검사이며 실행 의미만 비교하는 검사는 아니다.
def protected_hashes():
    paths = []
    for folder in ['data/original','data/integrated','data/reference','analysis']:
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths += list((ROOT/'data').glob('*.hwp')) + [ROOT/'etl/01_business_transform.py']
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


# 입력 수량과 집계 그룹을 받아 그룹별 반올림 총량을 보존하는 kg 배열을 반환한다. 천분의 kg 정수에서 0.01kg 단위로 줄일 때 큰 잔여부터 배분한다.
def balanced_quantities(values, groups):
    # 같은 사업자/상품 합계의 반올림값을 보존하는 최대 잔여 배분.
    g=(values*1000).round().astype('int64'); result=(g//10).to_numpy(copy=True)
    work=pd.DataFrame({'g':g,'group':groups})
    for _, rows in work.groupby('group',sort=False):
        target=cents(int(rows.g.sum())/1000);extra=target-int(result[rows.index].sum())
        ranked=sorted(rows.index,key=lambda i:-(int(g.iloc[i])%10))
        for i in ranked[:extra]:result[i]+=1
    return result/100


# 원본 보존 확인→마스터 ID 대응→거래 연결→수량 정밀도 조정→감사 자료→별도 검증 실행 순서다. 호출하면 CSV를 작성하므로 이번에는 실행하지 않는다.
def main():
    REPORT.mkdir(parents=True,exist_ok=True)
    before=protected_hashes()
    manifest=REPORT/'protected_hashes.json'
    if manifest.exists():
        if json.loads(manifest.read_text(encoding='utf-8')) != before:
            raise RuntimeError('기준 원본 해시가 달라졌습니다. 기존 보존 기준을 확인하세요.')
    else: manifest.write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
    src={n:load(n) for n in ['businesses','products','farms','suppliers','supplier_products','inventory_policy','customer_orders','purchase_orders','receipts','shipments','lots','stock_movements','current_inventory']}
    bmap={x:i+1 for i,x in enumerate(src['businesses'].business_id)}
    fmap={x:i+1 for i,x in enumerate(src['farms'].farm_id)}
    farm_business=src['farms'].set_index('farm_id').business_id.to_dict()
    # 상품 키는 사업자와 원상품의 조합이다. 원상품 코드만으로 연결하면 사업자 소속이 섞일 수 있다.
    pmap={(b,p):i*3+j+1 for i,b in enumerate(bmap) for j,p in enumerate(src['products'].product_id)}
    smap={x:i+1 for i,x in enumerate(src['suppliers'].supplier_id)}
    supplier_business={s:f'B{(i//2)+1:03d}' for i,s in enumerate(smap)}
    ids=[]; mappings=[]; frames={}
    def idmap(table, old):
        result={x:i+1 for i,x in enumerate(old)}
        ids.extend({'table':table,'old_id':x,'oracle_id':y,'business_id':''} for x,y in result.items())
        return result
    for t,m in [('businesses',bmap),('farms',fmap),('suppliers',smap)]:
        ids.extend({'table':t,'old_id':x,'oracle_id':y,'business_id':farm_business.get(x,supplier_business.get(x,x if t=='businesses' else ''))} for x,y in m.items())
    ids.extend({'table':'products','old_id':p,'oracle_id':v,'business_id':b} for (b,p),v in pmap.items())
    def emit(t,d): frames[t]=write_table(t,pd.DataFrame(d))
    # 검증된 기존 사업자 CSV는 재작성하지 않는다. 기존 변환 코드와 동등한 값인지 확인한다.
    businesses=pd.read_csv(OUT/'businesses.csv',dtype=str,keep_default_na=False)
    assert list(businesses.columns)==list(SCHEMA['businesses']['columns'])
    for i,r in src['businesses'].iterrows():
        row=businesses.iloc[i]; assert row.business_id==str(bmap[r.business_id])
        assert row.business_number==f'{bmap[r.business_id]:010d}' and row.business_name==r.business_name
        assert row.is_active=='Y' and not row.created_at and not row.updated_at
    assert len(businesses)==3
    frames['businesses']=businesses
    for t in ['accounts','product_substitutes','farm_feed_profiles','forecast_runs','forecast_results']: emit(t,[])
    policy=src['inventory_policy'].set_index(['business_id','product_id'])
    names=src['products'].set_index('product_id').product_name.to_dict()
    emit('products',[dict(product_id=v,business_id=bmap[b],product_code=p,product_name=names[p],
        livestock_type='한우', feeding_stage='ALL', package_weight_kg={'P001':20.00,'P002':25.00,'P003':500.00}[p], safety_stock_kg=cents(policy.loc[(b,p),'safety_stock_kg'])/100,
        supply_status='AVAILABLE',supply_status_changed_at=START) for (b,p),v in pmap.items()])
    emit('farms',[dict(farm_id=fmap[r.farm_id],business_id=bmap[r.business_id],farm_name=f'가상 농가 {r.farm_id}') for r in src['farms'].itertuples()])
    emit('suppliers',[dict(supplier_id=smap[r.supplier_id],business_id=bmap[supplier_business[r.supplier_id]],supplier_name=r.supplier_name) for r in src['suppliers'].itertuples()])
    # 사용자 승인: 각 사업자 소속 두 공급업체가 3종 모두 공급한다.
    # 기존 상품별 1차/2차 업체의 납기와 발주 배수는 그대로 계승한다.
    links=[]; linkmap={}; reassignment=[]
    # 기존 상품별 1차·2차 공급 조건을 보존하면서 사업자당 두 업체에 연결한다. 발주 배수는 참고 정책으로 기록하고 kg 수량에 포장 중량을 곱하지 않는다.
    old_conditions={(r.product_id,(int(r.supplier_id[1:])-1)%2):r for r in src['supplier_products'].itertuples()}
    for supplier in smap:
        b=supplier_business[supplier]; tier=(int(supplier[1:])-1)%2
        for product in src['products'].product_id:
            old=old_conditions[product,tier]; k=(supplier,product); linkmap[k]=len(links)+1
            links.append(dict(supplier_product_id=len(links)+1,supplier_id=smap[supplier],product_id=pmap[b,product],lead_time_days=old.lead_time_days))
            ids.append(dict(table='supplier_products',old_id='|'.join(k),oracle_id=len(links),business_id=b))
            reassignment.append(dict(new_supplier_id=supplier,business_id=b,product_id=product,source_supplier_id=old.supplier_id,lead_time_days=old.lead_time_days,order_multiple_kg=old.order_multiple_kg))
    emit('supplier_products',links)
    save(pd.DataFrame(reassignment),REPORT/'supplier_product_policy.csv')
    cons=load('farm_daily_consumption','original')
    consumption_qty=balanced_quantities(cons.consumption_kg,[farm_business[f]+'|'+p for f,p in zip(cons.farm_id,cons.product_id)])
    emit('farm_daily_consumptions',dict(consumption_id=range(1,len(cons)+1),farm_id=cons.farm_id.map(fmap),
        product_id=[pmap[farm_business[f],p] for f,p in zip(cons.farm_id,cons.product_id)],usage_date=shift(cons.date),consumed_kg=consumption_qty,data_source='SIMULATED'))
    ids.append(dict(table='farm_daily_consumptions',old_id='original CSV row n (1-based)',oracle_id='n',business_id='farm lookup'))
    o=src['customer_orders']; po=src['purchase_orders']; rc=src['receipts']; sh=src['shipments']; lo=src['lots']; mv=src['stock_movements']
    om=idmap('orders',o.order_id); pom=idmap('purchase_orders',po.purchase_order_id); rm=idmap('receipts',rc.receipt_id); hm=idmap('shipments',sh.shipment_id); lm=idmap('lots',lo.lot_id)
    for table, source in [('order_items',om),('purchase_order_items',pom),('receipt_items',rm),('shipment_items',hm)]:
        ids.extend(dict(table=table,old_id=x,oracle_id=v,business_id='') for x,v in source.items())
    emit('orders',dict(order_id=o.order_id.map(om),farm_id=o.farm_id.map(fmap),ordered_at=shift(o.order_date),expected_delivery_date=shift(o.requested_delivery_date),order_status='CONFIRMED',data_source='SIMULATED'))
    emit('order_items',dict(order_item_id=o.order_id.map(om),order_id=o.order_id.map(om),product_id=[pmap[b,p] for b,p in zip(o.business_id,o.product_id)],ordered_qty_kg=qty(o.ordered_kg)))
    emit('purchase_orders',dict(purchase_order_id=po.purchase_order_id.map(pom),ordered_at=shift(po.purchase_date),purchase_order_status='CONFIRMED'))
    assigned_suppliers=[f'S{(bmap[b]-1)*2+((int(s[1:])-1)%2)+1:03d}' for b,s in zip(po.business_id,po.supplier_id)]
    emit('purchase_order_items',dict(purchase_order_item_id=po.purchase_order_id.map(pom),purchase_order_id=po.purchase_order_id.map(pom),supplier_product_id=[linkmap[s,p] for s,p in zip(assigned_suppliers,po.product_id)],ordered_qty_kg=qty(po.ordered_kg),expected_receipt_date=shift(po.expected_receipt_date)))
    emit('receipts',dict(receipt_id=rc.receipt_id.map(rm),receipt_status='CONFIRMED',received_at=shift(rc.receipt_date)))
    emit('shipments',dict(shipment_id=sh.shipment_id.map(hm),shipment_status='CONFIRMED',shipped_at=shift(sh.shipment_date)))
    # 정수 센트 네트워크 배분: 각 상세는 원래 값의 절사/올림 중 하나를 선택한다.
    # 소진 LOT를 0으로 유지하고 완료 주문은 배분된 출고 합계와 같은 수량으로 표시한다.
    # 기존 설치된 networkx 사용. 수량 재생성/원본 수정 없이 정밀도만 변환한다.
    import networkx as nx
    lot_in={r.lot_id:cents(r.initial_quantity_kg) for r in lo.itertuples()}
    lot_shipped=sh.assign(g=(sh.shipment_kg*1000).round().astype('int64')).groupby('lot_id').g.sum().to_dict()
    lot_g={r.lot_id:int(round(r.initial_quantity_kg*1000)) for r in lo.itertuples()}
    lot_targets={lid:lot_in[lid]-cents((lot_g[lid]-lot_shipped.get(lid,0))/1000) for lid in lot_in}
    # 출고 0.01kg 배분을 주문과 LOT 사이 최소 비용 유량 문제로 만든다. 간선 용량은 내림·올림 차이, 비용은 원래 소수 잔여의 우선순위다.
    graph=nx.MultiDiGraph(); demand=defaultdict(int)
    demand['SOURCE']=-sum(lot_targets.values())
    for lid,target in lot_targets.items(): demand['L:'+lid]=target
    for r in o.itertuples():
        g=int(round(r.shipped_kg*1000));lower=g//10;upper=(g+9)//10
        demand['SOURCE']+=lower;demand['O:'+r.order_id]-=lower
        graph.add_edge('SOURCE','O:'+r.order_id,key=r.order_id,capacity=upper-lower,weight=0)
    lower_ship={}
    for r in sh.itertuples():
        g=int(round(r.shipment_kg*1000));lower=g//10;upper=(g+9)//10
        lower_ship[r.shipment_id]=lower
        demand['O:'+r.order_id]+=lower;demand['L:'+r.lot_id]-=lower
        graph.add_edge('O:'+r.order_id,'L:'+r.lot_id,key=r.shipment_id,capacity=upper-lower,weight=10-(g%10))
    for node,d in demand.items():graph.add_node(node,demand=d)
    # 노드별 수량 보존과 간선 용량을 만족하는 유량으로 각 출고의 반올림 방향을 함께 결정한다. 개별 반올림만 할 때의 LOT 잔량·주문 합계 불일치를 줄인다.
    flow=nx.min_cost_flow(graph)
    ship_cents={r.shipment_id:lower_ship[r.shipment_id]+flow['O:'+r.order_id]['L:'+r.lot_id][r.shipment_id] for r in sh.itertuples()}
    ship_qty={k:v/100 for k,v in ship_cents.items()}
    order_shipped=defaultdict(int)
    for r in sh.itertuples():order_shipped[r.order_id]+=ship_cents[r.shipment_id]
    # 미이행 잔량도 원래 값을 2자리로 유지한다. 완료 주문의 인위적 잔량을 만들지 않는다.
    frames['order_items']['ordered_qty_kg']=[(order_shipped[r.order_id]+cents(r.remaining_kg))/100 for r in o.itertuples()]
    frames['order_items']=write_table('order_items',frames['order_items'])
    # 입고는 양수, 출고는 음수 원장으로 연결한다. 원장 ID와 상세 참조를 함께 변환해야 재고 합계뿐 아니라 거래 추적도 유지된다.
    movements=[]; receipt_m={}; shipment_m={}
    for i,r in enumerate(mv.itertuples()):
        mid=i+1
        if r.movement_type=='SHIPMENT': q=-ship_qty[r.source_ref];shipment_m[r.source_ref]=mid
        else:
            q=cents(r.quantity_change_kg)/100
            if r.movement_type=='RECEIPT': receipt_m[r.source_ref]=mid
        movements.append(dict(movement_id=mid,lot_id=lm[r.lot_id],quantity_delta_kg=q,idempotency_key=f'V3:{r.movement_type}:{r.lot_id}:{r.source_ref}',reason='모의 초기재고' if r.movement_type=='INITIAL' else None,occurred_at=r.movement_date))
        ids.append(dict(table='stock_movements',old_id=f'row:{mid}|{r.movement_type}|{r.lot_id}|{r.source_ref}',oracle_id=mid,business_id=r.business_id))
    md=pd.DataFrame(movements);md.occurred_at=shift(md.occurred_at);emit('stock_movements',md)
    emit('receipt_items',dict(receipt_item_id=rc.receipt_id.map(rm),receipt_id=rc.receipt_id.map(rm),purchase_order_item_id=rc.purchase_order_id.map(pom),lot_id=rc.lot_id.map(lm),received_qty_kg=qty(rc.receipt_kg),movement_id=rc.receipt_id.map(receipt_m)))
    emit('shipment_items',dict(shipment_item_id=sh.shipment_id.map(hm),shipment_id=sh.shipment_id.map(hm),order_item_id=sh.order_id.map(om),lot_id=sh.lot_id.map(lm),shipped_qty_kg=sh.shipment_id.map(ship_qty),movement_id=sh.shipment_id.map(shipment_m)))
    shelf={'P001':365,'P002':180,'P003':365}
    # 제조일은 근거가 없으므로 NULL. 입고일부터 모의 보관기한을 산정한다.
    # 모의 유통기한은 이동된 입고일에 사료별 보관 일수를 더한 값이다. 근거 없는 제조일은 만들어 넣지 않는다.
    expiries=pd.to_datetime(shift(lo.received_date))+pd.to_timedelta(lo.product_id.map(shelf),unit='D')
    emit('lots',dict(lot_id=lo.lot_id.map(lm),product_id=[pmap[b,p] for b,p in zip(lo.business_id,lo.product_id)],lot_number=lo.lot_id,expires_on=expiries.dt.strftime('%Y-%m-%d'),quality_status='AVAILABLE',quality_status_changed_at=shift(lo.received_date)))
    emit('forecast_configs',[dict(config_id=i+1,product_id=p,model_code=m,horizon_days=7) for i,(p,m) in enumerate((p,m) for p in pmap.values() for m in ['BASELINE','RANDOM_FOREST'])])
    ids.extend(dict(table='forecast_configs',old_id=f'{p}|{m}',oracle_id=i+1,business_id='product lookup') for i,(p,m) in enumerate((p,m) for p in pmap.values() for m in ['BASELINE','RANDOM_FOREST']))
    save(pd.DataFrame(ids),REPORT/'id_mapping.csv')
    # 모든 기존 날짜를 감사 자료로 이동한다. 집계 월은 원래 월 문자열을 이동하지 않고 원본 일별 자료에서 재집계한다.
    # 원본 날짜와 이동 날짜의 범위·요일·일별 건수를 감사 자료로 남긴다. 일정 일수 이동은 달력 월 경계를 바꿀 수 있다.
    date_checks=[]; source_profiles=[]
    for folder in ['original','integrated']:
        for path in (ROOT/'data'/folder).glob('*.csv'):
            df=pd.read_csv(path,dtype=str,keep_default_na=False); cols=[c for c in df if c=='date' or c.endswith('_date')]
            inferred=pd.read_csv(path)
            source_profiles.append(dict(file=f'{folder}/{path.name}',rows=len(df),columns=json.dumps(list(df),ensure_ascii=False),inferred_types=json.dumps({c:str(v) for c,v in inferred.dtypes.items()},ensure_ascii=False),null_counts=json.dumps(inferred.isna().sum().to_dict(),ensure_ascii=False),duplicate_rows=int(df.duplicated().sum()),quantity_sums_kg=json.dumps({c:str(round(inferred[c].sum(),6)) for c in inferred if c.endswith('_kg') and pd.api.types.is_numeric_dtype(inferred[c])},ensure_ascii=False)))
            if not cols: continue
            shifted=df.copy()
            for c in cols:
                shifted[c]=shift(df[c]);a=pd.to_datetime(df[c]);z=pd.to_datetime(shifted[c])
                counts=a.value_counts().sort_index(); target=z.value_counts().sort_index()
                date_checks.append(dict(file=f'{folder}/{path.name}',column=c,rows=len(df),old_min=str(a.min().date()),old_max=str(a.max().date()),new_min=str(z.min().date()),new_max=str(z.max().date()),shift_ok=bool(((z-a).dt.days==SHIFT_DAYS).all()),weekday_ok=bool((a.dt.day_of_week==z.dt.day_of_week).all()),daily_counts_ok=bool((counts.to_numpy()==target.to_numpy()).all()),season_month_changed_rows=int((a.dt.month!=z.dt.month).sum())))
            save(shifted,OUT/'audit_shifted'/folder/path.name)
    save(pd.DataFrame(date_checks),REPORT/'date_checks.csv')
    save(pd.DataFrame(source_profiles),REPORT/'source_profiles.csv')
    save(cons.assign(source_row=range(1,len(cons)+1),oracle_id=range(1,len(cons)+1))[['source_row','date','farm_id','product_id','oracle_id']],REPORT/'consumption_id_mapping.csv')
    # 원본 발주별 배정 전후와 입고/LOT/원장 연결의 감사 근거.
    assignment=po.copy()
    assignment['old_supplier_id']=po.supplier_id
    assignment['new_supplier_id']=assigned_suppliers
    assignment['new_supplier_business']=[supplier_business[s] for s in assigned_suppliers]
    assignment['new_lead_time_days']=[links[linkmap[s,p]-1]['lead_time_days'] for s,p in zip(assigned_suppliers,po.product_id)]
    assignment['old_order_multiple_kg']=[old_conditions[p,(int(s[1:])-1)%2].order_multiple_kg for s,p in zip(po.supplier_id,po.product_id)]
    assignment['new_order_multiple_kg']=assignment.old_order_multiple_kg
    assignment['receipt_count']=po.purchase_order_id.map(rc.groupby('purchase_order_id').size()).fillna(0).astype(int)
    assignment['lot_ids']=po.purchase_order_id.map(rc.groupby('purchase_order_id').lot_id.agg('|'.join)).fillna('')
    assignment['receipt_movements_matched']=po.purchase_order_id.map(rc.assign(matched=rc.receipt_id.isin(receipt_m)).groupby('purchase_order_id').matched.all()).fillna(True)
    save(assignment,REPORT/'supplier_reassignment.csv')
    # 테이블 모든 컬럼에 대한 대응표는 명시된 출처 규칙과 기본값 구분을 포함한다.
    provenance={
      'businesses':'기존 01_business_transform.py 및 businesses.csv 검증 재사용',
      'products':'integrated products + inventory_policy, (사업자,원상품) 숫자 ID',
      'farms':'integrated farms, 모의 농가명=가상 농가+원 ID',
      'suppliers':'integrated suppliers, S001/S002→B001, S003/S004→B002, S005/S006→B003',
      'supplier_products':'integrated supplier_products, 사용자 승인 18관계; 상품별 1차/2차 납기/발주배수 계승',
      'farm_daily_consumptions':'original farm_daily_consumption, 농가 소속 사업자 상품으로 참조',
      'orders':'integrated customer_orders', 'order_items':'integrated customer_orders 1:1 상세',
      'purchase_orders':'integrated purchase_orders','purchase_order_items':'integrated purchase_orders 1:1 상세; 사용자 승인 소속 공급업체 재배정',
      'receipts':'integrated receipts','receipt_items':'integrated receipts + stock_movements.source_ref',
      'shipments':'integrated shipments 행별 1개 헤더','shipment_items':'integrated shipments + stock_movements.source_ref',
      'lots':'integrated lots; 원본 제조 단위가 아닌 입고 단위라는 한계',
      'stock_movements':'integrated stock_movements 원행 순서/참조 유지',
      'forecast_configs':'사업자별 9상품 × BASELINE/RANDOM_FOREST, horizon=7'}
    detailed_sources=json.loads((Path(__file__).parent/'v3_column_sources.json').read_text(encoding='utf-8'))
    for t,spec in SCHEMA.items():
        for c,rule in spec['columns'].items():
            f=frames[t]; is_empty=len(f)==0; missing=(not is_empty and f[c].isna().all())
            if c=='created_at': action='Oracle 기본값 사용: INSERT에서 컬럼 제외 (NULL 명시 금지)'
            elif is_empty: action='보류 또는 향후 실행 시 생성: 빈 CSV'
            elif c in ['feeding_stage','package_weight_kg']: action='사용자 승인 모의 설정: ALL; P001=20, P002=25, P003=500kg; 기존 kg 수량 환산 없음'
            elif c=='delivery_lead_days': action='Oracle 기본값 0: INSERT에서 컬럼 제외; 실제 요청일 간격은 주문에 보존'
            elif missing: action='선택 항목 NULL'
            elif c in ['expires_on']: action='생성: 원입고일+1421일+상품별 모의 보관기한'
            elif c.endswith('_at') or c.endswith('_date'): action='업무일 공통 +1421일; 상태 최초값은 이동된 시작/입고일'
            elif c.endswith('_kg'): action='기존 값 2자리 변환(출고 상세는 LOT/주문 상한 보존 배분)'
            elif c=='product_id' or c.endswith('_id'): action='ID 대응표 참조 (헤더/상세 1:1)'
            elif c.endswith('_status'): action='모의 정상 거래 CONFIRMED; 이행 상태는 잔량으로 계산'
            else: action='기존 값 또는 생성 기준 문서 참조'
            mappings.append(dict(table=t,column=c,oracle_type=rule['type'],not_null=rule['nn'],default=rule.get('default',''),source=provenance.get(t,'자료 없음/정책 미확정'),source_expression=detailed_sources.get(t,{}).get(c,'Oracle LOCALTIMESTAMP 기본값(컬럼 생략)' if c=='created_at' else 'Oracle DEFAULT Y 또는 명시 Y' if c=='is_active' else '선택 NULL' if c in ['updated_at','contact_number','address','block_reason','supply_block_reason'] else '자료 없음: 생성 보류/미래 실행'),action=action))
    save(pd.DataFrame(mappings),REPORT/'column_mapping.csv')
    assert protected_hashes()==before, '원본 파일 변경 감지'
    (REPORT/'build_metadata.json').write_text(json.dumps({'status':'CSV_VALIDATION_PENDING','protected_files':len(before),'supplier_reassigned':int((assignment.old_supplier_id!=assignment.new_supplier_id).sum()),'date_shift_days':SHIFT_DAYS,'tables':{t:len(f) for t,f in frames.items()}},ensure_ascii=False,indent=2),encoding='utf-8')
    # 구축 뒤 같은 Python으로 별도 CSV 검증기를 엄격 모드 실행한다. 이 호출은 단순 구문 검사와 달리 실제 데이터 파일을 읽고 결과를 작성한다.
    subprocess.run([sys.executable,str(Path(__file__).with_name('validate_oracle_v3.py')), '--strict'],check=True)

if __name__=='__main__': main()

