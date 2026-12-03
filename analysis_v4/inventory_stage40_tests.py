"""독립적인 메모리 시험. V4 또는 운영 거래 파일에 시험 행을 저장하지 않는다."""
import copy,json
import numpy as np
import pandas as pd
import inventory_analysis_v4 as a

def fixture():
    schema=json.loads((a.ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8'));f={t:pd.DataFrame(columns=s['columns']) for t,s in schema.items()};base=pd.Timestamp('2032-02-28');start=base-pd.Timedelta(days=59)
    def put(t,rows):f[t]=pd.DataFrame(rows).reindex(columns=schema[t]['columns'])
    put('businesses',[dict(business_id=1,is_active='Y')]);put('products',[dict(product_id=1,business_id=1,product_code='P002-G',product_name='메모리 시험',feeding_stage='GROWING',package_weight_kg=25,safety_stock_kg=2,is_active='Y',supply_status='AVAILABLE',supply_status_changed_at=start)])
    put('farms',[dict(farm_id=1,business_id=1,farm_name='시험농가',is_active='Y')]);put('suppliers',[dict(supplier_id=1,business_id=1,supplier_name='시험업체',is_active='Y')]);put('supplier_products',[dict(supplier_product_id=1,supplier_id=1,product_id=1,lead_time_days=2,is_active='Y')])
    put('lots',[dict(lot_id=1,product_id=1,lot_number='TEST',expires_on=base+pd.Timedelta(days=20),quality_status='AVAILABLE',quality_status_changed_at=start)])
    put('purchase_orders',[dict(purchase_order_id=i,ordered_at=base-pd.Timedelta(days=2),purchase_order_status=s) for i,s in [(1,'CONFIRMED'),(2,'CANCELLED'),(3,'DRAFT')]])
    put('purchase_order_items',[dict(purchase_order_item_id=i,purchase_order_id=i,supplier_product_id=1,ordered_qty_kg=10,expected_receipt_date=base+pd.Timedelta(days=2)) for i in [1,2,3]])
    put('receipts',[dict(receipt_id=1,receipt_status='CONFIRMED',received_at=base)])
    put('receipt_items',[dict(receipt_item_id=1,receipt_id=1,purchase_order_item_id=1,lot_id=1,received_qty_kg=4,movement_id=2)])
    put('orders',[dict(order_id=i,farm_id=1,ordered_at=base-pd.Timedelta(days=3),expected_delivery_date=base,order_status=s,data_source='SIMULATED') for i,s in [(1,'CONFIRMED'),(2,'CANCELLED'),(3,'DRAFT')]])
    put('order_items',[dict(order_item_id=i,order_id=i,product_id=1,ordered_qty_kg=6) for i in [1,2,3]])
    put('shipments',[dict(shipment_id=1,shipment_status='CONFIRMED',shipped_at=base)])
    put('shipment_items',[dict(shipment_item_id=1,shipment_id=1,order_item_id=1,lot_id=1,shipped_qty_kg=2,movement_id=3)])
    put('stock_movements',[dict(movement_id=i,lot_id=1,quantity_delta_kg=q,idempotency_key=str(i),reason='시험초기' if i==1 else np.nan,occurred_at=start if i==1 else base) for i,q in [(1,10),(2,4),(3,-2)]])
    put('farm_daily_consumptions',[dict(consumption_id=i+1,farm_id=1,product_id=1,usage_date=d,consumed_kg=1,data_source='SIMULATED') for i,d in enumerate(pd.date_range(start,base))])
    model=dict(stage='39-1',model_name='TWO_STAGE_RF_HARD',version='TEST_ONLY',training_from=str(start.date()),training_to=str((base-pd.Timedelta(days=1)).date()),trained_horizon=7)
    pf=pd.DataFrame([dict(business_id=1,product_id=1,model_version='TEST_ONLY',forecast_base_date=base,forecast_date=d,predicted_kg=2.) for d in pd.date_range(base+pd.Timedelta(days=1),periods=7)]);ff=pf.copy();ff['farm_id']=1
    meta=dict(coverage={s:dict(complete_from=str(start.date()),complete_through=str(base.date())) for s in ['orders','consumption']},data_policy=dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']),inventory_coverage=dict(complete_through=str(base.date())),reference_policy=dict(review_days=5,multiple_by_base_feed={'P002':2000}))
    return f,pf,ff,model,meta

def run_tests():
    checks=[]
    def ok(name,condition):assert bool(condition),name;checks.append(dict(check=name,status='PASS'))
    def error(name,fn,code):
        try:fn()
        except a.demand.ForecastError as exc:ok(name,exc.code==code)
        else:raise AssertionError(name)
    args=fixture();ctx=a.context(*args);state=a.current_and_pending(ctx);proj,ex,_=a.project(ctx,state)
    ok('부분 입고/취소/미확정 제외',len(state['pending'])==1 and state['pending'].remaining_kg.iloc[0]==6)
    ok('부분 출고/취소/미확정 제외',len(state['backlog'])==1 and state['backlog'].remaining_kg.iloc[0]==4)
    ok('원장만 합산하고 입출고 이중 합산 안 함',state['available'].book_stock_kg.sum()==12)
    ok('지연 납품 다음날 가정과 MAX 기본정책',proj.confirmed_pending_kg.iloc[0]==4 and proj.planned_demand_kg.iloc[0]==4)
    summed,_,_=a.project(ctx,state,'SUM_INDEPENDENT');ok('독립 수요 합산 대체정책',summed.planned_demand_kg.iloc[0]==6)
    shifted,_,outside=a.project(ctx,state,'SUM_EMPIRICAL_DELIVERY');ok('주문→납품 이동과 7일 밖 물량 보존',outside.predicted_kg.sum()==14 and outside.loc[outside.analysis_date>ctx['days'][-1],'predicted_kg'].sum()==6)
    ok('확정 입고 잔량/정상 재고',proj.incoming_kg.sum()==6 and proj.net_stock_kg.iloc[-1]==2 and proj.new_unmet_kg.sum()==0)
    days=pd.date_range('2032-02-29',periods=3)
    sim,ex=a.simulate_product([dict(q=5,expiry=days[0],key='x')],days,[2,1,1],[0,0,0],0)
    ok('만료일 당일 사용/미사용 잔량만 만료',sim.physical_stock_kg.iloc[0]==3 and sim.expired_remaining_kg.sum()==3)
    ok('유통기한 중복 차감 방지',len(ex)==1 and sim.expired_remaining_kg.iloc[-1]==0)
    sim,_=a.simulate_product([dict(q=5,expiry=days[0]),dict(q=5,expiry=days[-1])],days,[5,0,0],[0,0,0],0);ok('FEFO로 사용한 LOT를 다시 만료 차감하지 않음',sim.expired_remaining_kg.sum()==0)
    sim,_=a.simulate_product([],days,[5,0,0],[0,3,2],0);ok('물리재고/이월 부족/순재고 분리',sim.net_stock_kg.iloc[0]==-5 and sim.physical_stock_kg.ge(0).all() and sim.carry_unmet_kg.iloc[-1]==0)
    ok('당일 미충족 이월을 매일 다시 누적하지 않음',sim.new_unmet_kg.sum()==5 and sim.fulfilled_kg.sum()==5)
    sim,_=a.simulate_product([dict(q=2,expiry=None)],days,[2,0,0],[0,0,0],0);ok('정확히0은 부족이 아님',sim.new_unmet_kg.sum()==0 and not sim.below_safety.any())
    sim,_=a.simulate_product([dict(q=2,expiry=None)],days,[1,0,0],[0,0,0],2);ok('안전재고 미달과 실제 부족 구분',sim.below_safety.all() and sim.new_unmet_kg.sum()==0)
    future=copy.deepcopy(args);f=future[0];row=f['stock_movements'].iloc[0].copy();row['movement_id']=99;row['quantity_delta_kg']=999;row['idempotency_key']='FUTURE';row['occurred_at']=ctx['base']+pd.Timedelta(days=1);f['stock_movements']=pd.concat([f['stock_movements'],pd.DataFrame([row])],ignore_index=True)
    fs=a.current_and_pending(a.context(*future));ok('미래 원장 변조/삭제 전후 기준일 재고 불변',fs['available'].book_stock_kg.sum()==12)
    changed=copy.deepcopy(args);changed[0]['orders']['updated_at']=changed[0]['orders'].updated_at.astype(object);changed[0]['orders'].loc[0,'updated_at']=ctx['base']+pd.Timedelta(days=1);error('상태 변경 이력 없는 과거 복원 거부',lambda:a.current_and_pending(a.context(*changed)),'ASOF_STATE_UNKNOWN')
    missing=copy.deepcopy(args);missing[4].pop('inventory_coverage');error('재고 마감 근거 없음 거부',lambda:a.context(*missing),'INVENTORY_CLOSURE_UNKNOWN')
    unknown=copy.deepcopy(args);unknown[0]['farm_daily_consumptions']=unknown[0]['farm_daily_consumptions'].iloc[:-1];error('소비 누락을0으로 확정하지 않음',lambda:a.context(*unknown),'FORECAST_BASE_MISMATCH')
    neg=copy.deepcopy(args);neg[0]['stock_movements'].loc[2,'quantity_delta_kg']=-100;error('음수 LOT 원장 거부',lambda:a.current_and_pending(a.context(*neg)),'NEGATIVE_LOT')
    blocked=copy.deepcopy(args);blocked[0]['lots'].loc[0,'quality_status']='BLOCKED';bs=a.current_and_pending(a.context(*blocked));ok('품질 차단 재고 제외',bs['available'].available_stock_kg.sum()==0 and bs['available'].unavailable_stock_kg.sum()==12)
    expired=copy.deepcopy(args);expired[0]['lots'].loc[0,'expires_on']=ctx['base']-pd.Timedelta(days=1);es=a.current_and_pending(a.context(*expired));ok('만료 재고 제외',es['available'].expired_stock_kg.sum()==12 and es['available'].available_stock_kg.sum()==0)
    overlap=copy.deepcopy(expired);overlap[0]['lots'].loc[0,'quality_status']='BLOCKED';os=a.current_and_pending(a.context(*overlap));ok('사용불가 사유 합집합 중복 제거',os['available'].unavailable_stock_kg.sum()==12)
    delay=copy.deepcopy(args);delay[0]['purchase_order_items'].loc[0,'expected_receipt_date']=ctx['base']-pd.Timedelta(days=1);dc=a.context(*delay);ds=a.current_and_pending(dc);dp,_,_=a.project(dc,ds);alt,_,_=a.project(dc,ds,'OVERDUE_RECEIPTS_NEXT_DAY');ok('지연 입고 기본 제외/회수는 가정 시나리오',dp.incoming_kg.sum()==0 and alt.incoming_kg.iloc[0]==6)
    one,_,_=a.project(ctx,state,'RECEIPT_DELAY_1D');ok('정상 예정 입고 1일 지연',one.loc[one.incoming_kg>0,'analysis_date'].iloc[0]==ctx['base']+pd.Timedelta(days=3))
    no,_,_=a.project(ctx,state,'NO_FUTURE_RECEIPTS');ok('미래 입고 미확보 시나리오',no.incoming_kg.sum()==0)
    low=copy.deepcopy(args);low[0]['stock_movements'].loc[0,'quantity_delta_kg']=1;lc=a.context(*low);ls=a.current_and_pending(lc);pp=pd.concat([a.project(lc,ls,s)[0] for s in ['BASE','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']]);rr=a.risk(lc,ls,pp);rec,cand,effect,check=a.recommend(lc,ls,pp,rr)
    ok('권장량 음수/중복 입고 차감 없음',rec.recommended_7d_kg.ge(0).all() and rec[rec.scenario=='BASE'].recommended_7d_kg.iloc[0]==9)
    ok('정상 납기 이전 부족은 남음',effect[effect.scenario=='BASE'].new_unmet_kg.iloc[0]==1 and rec[rec.scenario=='BASE'].urgent.iloc[0])
    ok('권장 적용 후 부족 감소/악화 없음',(check.unmet_at_due_kg_after<=check.unmet_at_due_kg_before).all())
    later=copy.deepcopy(args);later[1]['predicted_kg']=3.;later[2]['predicted_kg']=3.;tc=a.context(*later);ts=a.current_and_pending(tc);tp=pd.concat([a.project(tc,ts,s)[0] for s in ['BASE','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']]);tr=a.risk(tc,ts,tp);trec,_,te,_=a.recommend(tc,ts,tp,tr)
    selected=trec[trec.scenario=='BASE'].iloc[0];actual_arrival=te[(te.scenario=='BASE')&(te.recommended_incoming_kg>0)].analysis_date.iloc[0]
    ok('목표 입고일/실제 효과 가정일/발주일 일치',actual_arrival==selected.assumed_receipt_date==selected.target_receipt_date and selected.feasible_order_date+pd.Timedelta(days=int(selected.lead_time_days))==actual_arrival)
    ok('포장중량/참고 배수를 실제 신규 발주 단위로 강제하지 않음',cand.operational_order_multiple_kg.isna().all() and rec.final_recommended_qty_kg.isna().all())
    long=copy.deepcopy(low);long[0]['supplier_products'].loc[0,'lead_time_days']=8;xc=a.context(*long);xs=a.current_and_pending(xc);xp=pd.concat([a.project(xc,xs,s)[0] for s in ['BASE','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']]);xr=a.risk(xc,xs,xp);xrec,_,_,_=a.recommend(xc,xs,xp,xr)
    ok('보호기간 초과는 미확보수요0으로 처리하지 않음',xrec.recommended_7d_kg.eq(0).all() and xrec.final_recommended_qty_kg.isna().all() and xrec.additional_forecast_to.gt(ctx['days'][-1]).all())
    inactive=copy.deepcopy(args);inactive[0]['suppliers'].loc[0,'is_active']='N';ic=a.context(*inactive);is_=a.current_and_pending(ic);ok('비활성 공급업체 추천 제외',not a.supplier_candidates(ic,is_).eligible.any())
    for end in ['2032-02-29','2032-12-31','2033-04-30']:
        shifted=copy.deepcopy(args);delta=pd.Timestamp(end)-ctx['base']
        for t,cols in {'orders':['ordered_at','expected_delivery_date'],'purchase_orders':['ordered_at'],'purchase_order_items':['expected_receipt_date'],'receipts':['received_at'],'shipments':['shipped_at'],'stock_movements':['occurred_at'],'lots':['expires_on','quality_status_changed_at'],'products':['supply_status_changed_at'],'farm_daily_consumptions':['usage_date']}.items():
            for col in cols:shifted[0][t][col]=pd.to_datetime(shifted[0][t][col])+delta
        for d in shifted[1:3]:
            for col in ['forecast_base_date','forecast_date']:d[col]=pd.to_datetime(d[col])+delta
        for col in ['training_from','training_to']:shifted[3][col]=str((pd.Timestamp(shifted[3][col])+delta).date())
        for s in ['orders','consumption']:
            for col in ['complete_from','complete_through']:shifted[4]['coverage'][s][col]=str((pd.Timestamp(shifted[4]['coverage'][s][col])+delta).date())
        shifted[4]['inventory_coverage']['complete_through']=end;sc=a.context(*shifted);ok('동적 완료일/월말/연말/윤년 '+end,sc['base']==pd.Timestamp(end) and sc['days'][-1]==pd.Timestamp(end)+pd.Timedelta(days=7))
    return checks
