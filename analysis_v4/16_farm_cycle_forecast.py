# 학습 안내: 농가·상품별 과거 주문 주기와 소비량으로 A/B 예측을 만든 뒤 사업자 상품으로 합산한다.
# 학습 관점: 순차 원점 / 사사오입·지연 처리 / 관측 결측 / MAE·RMSE·합계오차.
"""37단계: 농가별 과거 주문 주기·소비량을 합산한 7일 예측.
기존 파일/Oracle CSV/기존 ZIP은 읽기 전용이며 38단계 비교·튜닝은 하지 않는다.
실행: condamin python analysis_v4/16_farm_cycle_forecast.py
"""
from pathlib import Path
import hashlib
import json
import math
from collections import Counter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent.parent
ORACLE=ROOT/'data/oracle_v4'
OUT=ROOT/'data/processed_v4'
HORIZON=7
RECENT_ORDERS=5
CONSUMPTION_DAYS=30
MIN_CONSUMPTION_OBSERVATIONS=7
MODELS=['Farm Cycle A','Farm Cycle B']
SOURCE_POLICY={'SIMULATED'}


# 표를 단계 전용 CSV로 저장한다. 입력은 DataFrame과 파일명이며 계산 결과를 반환하지 않는다.
def save(frame,name):
    frame.to_csv(OUT/name,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')


# 해시 사전을 반환해 연구 실행 전후 기존 파일 보존을 검사한다. 이번 주석 작업은 이 연구 함수를 실행하지 않는다.
def protect_existing():
    # 이번 단계 전용 산출물만 재실행 시 갱신 가능하다. 나머지는 전부 해시로 보존한다.
    paths=[]
    for folder in ['data','analysis','analysis_v4','etl']:
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths.extend(ROOT.glob('*.zip'))
    protected={}
    for p in paths:
        if '__pycache__' in p.parts or p.name=='16_farm_cycle_forecast.py':continue
        if p.is_relative_to(OUT) and (p.name.startswith('farm_cycle_') or p.name.startswith('16_farm_cycle_')):continue
        protected[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return protected


# origin_index는 달력의 기준일 인덱스다. 이력과 소비 배열에서 이 인덱스 이하만 사용해 모델×농가조합×7일 예측과 통계 목록을 반환한다.
# 평균 간격은 일, 최근 주문은 kg다. 날짜 주기는 floor(평균+0.5)로 반올림하고 최소1일을 적용한다.
def origin_forecast(origin_index,histories,consumption,combo_rows,calendar,collect=True):
    """입력 이력에서 기준일 이하만 자른다. 미래 실제 주문/소비값은 예측에 사용하지 않는다."""
    predictions=np.zeros((len(MODELS),len(combo_rows),HORIZON),dtype=float)
    statistics=[]
    for k,combo in enumerate(combo_rows):
        event_days,event_qty=histories[k]
        stop=np.searchsorted(event_days,origin_index,side='right')
        days=event_days[:stop];quantities=event_qty[:stop]
        intervals=np.diff(days)
        last=int(days[-1]) if len(days) else None
        mean=float(intervals.mean()) if len(intervals) else np.nan
        period=max(1,int(math.floor(mean+0.5))) if len(intervals) else None
        recent_qty=quantities[-RECENT_ORDERS:]
        qty_a=float(recent_qty.mean()) if len(recent_qty) else 0.0
        # 최근 30개 달력일 중 수집된 값만 사용한다. NaN과 관측된 0은 구분한다.
        start=max(0,origin_index-CONSUMPTION_DAYS+1)
        window=consumption[k,start:origin_index+1]
        observed=np.isfinite(window);count=int(observed.sum())
        observed_days=np.flatnonzero(observed)+start
        consume_mean=float(window[observed].mean()) if count else np.nan
        if count==CONSUMPTION_DAYS:
            consumption_policy='FULL_30_DAYS'
        elif count>=MIN_CONSUMPTION_OBSERVATIONS:
            consumption_policy='OBSERVED_DAYS_MEAN'
        else:
            consumption_policy='RECENT_ORDER_QTY_FALLBACK'
        valid_cycle=period is not None
        # B 수량에는 원래 실수 평균 간격, 날짜에는 정수 반올림 간격을 사용한다.
        # A는 최근5회 주문 kg 평균, B는 관측 소비 kg/일×실수 평균 간격 일이다. 소비7일 미만이면 A로 대체하고 실제0과 NaN을 구분한다.
        qty_b=consume_mean*mean if valid_cycle and count>=MIN_CONSUMPTION_OBSERVATIONS else qty_a
        skipped=0;next_due=None;event_count=0
        if valid_cycle:
            next_due=last+period
            # 지나간 예정일은 주기만큼 전진해 첫 미래일을 잡는다. 과거 미주문 kg를 백로그로 이월하지 않으며 미래 실제 주문일도 보지 않는다.
            if next_due<=origin_index:
                skipped=(origin_index-next_due)//period+1
                next_due+=skipped*period
            for due in range(next_due,origin_index+HORIZON+1,period):
                horizon=due-origin_index-1
                predictions[0,k,horizon]=qty_a
                predictions[1,k,horizon]=qty_b
                event_count+=1
        if collect:
            statistics.append(dict(
                origin_date=calendar[origin_index],business_id=combo.business_id,
                farm_id=combo.farm_id,product_id=combo.product_id,product_name=combo.product_name,
                product_code=combo.product_code,feeding_stage=combo.feeding_stage,
                order_days=len(days),interval_count=len(intervals),
                interval_mean_days=mean,interval_median_days=float(np.median(intervals)) if len(intervals) else np.nan,
                interval_std_days=float(np.std(intervals,ddof=1)) if len(intervals)>1 else np.nan,
                interval_min_days=int(intervals.min()) if len(intervals) else np.nan,
                interval_max_days=int(intervals.max()) if len(intervals) else np.nan,
                applied_interval_days=period,
                last_order_date=calendar[last] if last is not None else pd.NaT,
                recent_order_count=len(recent_qty),recent_5_mean_order_kg=qty_a if len(recent_qty) else np.nan,
                consumption_observation_days=count,consumption_missing_days=len(window)-count,
                recent_30_mean_consumption_kg=consume_mean,
                latest_consumption_date=calendar[observed_days[-1]] if count else pd.NaT,
                consumption_policy=consumption_policy,
                history_policy='READY' if valid_cycle else 'NO_FORECAST_FEWER_THAN_2_ORDER_DAYS',
                expected_order_date=calendar[origin_index]+pd.Timedelta(days=next_due-origin_index) if next_due is not None else pd.NaT,
                skipped_overdue_occurrences=skipped,forecast_order_occurrences=event_count,
                farm_cycle_a_qty_per_event_kg=qty_a if valid_cycle else 0.0,
                farm_cycle_b_qty_per_event_kg=qty_b if valid_cycle else 0.0))
    return predictions,statistics


# 입력은 실제/예측과 오차 열이 있는 결과 표다. 일별 MAE·RMSE·Bias와 원점별7일 합계 MAE를 상품별 표로 반환한다.
def evaluate(result):
    keys=['business_id','product_id','product_name','model']
    metrics=result.groupby(keys,as_index=False).agg(MAE=('absolute_error','mean'),MSE=('squared_error','mean'),Bias=('error','mean'))
    metrics['RMSE']=np.sqrt(metrics.pop('MSE'))
    weekly=result.groupby(keys+['origin_date'],as_index=False).agg(a=('actual_kg','sum'),p=('predicted_kg','sum'))
    weekly['ae']=(weekly.p-weekly.a).abs()
    return metrics.merge(weekly.groupby(keys,as_index=False).agg(MAE_7days=('ae','mean')),on=keys,validate='one_to_one')[keys+['MAE','RMSE','MAE_7days','Bias']]


# 작은 합성 사례로 부족 이력·결측·관측0·반올림·지연의 분기 정책을 확인한다. 실제 자료가 정상이어도 경계 정의를 확인하기 위한 함수다.
def policy_tests():
    """실제 자료에서 예외가 0건이어도 경계 정책은 작은 결정적 사례로 확인한다."""
    from types import SimpleNamespace
    combo=[SimpleNamespace(business_id=1,farm_id=1,product_id=1,product_name='정책 검증용',product_code='TEST',feeding_stage='TEST')]
    calendar=pd.date_range('2021-01-01',periods=100)
    hist=[(np.array([0,2]),np.array([10.,20.]))];con=np.ones((1,100))*3
    p,st=origin_forecast(2,hist,con,combo,calendar)
    assert np.count_nonzero(p[0])==3 and np.all(p[0,0,[1,3,5]]==15),'7일 내 여러 주문'
    assert st[0]['consumption_policy']=='RECENT_ORDER_QTY_FALLBACK' and np.array_equal(p[0],p[1]),'7일 미만 대체'
    p,st=origin_forecast(8,hist,con,combo,calendar)
    assert st[0]['skipped_overdue_occurrences']==3 and st[0]['expected_order_date']==calendar[10],'지연 시 위상 유지'
    hist=[(np.array([0]),np.array([10.]))]
    p,st=origin_forecast(40,hist,con,combo,calendar)
    assert not p.any() and st[0]['history_policy']!='READY','주문 이력 부족'
    hist=[(np.array([0,2,5]),np.array([10.,20.,30.]))]
    con[0,20:40]=np.nan;con[0,40]=0
    p,st=origin_forecast(40,hist,con,combo,calendar)
    assert st[0]['applied_interval_days']==3,'0.5 사사오입'
    assert st[0]['consumption_observation_days']==10 and st[0]['consumption_missing_days']==20
    assert st[0]['consumption_policy']=='OBSERVED_DAYS_MEAN' and abs(st[0]['recent_30_mean_consumption_kg']-2.7)<1e-12,'결측/실제 0 구분'
    return True


# 통계·예측·지표 표를 입력받아 원래 계산값의 PNG를 저장한다. 새 학습이나 예측을 하는 함수는 아니다.
def plots(statistics,result,summary,products,origins):
    plt.rcParams['font.family']='Malgun Gothic';plt.rcParams['axes.unicode_minus']=False
    folder=OUT/'figures';folder.mkdir(exist_ok=True)
    initial=statistics[statistics.origin_date==origins[0]]
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    frequencies=initial.applied_interval_days.value_counts().sort_index()
    axes[0].bar(frequencies.index,frequencies.values);axes[0].set(xlabel='적용 주문 간격(일)',ylabel='농가·상품 조합 수',title='최초 기준일의 주문 간격 분포')
    axes[1].hist(initial.interval_std_days.dropna(),bins=10);axes[1].set(xlabel='주문 간격 표준편차(일)',ylabel='조합 수',title='기준일까지의 실제 간격 표준편차')
    fig.tight_layout();fig.savefig(folder/'16_farm_cycle_01_interval_distribution.png',dpi=140);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5));summary.loc[MODELS,['MAE','RMSE']].plot.bar(ax=ax,rot=0);ax.set(ylabel='오차(kg)',title='Farm Cycle A·B 일별 오차');fig.tight_layout();fig.savefig(folder/'16_farm_cycle_02_daily_metrics.png',dpi=140);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5));summary.loc[MODELS,'MAE_7days'].plot.bar(ax=ax,rot=0);ax.set(ylabel='7일 누적 MAE(kg)',title='Farm Cycle A·B 7일 누적 오차');fig.tight_layout();fig.savefig(folder/'16_farm_cycle_03_weekly_metrics.png',dpi=140);plt.close(fig)
    business=products.business_id.min();selected=products[(products.business_id==business)&products.product_code.str.startswith('P002-')].sort_values('product_code')
    assert not selected.empty,'대표 배합사료 코드 없음'
    fig,axes=plt.subplots(len(selected),1,figsize=(14,4*len(selected)),squeeze=False)
    for ax,product in zip(axes[:,0],selected.itertuples()):
        sample=result[(result.business_id==business)&(result.product_id==product.product_id)&(result.horizon_day==1)].copy()
        dates=sorted(sample.forecast_date.unique())[-60:];sample=sample[sample.forecast_date.isin(dates)]
        actual=sample.drop_duplicates('forecast_date').sort_values('forecast_date');ax.bar(actual.forecast_date,actual.actual_kg,color='gray',alpha=.35,label='실제 주문량')
        for model,g in sample.groupby('model'):ax.plot(g.sort_values('forecast_date').forecast_date,g.sort_values('forecast_date').predicted_kg,label=model)
        ax.set(title=f'사업자 {business} {product.product_code} {product.product_name} — 1일 후 예측',ylabel='kg');ax.legend();ax.grid(alpha=.2)
    fig.tight_layout();fig.savefig(folder/'16_farm_cycle_04_stage_concentrate_forecast.png',dpi=140);plt.close(fig)


# 입력 소속·센트 단위 합계·기존 평가 키를 대조하고 모든 원점 예측→농가 합산→지표/그림/검증 저장을 연결한다.
def main():
    before=protect_existing();OUT.mkdir(exist_ok=True)
    checks=[]
    def check(name,ok,detail=''):
        checks.append(dict(check=name,status='PASS' if bool(ok) else 'FAIL',detail=str(detail)))
        if not ok:raise AssertionError(name+': '+str(detail))
    def read(folder,name,**kwargs):return pd.read_csv(folder/(name+'.csv'),encoding='utf-8-sig',**kwargs)
    farms=read(ORACLE,'farms');products=read(ORACLE,'products');orders=read(ORACLE,'orders');items=read(ORACLE,'order_items');cons=read(ORACLE,'farm_daily_consumptions')
    daily=read(OUT,'daily_demand_v4',parse_dates=['date']);train=read(OUT,'train_demand_v4',parse_dates=['date']);test=read(OUT,'test_demand_v4',parse_dates=['date'])
    metadata=json.loads((ORACLE/'reports/validation_summary.json').read_text(encoding='utf-8'))
    check('기존 V4 검증 기준과 농가/상품 수 일치',len(farms)==metadata['tables']['farms'] and len(products)==metadata['tables']['products'] and farms.farm_id.is_unique and products.product_id.is_unique,f'농가 {len(farms)}, 상품 {len(products)}')
    expected_dates=pd.date_range(daily.date.min(),daily.date.max());check('일별 수요 중복/기간/상품',not daily.duplicated(['date','business_id','product_id']).any() and daily.groupby('product_id').date.nunique().eq(len(expected_dates)).all() and set(daily.product_id)==set(products.product_id))
    check('기존 학습/평가 구간 유지',train.date.min()==pd.Timestamp('2021-11-22') and train.date.max()==pd.Timestamp('2025-11-20') and test.date.min()==pd.Timestamp('2025-11-21') and test.date.max()==pd.Timestamp('2026-11-21') and train.date.max()<test.date.min())
    combined=pd.concat([train,test]).sort_values(['date','business_id','product_id']).reset_index(drop=True);original=daily.sort_values(['date','business_id','product_id']).reset_index(drop=True)
    check('학습/평가 합집합 일별 자료 일치',combined.equals(original))
    check('주문 원자료 FK',orders.order_id.is_unique and items.order_id.isin(orders.order_id).all() and orders.farm_id.isin(farms.farm_id).all() and items.product_id.isin(products.product_id).all())
    confirmed=orders[(orders.order_status=='CONFIRMED')&orders.data_source.isin(SOURCE_POLICY)].copy();confirmed['date']=pd.to_datetime(confirmed.ordered_at).dt.normalize()
    merged=confirmed.merge(items,on='order_id',validate='one_to_many').merge(farms[['farm_id','business_id']],on='farm_id',validate='many_to_one')
    owner=products.set_index('product_id').business_id
    check('농가/주문 상품 사업자 일치',merged.business_id.eq(merged.product_id.map(owner)).all())
    check('원 주문량 유한 양수/0.01kg',np.isfinite(merged.ordered_qty_kg).all() and merged.ordered_qty_kg.gt(0).all() and np.allclose(merged.ordered_qty_kg*100,np.round(merged.ordered_qty_kg*100),rtol=0,atol=1e-6))
    merged['cents']=(merged.ordered_qty_kg*100).round().astype('int64')
    events=merged.groupby(['farm_id','product_id','date'],as_index=False).agg(cents=('cents','sum'));events['qty']=events.cents/100
    business_map=farms.set_index('farm_id').business_id;recon=events.assign(business_id=events.farm_id.map(business_map)).groupby(['date','business_id','product_id']).cents.sum()
    target=(daily.set_index(['date','business_id','product_id']).demand_kg*100).round().astype('int64').sort_index();recon=recon.reindex(target.index,fill_value=0)
    check('확정 SIMULATED 주문과 기존 일별 수요 정확 일치',np.array_equal(recon.to_numpy(),target.to_numpy()))
    combos=farms[['farm_id','business_id']].merge(products[['product_id','business_id','product_code','product_name','feeding_stage']],on='business_id',validate='many_to_many').sort_values(['business_id','farm_id','product_id']).reset_index(drop=True)
    combo_rows=list(combos.itertuples(index=False));combo_keys=list(zip(combos.farm_id,combos.product_id));combo_index={key:i for i,key in enumerate(combo_keys)};date_index={date:i for i,date in enumerate(expected_dates)}
    check('실제 주문 조합에 마스터 조합 누락 없음',set(zip(events.farm_id,events.product_id)).issubset(combo_index))
    histories=[];groups={(f,p):g.sort_values('date') for (f,p),g in events.groupby(['farm_id','product_id'])}
    for key in combo_keys:
        g=groups.get(key)
        histories.append((np.array([date_index[d] for d in g.date],dtype=int),g.qty.to_numpy(dtype=float)) if g is not None else (np.array([],dtype=int),np.array([],dtype=float)))
    # 소비 배열은 미관측을 NaN으로 시작한다. 주문 수요0과 소비 미수집을 같은 값으로 처리하지 않는다.
    consumption=np.full((len(combos),len(expected_dates)),np.nan)
    cons=cons[cons.data_source.isin(SOURCE_POLICY)].copy();cons['date']=pd.to_datetime(cons.usage_date).dt.normalize()
    check('소비량 UK/유한 비음수',not cons.duplicated(['farm_id','product_id','date']).any() and np.isfinite(cons.consumed_kg).all() and cons.consumed_kg.ge(0).all())
    check('소비 농가·상품·사업자 연결',cons.farm_id.isin(farms.farm_id).all() and cons.product_id.isin(products.product_id).all() and cons.farm_id.map(business_map).eq(cons.product_id.map(owner)).all())
    for row in cons[['farm_id','product_id','date','consumed_kg']].itertuples(index=False):
        if row.date in date_index:consumption[combo_index[row.farm_id,row.product_id],date_index[row.date]]=row.consumed_kg
    test_dates=pd.DatetimeIndex(sorted(test.date.unique()));origins=test_dates[:len(test_dates)-HORIZON+1]-pd.Timedelta(days=1)
    check('평가 기준일 시간 연속',origins.is_unique and len(origins)==len(test_dates)-HORIZON+1 and origins.equals(pd.date_range(origins.min(),origins.max())))
    product_ids=products.sort_values(['business_id','product_id']).product_id.tolist();product_index={p:i for i,p in enumerate(product_ids)};product_info=products.set_index('product_id');combo_product_indices=combos.product_id.map(product_index).to_numpy()
    records=[];all_statistics=[];aggregation_errors=[];saved_predictions={}
    actual=daily.set_index(['date','business_id','product_id']).demand_kg.to_dict()
    mutation_origins={0,len(origins)//2,len(origins)-1}
    for oi,origin in enumerate(origins):
        index=date_index[origin];farm_predictions,stats=origin_forecast(index,histories,consumption,combo_rows,expected_dates)
        all_statistics.extend(stats)
        aggregate=np.zeros((len(MODELS),len(product_ids),HORIZON))
        for k,pindex in enumerate(combo_product_indices):aggregate[:,pindex,:]+=farm_predictions[:,k,:]
        # 다른 집계 경로로 모든 농가/상품/예측일의 합계를 대조한다.
        for m in range(len(MODELS)):
            independent=pd.DataFrame(farm_predictions[m],index=combos.product_id).groupby(level=0).sum().reindex(product_ids).to_numpy()
            aggregation_errors.append(float(np.max(np.abs(independent-aggregate[m]))))
        if oi in mutation_origins:
            # 미래 이력을 삭제하고 미래 소비를 극단값/결측으로 바꿔도 예측이 같은지 확인한다.
            cropped=[]
            for days,qty in histories:
                mask=days<=index;cropped.append((days[mask],qty[mask]))
            mutated=consumption.copy();mutated[:,index+1:]=1e12
            invariant,_=origin_forecast(index,cropped,mutated,combo_rows,expected_dates,collect=False)
            check(f'미래 주문 삭제/소비 변조 불변성 {origin.date()}',np.array_equal(invariant,farm_predictions))
        for m,model in enumerate(MODELS):
            for pi,p in enumerate(product_ids):
                info=product_info.loc[p]
                for h in range(HORIZON):
                    forecast_date=origin+pd.Timedelta(days=h+1)
                    records.append(dict(business_id=info.business_id,product_id=p,product_name=info.product_name,model=model,origin_date=origin,forecast_date=forecast_date,horizon_day=h+1,actual_kg=actual[forecast_date,info.business_id,p],predicted_kg=aggregate[m,pi,h]))
    result=pd.DataFrame(records);statistics=pd.DataFrame(all_statistics)
    result['error']=result.predicted_kg-result.actual_kg;result['absolute_error']=result.error.abs();result['squared_error']=result.error**2
    keys=['business_id','product_id','model','origin_date','forecast_date']
    expected_rows=len(product_ids)*len(origins)*HORIZON*len(MODELS)
    check('예측 행 수 자동 계산',len(result)==expected_rows,f'{len(product_ids)}×{len(origins)}×{HORIZON}×{len(MODELS)}={expected_rows}')
    check('중복/음수/NaN/무한대 없음',not result.duplicated(keys).any() and np.isfinite(result[['actual_kg','predicted_kg','error','absolute_error','squared_error']]).all().all() and result.predicted_kg.ge(0).all())
    check('사업자/상품 포함 및 정확한 7일 범위',set(result.product_id)==set(products.product_id) and set(result.business_id)==set(products.business_id) and (result.forecast_date-result.origin_date).dt.days.eq(result.horizon_day).all() and result.groupby(['model','business_id','product_id','origin_date']).horizon_day.agg(list).map(lambda v:v==list(range(1,HORIZON+1))).all())
    check('농가별 합계 독립 집계 일치',max(aggregation_errors)<1e-8,f'최대 차이 {max(aggregation_errors)}kg')
    check('실제값 기존 평가 데이터 일치',all(pd.Timestamp(d) in set(test_dates) for d in result.forecast_date.unique()))
    valid=statistics.last_order_date.notna();observed=statistics.latest_consumption_date.notna()
    check('모든 통계 원자료 일자 <= 예측 기준일',(statistics.loc[valid,'last_order_date']<=statistics.loc[valid,'origin_date']).all() and (statistics.loc[observed,'latest_consumption_date']<=statistics.loc[observed,'origin_date']).all())
    check('명시적 예외/경계 정책 검증',policy_tests())
    # 기존 MA/RF의 실제 예측 대상 키와 실제량을 대조한다. 기존 결과는 수정하지 않는다.
    for prefix,model in [('ma','MA30'),('rf','Random Forest')]:
        old=read(OUT,prefix+'_forecast_results_v4',parse_dates=['origin_date','forecast_date']);old=old[old.model==model]
        new=result[result.model==MODELS[0]];compare=old.merge(new,on=['business_id','product_id','origin_date','forecast_date','horizon_day'],suffixes=('_old','_new'),validate='one_to_one')
        check(model+' 평가 키/실제량 동일',len(compare)==len(new)==len(old) and np.array_equal(compare.actual_kg_old.to_numpy(),compare.actual_kg_new.to_numpy()))
    metrics=evaluate(result)
    for name,frame in [('farm_cycle_statistics_v4.csv',statistics),('farm_cycle_forecast_results_v4.csv',result),('farm_cycle_forecast_metrics_v4.csv',metrics)]:save(frame,name)
    ma=read(OUT,'ma_forecast_metrics_v4');rf=read(OUT,'rf_forecast_metrics_v4')
    comparison=pd.concat([ma[ma.model=='MA30'],rf[rf.model=='Random Forest'],metrics],ignore_index=True)
    summary=comparison.groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().reindex(['MA30','Random Forest']+MODELS)
    save(summary.reset_index(),'farm_cycle_comparison_v4.csv')
    exceptions=pd.DataFrame([
        dict(policy='주문일 2회 미만: A/B 예측 0',count=int(statistics.history_policy.ne('READY').sum())),
        dict(policy='최근 주문 5회 미만: 확보한 주문 평균',count=int(statistics.recent_order_count.lt(RECENT_ORDERS).sum())),
        dict(policy='B 소비 7~29일: 관측일 평균',count=int(statistics.consumption_policy.eq('OBSERVED_DAYS_MEAN').sum())),
        dict(policy='B 소비 7일 미만: A 최근 주문량 대체',count=int(statistics.consumption_policy.eq('RECENT_ORDER_QTY_FALLBACK').sum())),
        dict(policy='지연 예상일을 주기만큼 전진한 기준일/농가/상품',count=int(statistics.skipped_overdue_occurrences.gt(0).sum())),
        dict(policy='지나간 예정 주문 횟수(미래로 이월 수량 추가 없음)',count=int(statistics.skipped_overdue_occurrences.sum()))])
    save(exceptions,'farm_cycle_exception_counts_v4.csv')
    plots(statistics,result,summary,products,origins)
    unchanged=all((ROOT/p).is_file() and hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in before.items())
    check('기존 파일 SHA-256 보존',unchanged,f'{len(before)}개 파일')
    preservation=dict(status='PASS',protected_files=len(before),sha256=before)
    (OUT/'farm_cycle_preservation_v4.json').write_text(json.dumps(preservation,ensure_ascii=False,indent=2),encoding='utf-8')
    save(pd.DataFrame(checks),'farm_cycle_validation_checks_v4.csv')
    validation=dict(status='PASS',checks=len(checks),protected_files=len(before),farms=len(farms),products=len(products),farm_product_combinations=len(combos),actual_event_combinations=events.groupby(['farm_id','product_id']).ngroups,origins=len(origins),horizon=HORIZON,result_rows=len(result),statistics_rows=len(statistics),max_aggregation_difference_kg=max(aggregation_errors),future_mutation_checks=len(mutation_origins),exceptions=exceptions.to_dict('records'))
    (OUT/'farm_cycle_validation_summary_v4.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf-8')
    first=statistics[statistics.origin_date==origins[0]];last=statistics[statistics.origin_date==origins[-1]]
    report=make_report(validation,summary,first,last,exceptions,metrics)
    (OUT/'farm_cycle_report_v4.md').write_text(report,encoding='utf-8')
    print('[농가/상품별 평가]');print(metrics.to_string(index=False))
    print('\n[37단계 간단 비교 — 상품별 점수 동일 비중 평균]');print(summary.to_string())
    print('\n[최초 기준일 주문 간격 분포]');print(first.applied_interval_days.value_counts().sort_index().to_string())
    print('\n[예외 처리 건수]');print(exceptions.to_string(index=False))
    print(json.dumps(validation,ensure_ascii=False))


# DataFrame을 보고서 표 문자열로 바꾼다. 지표의 재계산은 하지 않는다.
def markdown_table(frame):
    lines=['| '+' | '.join(map(str,frame.columns))+' |','| '+' | '.join(['---']*len(frame.columns))+' |']
    for row in frame.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)


# 검증·요약·예외 표를 서술형 보고서 문자열로 묶는다. 여기에 적힌 값이 통계적으로 독립적인 검증을 추가하는 것은 아니다.
def make_report(validation,summary,first,last,exceptions,metrics):
    return f'''# V4 37단계 농가별 주문 주기 예측 — 실제 실행 보고서

## 실행 및 보존

검증 {validation['checks']}개 PASS. 농가 {validation['farms']}개, 상품 {validation['products']}개는 V4 검증 메타데이터와 대조했다. 농가·상품 조합 {validation['farm_product_combinations']}개, 실제 주문 이력이 있는 조합 {validation['actual_event_combinations']}개다. 기존 원본/V2/V3/V4 Oracle CSV/기존 분석 코드/기존 결과/ZIP {validation['protected_files']}개 파일의 SHA-256이 모두 유지됐다. 기존 ZIP을 갱신하거나 Oracle에 접속하지 않았다. 38단계 전체 모델 비교·추가 모델·튜닝은 수행하지 않았다.

## 모델과 예외 정책

SIMULATED 출처의 확정 주문만 사용하고 농가·상품·같은 날짜의 복수 주문은 합산한 하나의 사건으로 처리했다. 기존 일별 수요와 센트 단위로 정확히 일치함을 확인했다. 통계는 각 기준일 이하의 주문/소비만 사용했다. farm_cycle_statistics_v4.csv에는 {validation['statistics_rows']}행의 기준일별 통계와 원자료 최신 일자를 남겼다. 주문 간격 표준편차는 표본 표준편차(ddof=1), 간격이 2개 미만이면 통계값은 NULL이다.

Farm Cycle A는 마지막 주문일+평균 간격에 최근 5회 실제 주문량 평균을 예측한다. 5회 미만이면 확보한 주문만 평균낸다. Farm Cycle B는 최근 30개 달력일의 일평균 소비량×원래 실수 평균 간격을 주문량으로 쓴다. 날짜 계산은 양수 평균 간격을 floor(x+0.5) 사사오입한 정수로 적용하고 최소 1일로 제한한다. 두 모형 모두 기준일 이후 첫 예정일부터 같은 주기로 7일 안의 모든 예상 주문을 반영한다. 같은 예측 구간에서 가상 주문을 통계에 다시 넣지 않는다.

주문일이 2회 미만이면 주기를 추정하지 않고 A/B 예측을 0으로 둔다(수요가 실제 0이라는 뜻은 아니다). 소비가 30일 모두 수집됐으면 평균을 사용하고, 7~29개 관측일이면 결측을 0으로 채우지 않고 관측일만 평균낸다. 7개 미만이면 B가 A의 최근 실제 주문량 평균을 대체값으로 사용한다. 실제 0 소비는 관측값으로 포함한다. 주문·소비 수집 지연 시각 컬럼은 없으므로 업무일의 실제값은 그날 마감에 확인된다고 가정한다.

예상 주문일이 기준일 이하이면 마지막 실제 주문일 기준의 위상을 유지하며 주기만큼 전진시켜 첫 미래 예정일을 잡는다. 지나간 주문 수량을 추가 이월하지 않으며 미래 실제 주문일을 참조하지 않는다. 각 기준일/농가/상품별 예외 판단 건수(7일 행으로 중복 계수하지 않음)는 다음과 같다.

{markdown_table(exceptions)}

## 주문 간격 분포

최초 기준일 {first.origin_date.iloc[0].date()}의 적용 간격 분포:

{markdown_table(first.applied_interval_days.value_counts().sort_index().rename_axis('interval_days').reset_index(name='combinations'))}

최초 기준일 원 간격 표준편차 평균 {first.interval_std_days.mean():.6f}일, 최대 {first.interval_std_days.max():.6f}일. 마지막 기준일 {last.origin_date.iloc[0].date()}의 원 간격 표준편차 평균 {last.interval_std_days.mean():.6f}일, 최대 {last.interval_std_days.max():.6f}일.

## 동일 조건의 간단 비교 (kg)

학습 2021-11-22~2025-11-20, 평가 2025-11-21~2026-11-21. 기준일 {validation['origins']}개, 향후 {validation['horizon']}일, 두 모델 합계 {validation['result_rows']}행. 기존 MA30/RF와 예측 키·대상 날짜·실제량이 동일하다. 지표는 기존 방식대로 상품별 계산 후 동일한 비중으로 평균낸다. 7일 누적 MAE는 기준일별 7일 합계 오차의 절댓값 평균이다. Bias=예측−실제.

{markdown_table(summary.reset_index())}

사업자·상품별 A/B 지표는 farm_cycle_forecast_metrics_v4.csv에 있다. 전체 모델을 새로 재평가하거나 순위를 튜닝하는 38단계 작업은 하지 않았다.

## 미래 데이터 누출 및 집계 검증

예측 함수는 각 주문 이력을 searchsorted(right)로 기준일 이하까지만 자르고 소비 배열도 기준일까지 자른다. 기준일 다음의 실제 주문량/소비량은 평가에만 사용한다. 미래 두수·원본 월별 성장 단계 자료를 별도 입력하지 않는다. 첫/중간/마지막 기준일에서 미래 주문 삭제 및 미래 소비 1e12 변조 후 예측이 완전히 동일함을 검증했다({validation['future_mutation_checks']}회). 모든 통계의 최신 원자료 날짜도 기준일 이하임을 검증했다. 여러 주문/부족 이력/소비 결측/관측 0/사사오입/지연 처리 정책은 작은 결정적 사례로 추가 검증했다.

농가별 예측의 직접 합산과 별도 groupby 합산의 최대 차이는 {validation['max_aggregation_difference_kg']:.12f}kg다. 실제량은 기존 일별 수요 및 MA/RF 결과와 정확히 일치했다. 중복/음수/NaN/무한대 없음, 전 사업자·상품 포함, 기준일별 7일 연속 예측도 통과했다.

## 한계와 산출물

원본 모의 데이터는 농가·사료별 고정 주문 주기를 갖고 V4 성장 단계 상품은 그 주문을 분할한 것이다. 높은 점수는 생성 규칙과 맞는 모델임을 보여주며 실제 농가의 성능을 보장하지 않는다. 소비량과 주문량 역시 같은 원 생성 구조에서 나왔다. 이미 탐색한 평가 자료라는 한계도 남는다. 지연 주문을 주기 단위로 건너뛰는 정책은 실제 백로그 관리와 다르므로 실제 도입 전 검토해야 한다.

신규 코드: analysis_v4/16_farm_cycle_forecast.py. 주요 결과는 data/processed_v4/farm_cycle_statistics_v4.csv, farm_cycle_forecast_results_v4.csv, farm_cycle_forecast_metrics_v4.csv다. 예외 건수·검증 항목·보존 해시·간단 비교는 같은 폴더의 farm_cycle_* 파일에 저장했다. 그래프 4개는 figures/16_farm_cycle_01~04 PNG다. 모두 37단계 전용 파일이며 기존 결과를 덮어쓰지 않았다.
'''

if __name__=='__main__':main()
