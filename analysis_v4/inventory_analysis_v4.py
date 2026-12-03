# 학습 안내: 동일 기준일의 예측·LOT·원장·미입고/미출고를 결합해 재고·위험·부분 권장을 계산한다.
# 학습 관점: 재고 kg 수지 / FEFO·유통기한 / MAX/SUM 시나리오 / 별도 재고 마감.
"""40-1~3 CSV/DataFrame 계산 코어. DB/발주 생성/모델 학습 없음."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,hashlib,copy,math
import numpy as np
import pandas as pd
import operational_forecast_v4 as demand

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'data/processed_v4/inventory_stage_40'
TABLES=list(json.loads((ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8')))
SCENARIOS={'BASE':('MAX',0,False,True),'RECEIPT_DELAY_1D':('MAX',1,False,True),'NO_FUTURE_RECEIPTS':('MAX',0,False,False),'OVERDUE_RECEIPTS_NEXT_DAY':('MAX',0,True,True),'OVERDUE_SHIPMENTS_UNSCHEDULED':('MAX',0,False,True),'SUM_INDEPENDENT':('SUM',0,False,True),'SUM_EMPIRICAL_DELIVERY':('SHIFT_SUM',0,False,True)}

def require(ok,code,message):
    if not bool(ok):raise demand.ForecastError(code,message)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def json_write(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def save(df,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);df.to_csv(path,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
def preserved():
    m=json.loads((OUT/'preservation_before_v4.json').read_text(encoding='utf-8'))
    bad=[p for p,h in m['sha256'].items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    require(not bad,'PRESERVATION_FAILED',str(bad));return len(m['sha256'])
def date(s):return pd.to_datetime(s,errors='raise').dt.normalize()
def cents(s):return (pd.to_numeric(s)*100).round().astype('int64')
# 거래/등록 시각이 기준일까지 알려졌는지 걸러 사본을 반환한다. 이후 수정 거래는 과거 상태를 추정하지 않고 ASOF_STATE_UNKNOWN으로 거부한다.
def known_by(df,base,event):
    """거래 날짜+등록 시각. 수정 이력 없이는 변경 전 상태를 역추정하지 않는다."""
    end=base+pd.Timedelta(days=1);keep=pd.to_datetime(df[event],errors='coerce')<end
    if 'created_at' in df:keep &= df.created_at.isna() | (pd.to_datetime(df.created_at,errors='coerce')<end)
    if 'updated_at' in df:
        changed=keep & df.updated_at.notna() & (pd.to_datetime(df.updated_at,errors='coerce')>=end)
        require(not changed.any(),'ASOF_STATE_UNKNOWN','기준일 이후 수정된 거래는 변경 이력/시점 스냅샷이 필요합니다.')
    return df.loc[keep].copy()

# 22CSV·저장 예측·모델·마감/참고 정책과 해시 출처를 읽는다. 이 과거 연구 입력 경로의 감사 절대경로 처리는 운영 모듈과 구분한다.
def read_inputs(input_dir=None,forecast_run=None,coverage=None):
    folder=Path(input_dir or ROOT/'data/oracle_v4')
    f={t:pd.read_csv(folder/(t+'.csv'),encoding='utf-8-sig') for t in TABLES}
    pointer=json.loads((ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'))
    run=Path(forecast_run or pointer['archive_directory'])
    execution=json.loads((run/'execution_39_1.json').read_text(encoding='utf-8'))
    version=execution['version'];model_path=ROOT/'data/operational_models_v4_39_1'/version/'metadata.json'
    model=json.loads(model_path.read_text(encoding='utf-8'))
    pf=pd.read_csv(run/'future_product_demand_forecast_39_1.csv');ff=pd.read_csv(run/'future_farm_demand_forecast_39_1.csv')
    if coverage:
        meta=json.loads(Path(coverage).read_text(encoding='utf-8'))
    else:
        proof=json.loads((ROOT/'data/oracle_v4/reports/reproducibility.json').read_text(encoding='utf-8'))
        require(proof['status']=='PASS' and all(sha(folder/(t+'.csv'))==proof['hashes'].get(t+'.csv') for t in TABLES),'COMPLETENESS_UNKNOWN','변경 입력은 주문/소비 및 inventory_coverage 완료 메타데이터가 필요합니다.')
        _,meta=demand.read_csv_input(folder)
        meta['inventory_coverage']={'complete_through':meta['coverage']['orders']['complete_through'],'evidence':'인증 V4 22CSV 전체 해시 + 전체 생성 범위','status_snapshot_assumption':True}
    provenance={'input_dir':str(folder.resolve()),'forecast_run':str(run.resolve()),'model_metadata':str(model_path.resolve()),'csv_sha256':{t:sha(folder/(t+'.csv')) for t in TABLES},'forecast_product_sha256':sha(run/'future_product_demand_forecast_39_1.csv'),'forecast_farm_sha256':sha(run/'future_farm_demand_forecast_39_1.csv')}
    ref=ROOT/'data/oracle_v4/reports/reference';old=pd.read_csv(ref/'v3_supplier_product_policy.csv');review=pd.read_csv(ref/'v2_inventory_policy.csv')
    meta['reference_policy']={'multiple_by_base_feed':{str(k):float(g.order_multiple_kg.iloc[0]) for k,g in old.groupby('product_id') if g.order_multiple_kg.nunique()==1},'review_days':int(review.replenishment_cycle_days.iloc[0]) if review.replenishment_cycle_days.nunique()==1 else None,'source':str(ref),'operationally_approved':False}
    return f,pf,ff,model,meta,provenance

# 스키마·키·소속·예측 범위를 검증해 계산 ctx를 반환한다. 주문/소비 공통 완료일과 재고 마감일 중 이른 날을 기준으로 삼는다.
# 예측 기준일·모델이 그 재고 공통 기준과 다르면 거부한다. 주문 자료 추가가 재고 마감을 자동 확장하지 않는다.
def context(frames,pf,ff,model,meta):
    f={t:frames[t].copy(deep=True) for t in TABLES}
    schema=json.loads((ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8'))
    for t,s in schema.items():
        require(list(f[t])==list(s['columns']),'SCHEMA_INVALID',t+' 컬럼 불일치')
        for col,rule in s['columns'].items():
            if rule.get('pk'):require(f[t][col].notna().all() and f[t][col].is_unique,'PK_INVALID',t)
            if rule.get('fk'):
                target=rule['fk'];pk=next(c for c,r in schema[target]['columns'].items() if r.get('pk'))
                require(f[t][col].dropna().isin(f[target][pk]).all(),'FK_INVALID',t+'.'+col)
    n=demand.normalize({t:f[t] for t in demand.TABLES},meta);latest,_,_=demand.choose_origin(n)
    inv=meta.get('inventory_coverage',{});require(inv.get('complete_through') is not None,'INVENTORY_CLOSURE_UNKNOWN','원장/입출고/발주 마감 범위가 필요합니다.')
    common=min(latest,pd.Timestamp(inv['complete_through']).normalize())
    pf=pf.copy();ff=ff.copy()
    require(model.get('stage')=='39-1' and model['model_name']=='TWO_STAGE_RF_HARD','FORECAST_VERSION_INVALID','39-1 수정 운영 모델만 사용합니다.')
    for d in [pf,ff]:
        d['forecast_base_date']=date(d.forecast_base_date);d['forecast_date']=date(d.forecast_date)
        require(set(d.model_version)=={model['version']} and set(d.forecast_base_date)=={common},'FORECAST_BASE_MISMATCH','39-1 최신 예측과 재고 공통 완료 기준일/모델이 일치해야 합니다.')
        require(np.isfinite(d.predicted_kg).all() and d.predicted_kg.ge(0).all(),'FORECAST_QUANTITY_INVALID','예측량 오류')
    require(pd.Timestamp(model['training_from'])<=pd.Timestamp(model['training_to'])<common,'MODEL_DATE_INVALID','training_to < forecast_base_date 위반')
    days=pd.date_range(common+pd.Timedelta(days=1),periods=int(model['trained_horizon']))
    p=f['products'].copy();require(set(pf.product_id)==set(p.product_id),'FORECAST_SCOPE_INVALID','상품 누락')
    require(len(pf)==len(p)*len(days) and not pf.duplicated(['product_id','forecast_date']).any() and set(pf.forecast_date)==set(days),'FORECAST_DATES_INVALID','상품×7일 누락/중복')
    own=p.set_index('product_id').business_id
    require(pf.product_id.map(own).eq(pf.business_id).all() and ff.product_id.map(own).eq(ff.business_id).all(),'TENANT_INVALID','예측 사업자 참조 오류')
    farms=f['farms'].set_index('farm_id');require(ff.farm_id.isin(farms.index).all() and ff.farm_id.map(farms.business_id).eq(ff.business_id).all(),'TENANT_INVALID','농가 소속 오류')
    require(len(ff)==len(n['combos'])*len(days) and not ff.duplicated(['farm_id','product_id','forecast_date']).any(),'FARM_FORECAST_SCOPE_INVALID','농가 예측 누락/중복')
    sums=ff.groupby(['business_id','product_id','forecast_date']).predicted_kg.sum().sort_index();ps=pf.set_index(['business_id','product_id','forecast_date']).predicted_kg.sort_index()
    require(sums.index.equals(ps.index) and np.allclose(sums,ps,rtol=0,atol=1e-7),'FORECAST_SUM_INVALID','농가/상품 합계 불일치')
    for t,cols in {'products':['supply_status_changed_at'],'lots':['quality_status_changed_at']}.items():
        require(pd.to_datetime(f[t][cols[0]]).lt(common+pd.Timedelta(days=1)).all(),'ASOF_MASTER_UNKNOWN','기준일 이후 마스터 상태 변경은 과거 상태를 복원할 수 없습니다.')
    p['feed_type']=p.product_code.str.split('-').str[0].map({'P001':'볏짚','P002':'배합사료','P003':'옥수수 사일리지'})
    return dict(frames=f,products=p,pf=pf,ff=ff,model=model,meta=meta,base=common,days=days,scope=n['combos'])

# 원장 순서 LOT 누계가 음수인지 검사하고 품질/만료/상품차단을 반영해 가용 재고·미입고·미출고·조달 참고표를 반환한다.
# 장부량과 가용량은 다르다. 수량은 센트 정수로 대조하며 입출고 양쪽의 동일 원장 중복 참조를 거부한다.
def current_and_pending(ctx):
    f=ctx['frames'];base=ctx['base'];p=ctx['products'];pid=p.set_index('product_id');lots=f['lots'].copy();mov=f['stock_movements'].copy()
    require(mov.idempotency_key.is_unique and mov.quantity_delta_kg.ne(0).all(),'MOVEMENT_INVALID','원장 키 중복/0 증감')
    require(np.allclose(mov.quantity_delta_kg*100,cents(mov.quantity_delta_kg),atol=1e-5,rtol=0),'QUANTITY_PRECISION','원장 2자리 수량 오류')
    mov=mov[pd.to_datetime(mov.occurred_at)<base+pd.Timedelta(days=1)].copy();mov['c']=cents(mov.quantity_delta_kg)
    ordered=mov.sort_values(['occurred_at','movement_id']);require(ordered.groupby('lot_id').c.cumsum().ge(0).all(),'NEGATIVE_LOT','LOT 거래 순서 음수')
    lots['book_stock_kg']=lots.lot_id.map(mov.groupby('lot_id').c.sum()).fillna(0)/100
    lots=lots.merge(p[['product_id','business_id','product_code','product_name','feed_type','feeding_stage','is_active','supply_status','safety_stock_kg']],on='product_id',validate='many_to_one')
    lots['expires_on']=date(lots.expires_on);lots['expired']=lots.expires_on<base;lots['quality_blocked']=lots.quality_status.ne('AVAILABLE');lots['product_blocked']=lots.is_active.ne('Y')|lots.supply_status.ne('AVAILABLE')
    lots['unavailable']=lots[['expired','quality_blocked','product_blocked']].any(axis=1);lots['available_stock_kg']=lots.book_stock_kg.where(~lots.unavailable,0);lots['unavailable_stock_kg']=lots.book_stock_kg-lots.available_stock_kg
    lots['expired_stock_kg']=lots.book_stock_kg.where(lots.expired,0);lots['quality_blocked_stock_kg']=lots.book_stock_kg.where(lots.quality_blocked,0);lots['expiring_stock_kg']=lots.available_stock_kg.where(lots.expires_on.between(ctx['days'][0],ctx['days'][-1]),0)
    def details(item,header,key,state,time,qty):
        h=known_by(f[header],base,time);h=h[h[state]=='CONFIRMED'];d=f[item].merge(h,on=key,validate='many_to_one')
        return d
    ri=details('receipt_items','receipts','receipt_id','receipt_status','received_at','received_qty_kg')
    si=details('shipment_items','shipments','shipment_id','shipment_status','shipped_at','shipped_qty_kg')
    require(ri.movement_id.notna().all() and si.movement_id.notna().all() and ri.movement_id.is_unique and si.movement_id.is_unique and set(ri.movement_id).isdisjoint(si.movement_id),'DETAIL_MOVEMENT_INVALID','입출고 원장 연결 중복/누락')
    mi=mov.set_index('movement_id');lp=f['lots'].set_index('lot_id').product_id;oi=f['order_items'].set_index('order_item_id');sp=f['supplier_products'].set_index('supplier_product_id');poi=f['purchase_order_items'].set_index('purchase_order_item_id')
    for d,qty,sign in [(ri,'received_qty_kg',1),(si,'shipped_qty_kg',-1)]:
        require(d.movement_id.isin(mi.index).all() and d.lot_id.eq(d.movement_id.map(mi.lot_id)).all() and np.array_equal(cents(d[qty])*sign,cents(d.movement_id.map(mi.quantity_delta_kg))),'DETAIL_MOVEMENT_INVALID','입출고 상세/기준일 원장 불일치')
    unlinked=mov[~mov.movement_id.isin(set(ri.movement_id)|set(si.movement_id))]
    require(unlinked.reason.notna().all() and unlinked.reason.astype(str).str.strip().ne('').all(),'UNLINKED_MOVEMENT_INVALID','연결 없는 원장은 초기/조정 사유가 필요합니다.')
    require(ri.lot_id.map(lp).eq(ri.purchase_order_item_id.map(poi.supplier_product_id).map(sp.product_id)).all() and si.lot_id.map(lp).eq(si.order_item_id.map(oi.product_id)).all(),'PRODUCT_LINK_INVALID','상세 LOT/상품 불일치')
    po=known_by(f['purchase_orders'],base,'ordered_at');po=po[po.purchase_order_status=='CONFIRMED'];pending=f['purchase_order_items'].merge(po,on='purchase_order_id',validate='many_to_one').merge(f['supplier_products'][['supplier_product_id','supplier_id','product_id']],on='supplier_product_id',validate='many_to_one')
    received=ri.assign(c=cents(ri.received_qty_kg)).groupby('purchase_order_item_id').c.sum();pending['received_to_base_kg']=pending.purchase_order_item_id.map(received).fillna(0)/100;pending['remaining_kg']=(cents(pending.ordered_qty_kg)-pending.purchase_order_item_id.map(received).fillna(0))/100
    require(pending.remaining_kg.ge(0).all(),'OVER_RECEIPT','발주 초과 입고');pending=pending[pending.remaining_kg>0].copy();pending['expected_receipt_date']=date(pending.expected_receipt_date);pending['overdue']=pending.expected_receipt_date<=base;pending['business_id']=pending.product_id.map(pid.business_id)
    require(pending.supplier_id.map(f['suppliers'].set_index('supplier_id').business_id).eq(pending.business_id).all(),'TENANT_INVALID','공급업체 소속 불일치')
    orders=known_by(f['orders'],base,'ordered_at');orders=orders[orders.order_status=='CONFIRMED'];back=f['order_items'].merge(orders,on='order_id',validate='many_to_one')
    shipped=si.assign(c=cents(si.shipped_qty_kg)).groupby('order_item_id').c.sum();back['shipped_to_base_kg']=back.order_item_id.map(shipped).fillna(0)/100;back['remaining_kg']=(cents(back.ordered_qty_kg)-back.order_item_id.map(shipped).fillna(0))/100
    require(back.remaining_kg.ge(0).all(),'OVER_SHIPMENT','주문 초과 출고');back=back[back.remaining_kg>0].copy();back['expected_delivery_date']=date(back.expected_delivery_date);back['overdue']=back.expected_delivery_date<=base;back['business_id']=back.product_id.map(pid.business_id)
    require(back.farm_id.map(f['farms'].set_index('farm_id').business_id).eq(back.business_id).all(),'TENANT_INVALID','주문 농가/상품 소속 오류')
    cols=['book_stock_kg','available_stock_kg','unavailable_stock_kg','expired_stock_kg','quality_blocked_stock_kg','expiring_stock_kg']
    available=p.merge(lots.groupby('product_id')[cols].sum(),on='product_id',how='left');available[cols]=available[cols].fillna(0)
    # 알려진 주문 예정 납기와 출고 실적을 따로 측정한다. 농가 기본값0을 실측치로 부르지 않는다.
    history=f['orders'].merge(f['farms'][['farm_id','business_id','delivery_lead_days']],on='farm_id');history=known_by(history,base,'ordered_at');history=history[history.order_status=='CONFIRMED'];history['planned_lead_days']=(date(history.expected_delivery_date)-date(history.ordered_at)).dt.days
    lag=history.groupby(['business_id','farm_id']).planned_lead_days.agg(['count','mean','median','min','max']).reset_index();lag['empirical_lead_days']=lag['median'].add(.5).apply(math.floor).clip(lower=0);lag['master_lead_days']=lag.farm_id.map(f['farms'].set_index('farm_id').delivery_lead_days).fillna(0);lag['master_default_applied']=lag.farm_id.map(f['farms'].set_index('farm_id').delivery_lead_days).isna()
    shipping=si.merge(oi[['order_id','product_id']],left_on='order_item_id',right_index=True).merge(orders[['order_id','ordered_at','expected_delivery_date','farm_id']],on='order_id');shipping['order_to_shipment_days']=(date(shipping.shipped_at)-date(shipping.ordered_at)).dt.days;shipping['delay_after_due_days']=(date(shipping.shipped_at)-date(shipping.expected_delivery_date)).dt.days
    shipping['business_id']=shipping.product_id.map(pid.business_id)
    shipment_stats=shipping.groupby(['business_id','product_id']).agg(detail_rows=('shipment_item_id','size'),mean_order_to_shipment_days=('order_to_shipment_days','mean'),max_order_to_shipment_days=('order_to_shipment_days','max'),late_details=('delay_after_due_days',lambda s:int(s.gt(0).sum()))).reset_index()
    partial=pd.DataFrame({'order_item_id':si.order_item_id,'shipment_id':si.shipment_id}).groupby('order_item_id').shipment_id.nunique();shipment_stats['note']='부분 출고 품목 전체 수='+str(int(partial.gt(1).sum()))
    return dict(lots=lots,available=available,pending=pending,backlog=back,lag=lag,shipment_stats=shipment_stats)

# 시나리오별 입고 지연/미확보와 수요 격자를 반환한다. BASE는 max(확정 미출고,예측), SUM은 합산이라 중복 수요 가정이 다르다.
def schedules(ctx,state,scenario):
    policy,delay,include_late,include_future=SCENARIOS[scenario];days=ctx['days'];base=ctx['base']
    rec=state['pending'].copy();rec['analysis_date']=rec.expected_receipt_date+pd.Timedelta(days=delay);rec['late_bucket_kg']=0.
    if include_late:rec.loc[rec.overdue,'analysis_date']=days[0];rec.loc[rec.overdue,'late_bucket_kg']=rec.loc[rec.overdue,'remaining_kg']
    else:rec=rec[~rec.overdue].copy()
    if not include_future:rec=rec.iloc[:0].copy()
    back=state['backlog'].copy();back['analysis_date']=back.expected_delivery_date;back.loc[back.overdue,'analysis_date']=days[0]
    if scenario=='OVERDUE_SHIPMENTS_UNSCHEDULED':back=back[~back.overdue].copy()
    forecast=ctx['pf'][['business_id','product_id','forecast_date','predicted_kg']].rename(columns={'forecast_date':'analysis_date','predicted_kg':'future_order_kg'})
    shifted=pd.DataFrame()
    if policy=='SHIFT_SUM':
        ff=ctx['ff'].merge(state['lag'][['farm_id','empirical_lead_days']],on='farm_id',how='left',validate='many_to_one')
        require(ff.empirical_lead_days.notna().all(),'DELIVERY_DATA_UNKNOWN','예정 납기 관측 없는 농가: 출고일 전환 불가')
        ff['analysis_date']=ff.forecast_date+pd.to_timedelta(ff.empirical_lead_days,unit='D');shifted=ff.copy();forecast=ff.groupby(['business_id','product_id','analysis_date'],as_index=False).predicted_kg.sum().rename(columns={'predicted_kg':'future_order_kg'})
    grid=ctx['pf'][['business_id','product_id','forecast_date']].rename(columns={'forecast_date':'analysis_date'})
    for frame,qty,outname in [(forecast,'future_order_kg','forecast_planned_kg'),(back,'remaining_kg','confirmed_pending_kg'),(rec,'remaining_kg','scheduled_receipt_kg'),(rec,'late_bucket_kg','delayed_receipt_assumed_kg')]:
        g=frame.groupby(['product_id','analysis_date'])[qty].sum().rename(outname)
        grid=grid.merge(g,on=['product_id','analysis_date'],how='left');grid[outname]=grid[outname].fillna(0)
    grid=grid.merge(ctx['pf'][['product_id','forecast_date','predicted_kg']].rename(columns={'forecast_date':'analysis_date','predicted_kg':'future_order_kg'}),on=['product_id','analysis_date'],validate='one_to_one')
    grid['planned_demand_kg']=np.maximum(grid.confirmed_pending_kg,grid.forecast_planned_kg) if policy=='MAX' else grid.confirmed_pending_kg+grid.forecast_planned_kg
    return grid,shifted

# 초기 가용 LOT·일자·수요/입고 kg로 분석용 FEFO 버킷을 갱신한다. 실물 LOT/거래를 생성하지 않는다.
# 순재고=물리재고-미충족 잔량이며 전일 순재고+입고-수요-만료 손실의 수지와 일치해야 한다. 만료일 당일까지는 사용 가능하다.
def simulate_product(initial_lots,days,demand_values,receipts,safety,additions=None):
    """분석용 FEFO 버킷만 추적. 실물 LOT/거래를 만들지 않는다."""
    buckets=[dict(q=float(x['q']),expiry=x.get('expiry'),key=x.get('key','known')) for x in initial_lots];back=0.;rows=[];audit=[]
    for day,need,inc in zip(days,demand_values,receipts):
        prev=sum(x['q'] for x in buckets);old_back=back;expired=0.
        for x in buckets:
            if x['expiry'] is not None and pd.Timestamp(x['expiry'])<day and x['q']>0:
                expired+=x['q'];audit.append(dict(analysis_date=day,bucket=x['key'],expired_remaining_kg=x['q']));x['q']=0.
        extra=float((additions or {}).get(day,0));incoming=float(inc)+extra
        if incoming>0:buckets.append(dict(q=incoming,expiry=None,key='ANALYTICAL_INCOMING_UNKNOWN_EXPIRY'))
        available=sum(x['q'] for x in buckets);served=min(available,float(need)+old_back);left=served
        for x in sorted(buckets,key=lambda x:pd.Timestamp(x['expiry']) if x['expiry'] is not None else pd.Timestamp.max):
            take=min(x['q'],left);x['q']-=take;left-=take
        new_unmet=max(0.,float(need)-max(0.,served-old_back));back=max(0.,old_back+float(need)-served);physical=sum(x['q'] for x in buckets);net=physical-back
        require(abs(net-((prev-old_back)+incoming-float(need)-expired))<1e-6,'STOCK_EQUATION_INVALID','순재고 수지 불일치')
        rows.append(dict(analysis_date=day,previous_physical_kg=prev,previous_backlog_kg=old_back,previous_net_kg=prev-old_back,incoming_kg=incoming,recommended_incoming_kg=extra,expired_remaining_kg=expired,planned_demand_kg=float(need),fulfilled_kg=served,new_unmet_kg=new_unmet,carry_unmet_kg=back,physical_stock_kg=physical,net_stock_kg=net,safety_stock_kg=safety,below_safety=net<safety-1e-8))
    return pd.DataFrame(rows),pd.DataFrame(audit,columns=['analysis_date','bucket','expired_remaining_kg'])

# 상품별 공급 가능 상태와 시나리오 일정을 simulate_product로 넘겨 일별 표·만료 감사·출고일 전환표를 반환한다.
def project(ctx,state,scenario='BASE',additions=None):
    grid,shifted=schedules(ctx,state,scenario);outputs=[];expiry=[]
    for p in ctx['products'].itertuples():
        g=grid[grid.product_id==p.product_id].sort_values('analysis_date');ls=state['lots'];ls=ls[(ls.product_id==p.product_id)&(ls.available_stock_kg>0)]
        initial=[dict(q=x.available_stock_kg,expiry=x.expires_on,key=str(x.lot_id)) for x in ls.itertuples()]
        usable=g.scheduled_receipt_kg.to_numpy() if p.is_active=='Y' and p.supply_status=='AVAILABLE' else np.zeros(len(g))
        sim,ex=simulate_product(initial,ctx['days'],g.planned_demand_kg.to_numpy(),usable,p.safety_stock_kg,(additions or {}).get(p.product_id))
        for name,value in [('business_id',p.business_id),('product_id',p.product_id),('product_name',p.product_name),('product_code',p.product_code),('feed_type',p.feed_type),('feeding_stage',p.feeding_stage),('forecast_base_date',ctx['base']),('model_version',ctx['model']['version']),('scenario',scenario)]:sim[name]=value
        sim=sim.merge(g.drop(columns=['planned_demand_kg','business_id']),on='analysis_date',suffixes=('','_grid'));sim=sim.drop(columns=['product_id_grid'])
        ex['product_id']=p.product_id;outputs.append(sim);expiry.append(ex)
    return pd.concat(outputs,ignore_index=True),pd.concat(expiry,ignore_index=True),shifted

# 안전재고 미달과 실제 수요 미충족을 나눠 최초일·일수·누적량을 계산한다. 부족0이어도 안전재고 미달이면 주의다.
def risk(ctx,state,projection):
    rows=[];avail=state['available'].set_index('product_id');f=ctx['frames']
    eligible=supplier_candidates(ctx,state)
    for (scenario,pid),g in projection.groupby(['scenario','product_id']):
        g=g.sort_values('analysis_date');p=avail.loc[pid];below=g[g.below_safety];short=g[g.new_unmet_kg>1e-8];restricted=p.is_active!='Y' or p.supply_status!='AVAILABLE' or not eligible[(eligible.product_id==pid)&eligible.eligible].shape[0]
        rows.append(dict(scenario=scenario,business_id=p.business_id,product_id=pid,product_code=p.product_code,product_name=p.product_name,feed_type=p.feed_type,feeding_stage=p.feeding_stage,current_available_kg=p.available_stock_kg,safety_stock_kg=p.safety_stock_kg,total_forecast_orders_kg=g.future_order_kg.sum(),total_planned_demand_kg=g.planned_demand_kg.sum(),scheduled_receipts_kg=g.scheduled_receipt_kg.sum(),min_net_stock_kg=g.net_stock_kg.min(),ending_net_stock_kg=g.net_stock_kg.iloc[-1],ending_physical_kg=g.physical_stock_kg.iloc[-1],first_safety_breach=below.analysis_date.min(),first_shortage_date=short.analysis_date.min(),shortage_days=len(short),max_shortage_kg=max(0,-g.net_stock_kg.min()),unmet_at_due_kg=g.new_unmet_kg.sum(),ending_backlog_kg=g.carry_unmet_kg.iloc[-1],expiry_loss_kg=g.expired_remaining_kg.sum(),inventory_risk='부족' if len(short) else ('주의' if len(below) else '정상'),supply_restricted=bool(restricted),data_status='시나리오 계산 가능; 상태 시점/미래 LOT 가용성 가정',final_protection_status='실제 검토주기/신규 상품 발주단위 미확정'))
    return pd.DataFrame(rows)

# 공급업체·상품의 같은 소속과 활성 상태를 확인해 후보를 만든다. 과거 발주배수/검토일은 참고이며 신규 정책으로 승인하지 않는다.
def supplier_candidates(ctx,state):
    f=ctx['frames'];p=ctx['products'];d=f['supplier_products'].merge(f['suppliers'][['supplier_id','business_id','supplier_name','is_active']],on='supplier_id',suffixes=('_link','_supplier')).merge(p[['product_id','business_id','product_name','product_code','is_active','supply_status']],on='product_id',suffixes=('_supplier','_product'))
    require(d.business_id_supplier.eq(d.business_id_product).all(),'SUPPLIER_TENANT_INVALID','공급업체-상품 다른 사업자')
    reference=ctx['meta'].get('reference_policy',{})
    d['business_id']=d.business_id_product;d['eligible']=d.is_active_link.eq('Y')&d.is_active_supplier.eq('Y')&d.is_active.eq('Y')&d.supply_status.eq('AVAILABLE');d['reference_multiple_kg']=d.product_code.str[:4].map(reference.get('multiple_by_base_feed',{}));d['operational_order_multiple_kg']=np.nan;d['minimum_order_kg']=np.nan;d['reference_review_days']=reference.get('review_days');d['operational_review_days']=np.nan
    ri=f['receipt_items'].merge(f['receipts'],on='receipt_id');ri=known_by(ri,ctx['base'],'received_at');ri=ri[ri.receipt_status=='CONFIRMED'];history=ri.merge(f['purchase_order_items'],on='purchase_order_item_id').merge(f['purchase_orders'],on='purchase_order_id');history=known_by(history,ctx['base'],'ordered_at');history['actual_lead_days']=(date(history.received_at)-date(history.ordered_at)).dt.days;history['delay_days']=(date(history.received_at)-date(history.expected_receipt_date)).dt.days
    stats=history.groupby('supplier_product_id').agg(completed_receipt_details=('receipt_item_id','size'),mean_actual_lead_days=('actual_lead_days','mean'),late_receipt_details=('delay_days',lambda s:int(s.gt(0).sum()))).reset_index()
    d=d.merge(stats,on='supplier_product_id',how='left');d['calendar_basis']='달력일 분석 가정; 영업일 정보 없음';return d

# 검토순수량=max(0,안전재고-7일 최저 순재고)에서 납기상 도착 가능한 부분을 산정한다. 납기는 달력일 가정이다.
# 최종 발주량·MOQ·상품별 운영 배수는 미확정 NaN을 유지한다. 가상 입고 효과만 검증하며 실제 확정 발주를 생성하지 않는다.
def recommend(ctx,state,projection,risks):
    candidates=supplier_candidates(ctx,state);rows=[];effect=[]
    for scenario in projection.scenario.unique():
        additions={};before=projection[projection.scenario==scenario];rr=risks[risks.scenario==scenario].set_index('product_id')
        for p in ctx['products'].itertuples():
            g=before[before.product_id==p.product_id].sort_values('analysis_date');r=rr.loc[p.product_id];cand=candidates[(candidates.product_id==p.product_id)&candidates.eligible].sort_values(['lead_time_days','supplier_id']);row=dict(scenario=scenario,business_id=p.business_id,product_id=p.product_id,product_code=p.product_code,product_name=p.product_name,forecast_base_date=ctx['base'],safety_stock_kg=p.safety_stock_kg,selected_supplier_id=np.nan,lead_time_days=np.nan,earliest_receipt_date=pd.NaT,target_receipt_date=pd.NaT,safety_order_date=pd.NaT,shortage_last_order_date=pd.NaT,pure_required_7d_kg=max(0.,p.safety_stock_kg-g.net_stock_kg.min()),recommended_7d_kg=0.,final_recommended_qty_kg=np.nan,full_protection_calculable=False,reference_review_days=None,protection_days=np.nan,additional_forecast_from=ctx['days'][-1]+pd.Timedelta(days=1),additional_forecast_to=pd.NaT,order_multiple_status='신규 단계 상품별 단위/MOQ 미확정; 포장중량 사용 안 함',execution_context='기준일 당시 모의 의사결정. 실제 실행 시 최신자료/시각으로 재산정',status='PARTIAL_7DAY_ONLY',urgent=False)
            if not len(cand):row['status']='SUPPLY_RESTRICTED';rows.append(row);continue
            c=cand.iloc[0];lead=int(c.lead_time_days);earliest=max(ctx['base']+pd.Timedelta(days=lead),ctx['days'][0]);target=r.first_safety_breach if pd.notna(r.first_safety_breach) else pd.NaT
            row.update(selected_supplier_id=int(c.supplier_id),lead_time_days=lead,earliest_receipt_date=earliest,target_receipt_date=target,safety_order_date=target-pd.Timedelta(days=lead) if pd.notna(target) else pd.NaT,shortage_last_order_date=r.first_shortage_date-pd.Timedelta(days=lead) if pd.notna(r.first_shortage_date) else pd.NaT,protection_days=np.nan,additional_forecast_to=pd.NaT)
            review=ctx['meta'].get('reference_policy',{}).get('review_days');row['reference_review_days']=review;row['reference_protection_days']=lead+review if review is not None else np.nan;row['protection_days']=np.nan
            arrival=max(earliest,target) if pd.notna(target) else pd.NaT
            row['assumed_receipt_date']=arrival;row['feasible_order_date']=arrival-pd.Timedelta(days=lead) if pd.notna(arrival) else pd.NaT
            protection_end=(arrival if pd.notna(arrival) else earliest)+pd.Timedelta(days=review) if review is not None else pd.NaT
            row['additional_forecast_from']=ctx['days'][-1]+pd.Timedelta(days=1) if pd.notna(protection_end) and protection_end>ctx['days'][-1] else pd.NaT
            row['additional_forecast_to']=protection_end if pd.notna(protection_end) and protection_end>ctx['days'][-1] else pd.NaT
            future=g[g.analysis_date>=arrival] if pd.notna(arrival) else g.iloc[:0]
            if row['pure_required_7d_kg']>1e-8:
                q=max(0.,p.safety_stock_kg-future.net_stock_kg.min()) if len(future) else 0.
                row['recommended_7d_kg']=q;row['urgent']=bool(pd.notna(target) and target<earliest);row['status']='PARTIAL_7D_TOO_LATE_FOR_FIRST_BREACH' if row['urgent'] else 'PARTIAL_7DAY_ONLY'
                if q>0:additions[p.product_id]={arrival:q}
            else:row['status']='NO_NEW_NEED_IDENTIFIED_7D_FULL_PERIOD_UNKNOWN'
            row['past_order_deadline']=bool(pd.notna(row['safety_order_date']) and row['safety_order_date']<ctx['base']);row['normal_lead_can_prevent_first_shortage']=bool(pd.isna(r.first_shortage_date) or earliest<=r.first_shortage_date)
            rows.append(row)
        after,_,_=project(ctx,state,scenario,additions);after['recommendation_assumption']='선정 후보가 최단 납기에 전량 도착하고 7일 내 품질 문제가 없다는 가정';effect.append(after)
    recommendations=pd.DataFrame(rows);effects=pd.concat(effect,ignore_index=True)
    # 반복 최적화하지 않는다. 유통기한 미확인 입고 가정의 7일 순수 kg 부분 산정이다.
    check=risks.merge(risk(ctx,state,effects),on=['scenario','product_id'],suffixes=('_before','_after'))
    require((check.unmet_at_due_kg_after<=check.unmet_at_due_kg_before+1e-6).all(),'RECOMMENDATION_EFFECT_INVALID','권장 입고로 부족 증가')
    return recommendations,candidates,effects,check
