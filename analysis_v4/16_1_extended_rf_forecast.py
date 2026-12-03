# 학습 안내: 농가 표본을 상품별로 묶은 Bottom-up RF의 설명변수 확장 효과를 같은 평가 조건에서 비교한다.
# 학습 관점: RF-0/A/B/C / 학습 종료 경계 / 직전 완료 월 두수 / 미래 변조 검증.
"""37-1: 농가 표본을 사업자/상품별로 합친 Bottom-up RF 설명변수 확장.
기존 자료는 읽기 전용. 네 모형을 같은 표본/설정으로 각 1회만 학습한다.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data/processed_v4'
ORACLE=ROOT/'data/oracle_v4'
SHIFT=1421
HORIZON=7
BASE=['lag_1','lag_3','lag_7','lag_14','lag_30','ma7','ma14','ma30','std7','std30','day_of_week','horizon_day']
CYCLE=['order_interval_mean','order_interval_std','days_since_order','recent_5_order_mean','target_cycle_position']
CONSUMPTION=['consumption_ma7','consumption_ma30','consumption_std30','consumption_since_order']
HERD=['head_count','growing','early_fattening','late_fattening','matching_stage_heads']
FEATURES=BASE+CYCLE+CONSUMPTION+HERD
VARIANTS={'RF-0':BASE,'RF-A':BASE+CYCLE,'RF-B':BASE+CYCLE+CONSUMPTION,'RF-C':FEATURES}
STAGE_COLUMN={'GROWING':1,'EARLY_FATTENING':2,'LATE_FATTENING':3}
PARAMS=dict(n_estimators=100,max_depth=12,min_samples_leaf=5,random_state=42,n_jobs=-1)


def read(folder,name,**kw):return pd.read_csv(folder/(name+'.csv'),encoding='utf-8-sig',**kw)
def save(frame,name):frame.to_csv(DATA/name,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
# 기존 코드를 동적 로딩해 정의를 재사용한다. 이번 주석 검사에서는 이 모듈 로딩 경로를 실행하지 않는다.
def old_module(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'analysis_v4'/file);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


# 기존 연구 자료의 파일 해시 사전을 만들고 check_protection이 동일성을 확인한다.
def protect():
    paths=[]
    for folder in ['data','analysis','analysis_v4','etl']:paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths.extend(ROOT.glob('*.zip'));result={}
    for p in paths:
        if '__pycache__' in p.parts or p.name in ['16_1_extended_rf_forecast.py','16_2_farm_herd_forecast.py']:continue
        if p.is_relative_to(DATA) and (p.name.startswith('extended_') or p.name.startswith('farm_herd_')):continue
        result[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def check_protection(before):
    assert all((ROOT/p).exists() and hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in before.items()),'기존 파일 변경 감지'


# V4 주문·소비·평가 자료와1421일 이동한 원본 두수를 연결해 배열/조합/원점 인덱스 ctx를 반환한다.
def load_data():
    farms=read(ORACLE,'farms');products=read(ORACLE,'products');orders=read(ORACLE,'orders');items=read(ORACLE,'order_items');cons=read(ORACLE,'farm_daily_consumptions')
    daily=read(DATA,'daily_demand_v4',parse_dates=['date']);train=read(DATA,'train_demand_v4',parse_dates=['date']);test=read(DATA,'test_demand_v4',parse_dates=['date'])
    dates=pd.date_range(daily.date.min(),daily.date.max());dateidx={d:i for i,d in enumerate(dates)}
    assert train.date.min()==pd.Timestamp('2021-11-22') and train.date.max()==pd.Timestamp('2025-11-20')
    assert test.date.min()==pd.Timestamp('2025-11-21') and test.date.max()==pd.Timestamp('2026-11-21')
    assert len(set(train.date)&set(test.date))==0
    metadata=json.loads((ORACLE/'reports/validation_summary.json').read_text(encoding='utf-8'))
    assert len(farms)==metadata['tables']['farms'] and len(products)==metadata['tables']['products']
    combos=farms[['farm_id','business_id','farm_name']].merge(products[['product_id','business_id','product_code','product_name','feeding_stage']],on='business_id').sort_values(['business_id','product_id','farm_id']).reset_index(drop=True)
    keys=list(zip(combos.farm_id,combos.product_id));ci={key:i for i,key in enumerate(keys)}
    selected=orders[(orders.order_status=='CONFIRMED')&(orders.data_source=='SIMULATED')].copy();selected['date']=pd.to_datetime(selected.ordered_at).dt.normalize()
    events=selected.merge(items,on='order_id',validate='one_to_many').groupby(['farm_id','product_id','date'],as_index=False).ordered_qty_kg.sum()
    assert not events.duplicated(['farm_id','product_id','date']).any()
    demand=np.zeros((len(combos),len(dates)),dtype=float)
    for r in events.itertuples():demand[ci[r.farm_id,r.product_id],dateidx[r.date]]=r.ordered_qty_kg
    consumption=np.full_like(demand,np.nan)
    cons=cons[cons.data_source=='SIMULATED'].copy();cons['date']=pd.to_datetime(cons.usage_date)
    assert not cons.duplicated(['farm_id','product_id','date']).any()
    for r in cons[['farm_id','product_id','date','consumed_kg']].itertuples(index=False):consumption[ci[r.farm_id,r.product_id],dateidx[r.date]]=r.consumed_kg
    assert np.isfinite(demand).all() and (demand>=0).all() and np.nanmin(consumption)>=0
    pids=products.sort_values(['business_id','product_id']).product_id.tolist();pi={p:i for i,p in enumerate(pids)}
    for p in pids:
        inds=combos.index[combos.product_id==p].to_numpy();actual=daily[daily.product_id==p].sort_values('date').demand_kg.to_numpy()
        assert np.allclose(demand[inds].sum(axis=0),actual,atol=1e-8,rtol=0)
    mapping=read(ORACLE/'reports','product_id_mapping');assert set(mapping.new_product_id)==set(products.product_id)
    assert all(products.set_index('product_id').product_code==mapping.set_index('new_product_id').product_code.reindex(products.product_id).to_numpy())
    # 원본 월의 다음 달 1일을 보수적인 이용 가능일로 정하고 V4 날짜로 이동한다.
    herd=read(ROOT/'data/original','farm_monthly_herd');assert len(herd)==1800 and not herd.duplicated(['farm_id','month']).any()
    assert herd.head_count.eq(herd[['growing','early_fattening','late_fattening']].sum(axis=1)).all()
    # 공개 시각이 없어 원본 월의 다음 달1일+1421일을 이용 가능일로 삼는다. 현재/미래 월 두수를 과거로 채우지 않는다.
    herd['available_date']=pd.to_datetime(herd.month)+pd.offsets.MonthBegin(1)+pd.Timedelta(days=SHIFT)
    farm_codes=farms.set_index('farm_id').farm_name.str.extract(r'(F\d+)$')[0];assert farm_codes.notna().all() and farm_codes.is_unique
    head_values={};head_dates={};head_months={}
    for farm in farms.farm_id:
        h=herd[herd.farm_id==farm_codes[farm]].sort_values('available_date');assert len(h)==60
        ix=np.searchsorted(h.available_date.to_numpy(),dates.to_numpy(),side='right')-1
        values=np.full((len(dates),4),-1.,dtype=float);availability=np.full(len(dates),np.datetime64('NaT','ns'),dtype='datetime64[ns]');months=np.full(len(dates),'',dtype=object)
        known=ix>=0;values[known]=h[['head_count','growing','early_fattening','late_fattening']].to_numpy()[ix[known]];availability[known]=h.available_date.to_numpy()[ix[known]];months[known]=h.month.to_numpy()[ix[known]]
        assert np.all(availability[known]<=dates.to_numpy()[known])
        original_months=(dates-pd.Timedelta(days=SHIFT)).to_period('M').astype(str)
        assert all(m<o for m,o in zip(months[known],original_months[known]))
        head_values[farm]=values;head_dates[farm]=availability;head_months[farm]=months
    testdates=pd.DatetimeIndex(sorted(test.date.unique()));eval_origins=np.array([dateidx[d-pd.Timedelta(days=1)] for d in testdates[:-HORIZON+1]],dtype=int)
    train_end=dateidx[train.date.max()];train_origins=np.arange(29,train_end-HORIZON+1)
    assert len(eval_origins)==len(testdates)-HORIZON+1 and np.all(train_origins+HORIZON<=train_end)
    groups={p:combos.index[combos.product_id==p].to_numpy() for p in pids}
    return dict(farms=farms,products=products,combos=combos,keys=keys,dates=dates,dateidx=dateidx,demand=demand,consumption=consumption,herd=herd,farm_codes=farm_codes,head_values=head_values,head_dates=head_dates,head_months=head_months,pids=pids,pi=pi,groups=groups,train_origins=train_origins,eval_origins=eval_origins,train_end=train_end,daily=daily,events=events,mapping=mapping)


# 농가 조합 k·기준일 origin까지 자른 주문/소비와 당시 알려진 두수로26개 기본 특징 배열을 반환한다.
# 간격 표준편차는 ddof=1, 소비·주문 이동 표준편차는 np.std 기본 ddof=0이다. 미확보 일부 특징은-1로 구분한다.
def origin_base(ctx,k,origin,demand=None,consumption=None,head_values=None):
    """단일 농가/상품/기준일의 과거만 읽는 특징 함수. 미래값은 여기서 자른다."""
    d=(ctx['demand'] if demand is None else demand)[k,:origin+1]
    c=(ctx['consumption'] if consumption is None else consumption)[k,:origin+1]
    assert len(d)>=30
    event_days=np.flatnonzero(d>0);intervals=np.diff(event_days);last=int(event_days[-1]) if len(event_days) else None
    mean=float(intervals.mean()) if len(intervals) else -1.
    std=float(intervals.std(ddof=1)) if len(intervals)>1 else 0.
    elapsed=origin-last if last is not None else -1.
    recent=float(d[event_days[-5:]].mean()) if len(event_days) else 0.
    def observed_mean(v):return float(np.mean(v[np.isfinite(v)])) if np.isfinite(v).any() else -1.
    window=c[-30:];known=window[np.isfinite(window)]
    after=c[last+1:] if last is not None else c
    accumulated=float(after.sum()) if np.isfinite(after).all() else -1.
    combo=ctx['combos'].iloc[k];head=(ctx['head_values'] if head_values is None else head_values)[combo.farm_id][origin]
    return np.array([d[-1],d[-3],d[-7],d[-14],d[-30],np.mean(d[-7:]),np.mean(d[-14:]),np.mean(d[-30:]),np.std(d[-7:]),np.std(d[-30:]),0,0,mean,std,elapsed,recent,0,observed_mean(c[-7:]),observed_mean(window),float(known.std()) if len(known) else -1.,accumulated,*head,head[STAGE_COLUMN[combo.feeding_stage]]],dtype=np.float32)


# 기준일 이력은 고정하고 대상 요일·리드일·주기 위상만7일에 맞게 펼친2차원 특징을 반환한다. 미래 실제값으로 갱신하지 않는다.
def expand_features(base,origins,ctx):
    # 같은 기준일의 7일 예측은 관측 이력을 고정하고 대상 요일/일차/주기 위치만 바꾼다.
    x=np.repeat(base[:,None,:],HORIZON,axis=1)
    hs=np.arange(1,HORIZON+1)
    targets=ctx['dates'].to_numpy()[origins[:,None]+hs]
    x[:,:,10]=pd.DatetimeIndex(targets.ravel()).day_of_week.to_numpy().reshape(targets.shape)
    x[:,:,11]=hs
    period=np.maximum(1,np.floor(base[:,12]+.5));phase=(base[:,14,None]+hs)%period[:,None]
    phase[base[:,12]<0]=-1;x[:,:,16]=phase
    return x.reshape(-1,len(FEATURES))


# 농가 인덱스와 원점별 특징을 결합해 X와 향후7일 실제 주문 kg인 y를 반환한다.
def matrix(ctx,indices,origins,cache):
    x=[];y=[]
    for k in indices:
        x.append(expand_features(cache[k],origins,ctx))
        y.append(ctx['demand'][k,origins[:,None]+np.arange(1,HORIZON+1)].reshape(-1))
    return np.concatenate(x),np.concatenate(y)


# 실제/예측 표에서 오차를 만든 뒤37단계 공통 지표 함수를 재사용해 결과/지표 두 표를 반환한다.
def evaluate_result(frame):
    frame=frame.copy();frame['error']=frame.predicted_kg-frame.actual_kg;frame['absolute_error']=frame.error.abs();frame['squared_error']=frame.error**2
    helper=old_module('cycle37_metrics','16_farm_cycle_forecast.py')
    return frame,helper.evaluate(frame)


# 농가 합산 예측 배열을 기존 사업자·상품·원점·대상일 구조로 바꾸고 실제값과 연결한다.
def result_frame(ctx,predictions,model):
    records=[];products=ctx['products'].set_index('product_id')
    for oi,origin in enumerate(ctx['eval_origins']):
        for p in ctx['pids']:
            inds=ctx['groups'][p];pi=ctx['pi'][p];info=products.loc[p]
            for h in range(HORIZON):
                records.append(dict(business_id=info.business_id,product_id=p,product_name=info.product_name,model=model,origin_date=ctx['dates'][origin],forecast_date=ctx['dates'][origin+h+1],horizon_day=h+1,actual_kg=float(ctx['demand'][inds,origin+h+1].sum()),predicted_kg=float(predictions[oi,pi,h])))
    return evaluate_result(pd.DataFrame(records))


# 미래 주문/소비 변조·미공개 두수 삭제 후 현재 특징이 같은지 검증하며 검사 결과와 변조 특징을 반환한다.
def future_probe(ctx,origins):
    checks=[];max_difference=0.;mutated_bases={}
    for origin in origins:
        d=ctx['demand'].copy();c=ctx['consumption'].copy();d[:,origin+1:]=1e12;c[:,origin+1:]=np.nan
        altered={}
        for farm,values in ctx['head_values'].items():
            # 미공개/현재 월/미래 월 원본을 삭제하고 이용 가능일 기준으로 다시 연결한다.
            h=ctx['herd'][(ctx['herd'].farm_id==ctx['farm_codes'][farm])&(ctx['herd'].available_date<=ctx['dates'][origin])].sort_values('available_date')
            v=np.full_like(values,-1.)
            pos=np.searchsorted(h.available_date.to_numpy(),ctx['dates'].to_numpy(),side='right')-1
            good=pos>=0
            if len(h):v[good]=h[['head_count','growing','early_fattening','late_fattening']].to_numpy()[pos[good]]
            altered[farm]=v
        mutated_bases[origin]=[]
        for k in range(len(ctx['combos'])):
            a=origin_base(ctx,k,origin);b=origin_base(ctx,k,origin,d,c,altered)
            max_difference=max(max_difference,float(np.max(np.abs(a-b))));assert np.array_equal(a,b),'미래 변조로 특징 변경'
            mutated_bases[origin].append(b)
        checks.append(dict(origin_date=str(ctx['dates'][origin].date()),status='PASS',scope='미래 주문 변조/미래 소비 삭제/미공개 두수 삭제/특징 완전 일치'))
    return checks,max_difference,mutated_bases


# 예측 키·7일 범위·음수/유한성·기존 RF 실제량 일치를 단정한다. 연구의 우수성을 보장하는 검정은 아니다.
def validate_result(ctx,result):
    keys=['business_id','product_id','model','origin_date','forecast_date']
    assert not result.duplicated(keys).any() and np.isfinite(result[['actual_kg','predicted_kg']]).all().all() and result.predicted_kg.ge(0).all()
    assert ((result.forecast_date-result.origin_date).dt.days==result.horizon_day).all()
    expected=len(ctx['pids'])*len(ctx['eval_origins'])*HORIZON*result.model.nunique();assert len(result)==expected
    assert result.groupby(['model','product_id','origin_date']).size().eq(HORIZON).all()
    old=read(DATA,'rf_forecast_results_v4',parse_dates=['origin_date','forecast_date'])
    for _,group in result.groupby('model'):
        joined=group.merge(old,on=['business_id','product_id','origin_date','forecast_date','horizon_day'],suffixes=('_new','_old'),validate='one_to_one')
        assert len(joined)==len(old)==len(group) and np.allclose(joined.actual_kg_new,joined.actual_kg_old,rtol=0,atol=1e-8)


# 같은 학습 표본/설정에서12→17→21→26개 특징을 확장해 상품별 RF를 학습하고 농가 예측을 합산한다.
def main():
    before=protect();ctx=load_data();origins=np.concatenate([ctx['train_origins'],ctx['eval_origins']]);split=len(ctx['train_origins'])
    print('과거 자료 특징 구성 시작',flush=True)
    cache=np.array([[origin_base(ctx,k,int(o)) for o in origins] for k in range(len(ctx['combos']))],dtype=np.float32)
    assert np.isfinite(cache).all()
    probes=[ctx['eval_origins'][i] for i in [0,len(ctx['eval_origins'])//2,-1]]
    leakage,max_delta,mutated_bases=future_probe(ctx,probes)
    # 기존 12변수 함수를 AST로 읽어 농가별 일별 자료에 같은 정의를 적용했는지 확인한다.
    tree=ast.parse((ROOT/'analysis_v4/15_random_forest_forecast.py').read_text(encoding='utf-8-sig'));fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='make_features');ns={'np':np};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<old features>','exec'),ns)
    for k in [0,len(ctx['combos'])//2,len(ctx['combos'])-1]:
        for o in probes:
            b=origin_base(ctx,k,int(o));x=expand_features(b[None,:],np.array([o]),ctx)
            for h in range(1,HORIZON+1):
                expected=ns['make_features'](ctx['demand'][k,:o+1],ctx['dates'][o+h],h)
                assert np.allclose(x[h-1,:len(BASE)],list(expected.values()),rtol=1e-6,atol=1e-3)
    aggregation={v:np.zeros((len(ctx['eval_origins']),len(ctx['pids']),HORIZON)) for v in VARIANTS}
    importance=[];runs=[];probe_predictions=[]
    for p,indices in ctx['groups'].items():
        xtrain,ytrain=matrix(ctx,indices,ctx['train_origins'],cache[:,:split,:]);xeval,yeval=matrix(ctx,indices,ctx['eval_origins'],cache[:,split:,:])
        for model,features in VARIANTS.items():
            start=time.monotonic();n=len(features)
            # fit은 학습 구간만 사용하고 predict는 평가 특징에 추론한다. 중요도는 상관·중복 변수 사이에 분산될 수 있는 분할 기반 값이다.
            rf=RandomForestRegressor(**PARAMS);rf.fit(xtrain[:,:n],ytrain)
            prediction=np.maximum(rf.predict(xeval[:,:n]),0).reshape(len(indices),len(ctx['eval_origins']),HORIZON)
            aggregation[model][:,ctx['pi'][p],:]=prediction.sum(axis=0)
            # 미래 자료 변조/삭제 후의 특징으로 학습된 모델의 예측값도 다시 대조한다.
            probe_rows=[]
            for k in indices:
                bases=np.array([mutated_bases[o][k] for o in probes]);probe_rows.append(expand_features(bases,np.array(probes),ctx))
            checkpred=rf.predict(np.concatenate(probe_rows)[:,:n]).reshape(len(indices),len(probes),HORIZON)
            selected=prediction[:,[0,len(ctx['eval_origins'])//2,-1],:]
            assert np.allclose(checkpred,selected,rtol=0,atol=1e-8)
            info=ctx['products'].set_index('product_id').loc[p]
            importance.extend(dict(business_id=int(info.business_id),product_id=int(p),model=model,feature=f,importance=float(w)) for f,w in zip(features,rf.feature_importances_))
            run=dict(model=model,business_id=int(info.business_id),product_id=int(p),farms=len(indices),training_rows=len(ytrain),features=n,elapsed_seconds=round(time.monotonic()-start,2),**PARAMS)
            runs.append(run);save(pd.DataFrame(runs),'extended_rf_training_runs_v4.csv');print(json.dumps(run),flush=True)
    results=[];metrics=[]
    for model,prediction in aggregation.items():
        r,m=result_frame(ctx,prediction,model);results.append(r);metrics.append(m)
    result=pd.concat(results,ignore_index=True);metric=pd.concat(metrics,ignore_index=True);validate_result(ctx,result)
    save(result,'extended_rf_forecast_results_v4.csv');save(metric,'extended_rf_forecast_metrics_v4.csv');save(pd.DataFrame(importance),'extended_rf_feature_importance_v4.csv')
    save(pd.DataFrame(importance).groupby(['model','feature'],as_index=False).importance.mean(),'extended_rf_importance_summary_v4.csv')
    availability=[]
    for farm in ctx['farms'].farm_id:
        for o in ctx['eval_origins']:
            availability.append(dict(farm_id=int(farm),origin_date=ctx['dates'][o],original_origin_date=ctx['dates'][o]-pd.Timedelta(days=SHIFT),source_month=ctx['head_months'][farm][o],available_date=ctx['head_dates'][farm][o],missing=bool(ctx['head_values'][farm][o,0]<0)))
    save(pd.DataFrame(availability),'extended_herd_availability_v4.csv')
    missing_train=int((cache[:,:split,21]<0).sum());missing_eval=int((cache[:,split:,21]<0).sum())
    check_protection(before)
    (DATA/'extended_rf_preservation_v4.json').write_text(json.dumps(dict(status='PASS',files=len(before),sha256=before),ensure_ascii=False,indent=2),encoding='utf-8')
    state=dict(status='PASS',model_fits=len(runs),farm_product_combinations=len(ctx['combos']),pooled_models_per_variant=len(ctx['groups']),result_rows=len(result),origins=len(ctx['eval_origins']),train_origin_count=split,missing_herd_train_combo_origins=missing_train,missing_herd_eval_combo_origins=missing_eval,missing_consumption=int((~np.isfinite(ctx['consumption'])).sum()),future_feature_checks=leakage,max_future_feature_difference=max_delta,model_prediction_probe='PASS',legacy_12_features='PASS',protected_files=len(before),feature_sets=VARIANTS,hyperparameters=PARAMS)
    (DATA/'extended_rf_validation_v4.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    print(metric.groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().to_string(),flush=True)

if __name__=='__main__':main()
