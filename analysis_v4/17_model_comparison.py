# 학습 안내: 기존16개 모형의 저장 예측을 동일 평가 키에서 재집계해 운영 선정안을 비교한다.
# 학습 관점: macro/micro/합산후 지표 / WAPE / 짝지은 블록구간 / 사후 선택 한계.
"""38단계: 저장된 16개 예측 방식 재평가 및 운영 모델 선정안. 학습/예측 생성 없음.
실행: condamin python analysis_v4/17_model_comparison.py
"""
from pathlib import Path
import hashlib,json,time,re
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error,mean_squared_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data/processed_v4';ORACLE=ROOT/'data/oracle_v4';FIG=DATA/'figures'
TOL=1e-8;EPS=1e-8;H=7
KEY=['business_id','product_id','origin_date','forecast_date','horizon_day']
METRICS=['MAE','RMSE','MAE_7days','Bias','WAPE']
REGISTRY={
'ma':['Historical Mean','MA7','MA14','MA30'],
'rf':['Random Forest'],
'farm_cycle':['Farm Cycle A','Farm Cycle B'],
'extended_rf':['RF-0','RF-A','RF-B','RF-C'],
'farm_herd':['Farm Cycle C'],
'two_stage_rf':['TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED'],
'hybrid':['HYBRID_FARM_CYCLE_RF'],
'farm_stock_depletion':['RELATIVE_STOCK_THRESHOLD_PROXY']}
MODELS=[m for ms in REGISTRY.values() for m in ms]
TOP=['RF-B','TWO_STAGE_RF_HARD','HYBRID_FARM_CYCLE_RF']
PREFIXES=('model_comparison_','model_operational_','model_selection_')
CHECKS=[]

def read(name,folder=DATA,**kw):return pd.read_csv(folder/(name+'.csv'),encoding='utf-8-sig',**kw)
def save(df,name):df.to_csv(DATA/name,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
def write(name,text):(DATA/name).write_text(text+'\n',encoding='utf-8')
def check(name,condition,detail='',model='ALL'):
    CHECKS.append(dict(check=name,model=model,status='PASS' if bool(condition) else 'FAIL',detail=str(detail)))
    if not condition:
        save(pd.DataFrame(CHECKS),'model_comparison_validation_checks_v4.csv')
        raise AssertionError(f'{model}: {name}: {detail}')

def preserve():
    path=DATA/'model_comparison_preservation_v4.json'
    if path.exists():
        state=json.loads(path.read_text(encoding='utf-8'));verify(state['sha256']);return state['sha256']
    paths=[]
    for folder in ['data','analysis','analysis_v4','etl']:paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths.extend(ROOT.glob('*.zip'));paths.extend(ROOT.glob('*.iml'));hashes={}
    for p in paths:
        if '__pycache__' in p.parts or p==Path(__file__).resolve():continue
        if p.is_relative_to(DATA) and (p.name.startswith(PREFIXES) or (p.parent==FIG and p.name.startswith('17_'))):continue
        hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    path.write_text(json.dumps(dict(status='RECORDED',files=len(hashes),sha256=hashes),ensure_ascii=False,indent=2),encoding='utf-8');return hashes

def verify(hashes):
    check('기존 파일 SHA-256 보존',all((ROOT/p).exists() and hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in hashes.items()),f'{len(hashes)}개 파일')

# 입력 d는 실제/예측 kg와 원점/상품 키가 있는 표다. MAE·RMSE·Bias·WAPE 및 선택적으로7일 합계 MAE dict를 반환한다.
# WAPE=절대오차 합/실제량 절대합×100이며 분모0이면 NaN이다. 평가 사례량은 겹친 예측 때문에 실제 고유 거래량과 다르다.
def measures(d,weekly=True):
    actual=d.actual_kg.to_numpy(dtype=float);pred=d.predicted_kg.to_numpy(dtype=float);e=pred-actual;n=len(e)
    denominator=float(np.abs(actual).sum())
    result=dict(MAE=float(np.mean(np.abs(e))),RMSE=float(np.sqrt(np.mean(e**2))),Bias=float(np.mean(e)),WAPE=float(np.abs(e).sum()/denominator*100) if denominator>0 else np.nan,evaluation_cases=n,actual_case_volume_kg=float(actual.sum()),WAPE_denominator_kg=denominator)
    if weekly:
        weekkeys=['origin_date']+(['product_id'] if 'product_id' in d else [])
        w=d.groupby(weekkeys)[['actual_kg','predicted_kg']].sum()
        result['MAE_7days']=float((w.predicted_kg-w.actual_kg).abs().mean())
    else:result['MAE_7days']=np.nan
    return result

# 상품별 지표의 단순 평균을 반환한다. 모든 사례를 모은 micro 및 상품을 먼저 합산한 지표와 가중 의미가 다르다.
def macro_metrics(d):
    return {c:float(d[c].mean()) for c in METRICS}

def attach_errors(d):
    x=d.copy();x['error']=x.predicted_kg-x.actual_kg;x['absolute_error']=x.error.abs();x['squared_error']=x.error**2;return x

# 동일 원점·대상일·일차에 상품 실제/예측을 먼저 합쳐 집계 수준의 오차 상쇄를 반영한다.
def sum_first(d):return d.groupby(['origin_date','forecast_date','horizon_day'],as_index=False)[['actual_kg','predicted_kg']].sum()

def md(df):
    lines=['| '+' | '.join(map(str,df.columns))+' |','| '+' | '.join(['---']*len(df.columns))+' |']
    for row in df.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v,float) and np.isfinite(v) else ('정의 불가/확인 불가' if pd.isna(v) else str(v)) for v in row)+' |')
    return '\n'.join(lines)


# 표준 상품×원점×7일 키를 만들고 저장모델별 키·실제량·오차 부호·원지표를 대조해 비교 가능한 표들을 반환한다.
def load_and_validate():
    products=read('products',ORACLE);mapping=read('product_id_mapping',ORACLE/'reports');train=read('train_demand_v4',parse_dates=['date']);test=read('test_demand_v4',parse_dates=['date']);daily=read('daily_demand_v4',parse_dates=['date'])
    check('학습 구간',train.date.min()==pd.Timestamp('2021-11-22') and train.date.max()==pd.Timestamp('2025-11-20'))
    check('평가 구간',test.date.min()==pd.Timestamp('2025-11-21') and test.date.max()==pd.Timestamp('2026-11-21') and set(train.date).isdisjoint(test.date))
    meta=json.loads((ORACLE/'reports/validation_summary.json').read_text(encoding='utf-8'))
    check('V4 상품/사업자 소속',len(products)==meta['tables']['products'] and products.product_id.is_unique and products.business_id.nunique()==3)
    dates=pd.DatetimeIndex(sorted(test.date.unique()));origins=dates[:len(dates)-H+1]-pd.Timedelta(days=1)
    canonical=products[['business_id','product_id']].merge(pd.DataFrame({'origin_date':origins}),how='cross').merge(pd.DataFrame({'horizon_day':range(1,H+1)}),how='cross')
    canonical['forecast_date']=canonical.origin_date+pd.to_timedelta(canonical.horizon_day,unit='D')
    canonical=canonical.merge(test.rename(columns={'date':'forecast_date','demand_kg':'truth'})[['business_id','product_id','forecast_date','truth']],on=['business_id','product_id','forecast_date'],validate='many_to_one').sort_values(['product_id','origin_date','horizon_day']).reset_index(drop=True)
    idx=pd.MultiIndex.from_frame(canonical[KEY]);check('표준 평가 조합',idx.is_unique and len(origins)==360 and len(canonical)==len(products)*len(origins)*H and canonical.truth.notna().all(),f'{len(canonical)}행/모형')
    frames={};product_rows=[];validations=[]
    info=products.set_index('product_id');mapping=mapping.set_index('new_product_id')
    for prefix,names in REGISTRY.items():
        path=DATA/(prefix+'_forecast_results_v4.csv');check('예측 파일 존재',path.is_file(),path.name)
        raw=read(prefix+'_forecast_results_v4',parse_dates=['origin_date','forecast_date']);stored=read(prefix+'_forecast_metrics_v4')
        check('예상 모델명 대응',set(raw.model)==set(names),raw.model.unique().tolist(),prefix)
        for model in names:
            d=raw[raw.model==model].copy();check('행 수/중복',len(d)==len(canonical) and not d.duplicated(KEY).any(),len(d),model)
            actualidx=pd.MultiIndex.from_frame(d[KEY]);check('동일 평가 키/누락 없음',len(idx.difference(actualidx))==0 and len(actualidx.difference(idx))==0,model=model)
            d=d.set_index(KEY).reindex(idx).reset_index();check('유한값/비음수',np.isfinite(d[['actual_kg','predicted_kg']]).all().all() and d.predicted_kg.ge(0).all(),model=model)
            delta=float(np.max(np.abs(d.actual_kg-canonical.truth)));check('동일 실제 주문량',delta<=TOL,f'최대 {delta:.12g}kg, 허용 {TOL}',model)
            check('예측일차/요일 범위',(d.forecast_date-d.origin_date).dt.days.eq(d.horizon_day).all() and d.horizon_day.between(1,H).all(),model=model)
            check('사업자/상품명',d.business_id.eq(d.product_id.map(info.business_id)).all() and d.product_name.eq(d.product_id.map(info.product_name)).all(),model=model)
            check('기존 Bias/오차 부호',np.allclose(d.error,d.predicted_kg-d.actual_kg,rtol=0,atol=TOL),model=model)
            # 동일 센트 실제량에 대한 부동소수점 합산 차이만 표준 실제량으로 정규화한다.
            d['actual_kg']=canonical.truth.to_numpy();d=attach_errors(d);d['product_code']=d.product_id.map(info.product_code);d['feeding_stage']=d.product_id.map(info.feeding_stage);d['base_feed']=d.product_id.map(mapping.old_product_code)
            frames[model]=d
            for (business,p),g in d.groupby(['business_id','product_id']):
                values=measures(g);row=dict(model=model,business_id=business,product_id=p,product_code=info.loc[p,'product_code'],product_name=info.loc[p,'product_name'],feeding_stage=info.loc[p,'feeding_stage'],base_feed=mapping.loc[p,'old_product_code'],**values)
                s=stored[(stored.model==model)&(stored.product_id==p)&(stored.business_id==business)]
                check('기존 저장 지표 재계산',len(s)==1 and np.allclose([values[c] for c in METRICS[:4]],s.iloc[0][METRICS[:4]].astype(float),rtol=0,atol=TOL),f'product {p}',model)
                check('sklearn 독립 MAE/RMSE',abs(values['MAE']-mean_absolute_error(g.actual_kg,g.predicted_kg))<=TOL and abs(values['RMSE']-np.sqrt(mean_squared_error(g.actual_kg,g.predicted_kg)))<=TOL,f'product {p}',model)
                product_rows.append(row)
            validations.append(dict(model=model,source=path.name,rows=len(d),origins=d.origin_date.nunique(),products=d.product_id.nunique(),actual_max_difference_kg=delta,status='PASS'))
    check('16개 방식 모두 검증',set(frames)==set(MODELS))
    save(pd.DataFrame(validations),'model_comparison_input_validation_v4.csv')
    return products,mapping,train,test,frames,pd.DataFrame(product_rows)


# 상품/사업자/사료/단계/일차별 표를 만들며 각 집계의 macro·micro·합산후 의미를 분리한다. 사후 순위는 새 독립 검증이 아니다.
def comparison_tables(products,mapping,test,frames,product_metrics):
    product_metrics=product_metrics.sort_values(['product_id','MAE','RMSE','model']);product_metrics['rank_daily_MAE']=product_metrics.groupby('product_id').cumcount()+1
    weekly=product_metrics.sort_values(['product_id','MAE_7days','RMSE','model']).groupby('product_id').cumcount()+1;product_metrics['rank_weekly_MAE']=weekly
    summary=[];business=[];feed=[];stage=[];horizon=[];under=[];large=[]
    for model,d in frames.items():
        pm=product_metrics[product_metrics.model==model]
        common=dict(model=model,actual_unique_test_period_kg=float(test.demand_kg.sum()))
        summary.append(dict(**common,scope='product_macro_mean',**macro_metrics(pm),evaluation_cases=len(d),WAPE_defined_products=int(pm.WAPE.notna().sum())))
        summary.append(dict(**common,scope='all_product_cases_micro',**measures(d),WAPE_defined_products=int(pm.WAPE.notna().sum())))
        summary.append(dict(**common,scope='national_sum_products_first',**measures(sum_first(d)),WAPE_defined_products=int(pm.WAPE.notna().sum())))
        for b,g in d.groupby('business_id'):
            actual=float(test.loc[test.business_id==b,'demand_kg'].sum());pmb=pm[pm.business_id==b]
            business.append(dict(model=model,business_id=b,scope='product_macro_mean',actual_unique_test_period_kg=actual,**macro_metrics(pmb)))
            business.append(dict(model=model,business_id=b,scope='sum_products_first',actual_unique_test_period_kg=actual,**measures(sum_first(g))))
        for key,col,output in [('base_feed','base_feed',feed),('feeding_stage','feeding_stage',stage)]:
            for (b,value),g in d.groupby(['business_id',col]):
                sub=pm[(pm.business_id==b)&(pm[col]==value)]
                output.append(dict(model=model,business_id=b,group=value,scope='business_product_macro_mean',actual_unique_test_period_kg=float(test.loc[test.business_id.eq(b)&test.product_id.isin(g.product_id.unique()),'demand_kg'].sum()),**macro_metrics(sub)))
                output.append(dict(model=model,business_id=b,group=value,scope='business_sum_products_first',actual_unique_test_period_kg=float(test.loc[test.business_id.eq(b)&test.product_id.isin(g.product_id.unique()),'demand_kg'].sum()),**measures(sum_first(g))))
            for value,g in d.groupby(col):
                sub=pm[pm[col]==value]
                output.append(dict(model=model,business_id='ALL',group=value,scope='all_businesses_product_macro_mean',actual_unique_test_period_kg=float(test.loc[test.product_id.isin(g.product_id.unique()),'demand_kg'].sum()),**macro_metrics(sub)))
                output.append(dict(model=model,business_id='ALL',group=value,scope='all_businesses_sum_products_first',actual_unique_test_period_kg=float(test.loc[test.product_id.isin(g.product_id.unique()),'demand_kg'].sum()),**measures(sum_first(g))))
        for h,g in d.groupby('horizon_day'):
            per=pd.DataFrame([measures(pg,False) for _,pg in g.groupby('product_id')])
            horizon.append(dict(model=model,horizon_day=h,scope='product_macro_mean',**macro_metrics(per)))
            horizon.append(dict(model=model,horizon_day=h,scope='all_product_cases_micro',**measures(g,False)))
        e=d.error.to_numpy();low=e<-EPS;high=e>EPS
        row=dict(model=model,scope='all_product_forecast_cases',cases=len(d),under_cases=int(low.sum()),over_cases=int(high.sum()),under_rate_pct=float(low.mean()*100),over_rate_pct=float(high.mean()*100),exact_within_tolerance_pct=float((~(low|high)).mean()*100),under_total_kg=float(-e[low].sum()),over_total_kg=float(e[high].sum()),under_conditional_mean_kg=float(-e[low].mean()) if low.any() else np.nan,over_conditional_mean_kg=float(e[high].mean()) if high.any() else np.nan,absolute_error_q95_kg=float(np.quantile(np.abs(e),.95)),absolute_error_q99_kg=float(np.quantile(np.abs(e),.99)))
        row.update({f'signed_error_q{int(q*100):02d}_kg':float(np.quantile(e,q)) for q in [.01,.05,.25,.5,.75,.95,.99]});under.append(row)
        worst=d.nlargest(20,'absolute_error').copy();worst['error_direction']=np.where(worst.error<0,'UNDER','OVER');large.append(worst)
    summary=pd.DataFrame(summary);business=pd.DataFrame(business);feed=pd.DataFrame(feed);stage=pd.DataFrame(stage);horizon=pd.DataFrame(horizon);under=pd.DataFrame(under)
    for df,groups in [(business,['business_id','scope']),(feed,['business_id','group','scope']),(stage,['business_id','group','scope'])]:
        df['rank_daily_MAE']=df.groupby(groups).MAE.rank(method='min')
        df['rank_weekly_MAE']=df.groupby(groups).MAE_7days.rank(method='min')
    files={'model_comparison_summary_v4.csv':summary,'model_comparison_by_business_v4.csv':business,'model_comparison_by_feed_type_v4.csv':feed,'model_comparison_by_stage_v4.csv':stage,'model_comparison_by_product_v4.csv':product_metrics,'model_comparison_by_horizon_v4.csv':horizon,'model_comparison_under_over_v4.csv':under,'model_comparison_large_errors_v4.csv':pd.concat(large,ignore_index=True),'model_comparison_product_top3_v4.csv':product_metrics[product_metrics.rank_daily_MAE<=3]}
    for file,df in files.items():save(df,file)
    trends=[]
    for model,g in horizon[horizon.scope=='product_macro_mean'].groupby('model'):
        g=g.sort_values('horizon_day');values=g.MAE.to_numpy();trends.append(dict(model=model,MAE_h1=values[0],MAE_h7=values[-1],difference_h7_minus_h1=values[-1]-values[0],nondecreasing_all_horizons=bool(np.all(np.diff(values)>=-TOL)),maximum_MAE_horizon=int(g.iloc[np.argmax(values)].horizon_day)))
    save(pd.DataFrame(trends),'model_comparison_horizon_trends_v4.csv')
    differences=[]
    st=stage[stage.scope=='all_businesses_product_macro_mean']
    for new,old in [('RF-C','RF-B'),('Farm Cycle C','Farm Cycle B')]:
        for name in st.group.unique():
            x=st[(st.model==new)&(st.group==name)].iloc[0];y=st[(st.model==old)&(st.group==name)].iloc[0]
            differences.append(dict(new_model=new,reference_model=old,stage=name,**{c+'_difference':float(x[c]-y[c]) for c in METRICS}))
    save(pd.DataFrame(differences),'model_comparison_stage_feature_effect_v4.csv')
    return summary,business,feed,stage,horizon,under,pd.DataFrame(trends),pd.DataFrame(differences)


# 같은 원점·상품을 짝지어7일 원형 블록1000회로 재추출하고 신규-기준 오차 차이의95% 백분위 구간을 만든다.
# RMSE는 제곱오차 평균 뒤 제곱근을 취해야 하므로 단순히 원점별 RMSE를 평균한 값과 혼동하지 않는다. 구간이0을 포함하면 우위를 확정하지 않는다.
def bootstrap(frames,products):
    old=read('additional_models_paired_block_bootstrap_v4');source=(ROOT/'analysis_v4/16_5_farm_stock_depletion_analysis.py').read_text(encoding='utf-8')
    check('기존 bootstrap 설정',old.resamples.eq(1000).all() and old.origin_block_days.eq(7).all() and 'default_rng(42)' in source and 'np.arange(7)' in source)
    cached_path=DATA/'model_comparison_bootstrap_v4.csv'
    if cached_path.exists():
        cached=read('model_comparison_bootstrap_v4')
        check('완료된 38단계 구간 재사용',len(cached)==9 and cached.resamples.eq(1000).all() and cached.block_origins.eq(7).all() and cached.seed.eq(42).all())
        points=read('model_comparison_by_product_v4').groupby('model')[['MAE','RMSE','MAE_7days']].mean()
        for row in cached.itertuples():check('캐시 구간 점 추정 대조',abs(points.loc[row.new_model,row.metric]-points.loc[row.reference_model,row.metric]-row.difference_new_minus_reference)<=TOL,row.metric)
        return cached
    origins=sorted(frames[TOP[0]].origin_date.unique());pids=sorted(products.product_id);n=len(origins);rng=np.random.default_rng(42);indices=[]
    for _ in range(1000):
        starts=rng.integers(0,n,size=int(np.ceil(n/7)));indices.append(np.concatenate([(s+np.arange(7))%n for s in starts])[:n])
    tensors={}
    for model in TOP:
        d=frames[model].sort_values(['origin_date','product_id','horizon_day']);e=d.error.to_numpy().reshape(n,len(pids),H)
        tensors[model]=dict(mae=np.abs(e).mean(axis=(1,2)),mse=(e**2).mean(axis=2),week=np.abs(e.sum(axis=2)).mean(axis=1))
    rows=[]
    for new,ref in [('TWO_STAGE_RF_HARD','RF-B'),('HYBRID_FARM_CYCLE_RF','RF-B'),('HYBRID_FARM_CYCLE_RF','TWO_STAGE_RF_HARD')]:
        label=new+' minus '+ref;existing=old[old.comparison==label]
        a=tensors[new];b=tensors[ref]
        for metric in ['MAE','RMSE','MAE_7days']:
            if metric=='MAE':point=float((a['mae']-b['mae']).mean());prefix='MAE'
            elif metric=='MAE_7days':point=float((a['week']-b['week']).mean());prefix='MAE_7days'
            else:point=float(np.sqrt(a['mse'].mean(axis=0)).mean()-np.sqrt(b['mse'].mean(axis=0)).mean());prefix='RMSE'
            if len(existing) and metric!='RMSE':
                previous=existing.iloc[0];check('기존 bootstrap 점 추정 일치',abs(point-float(previous[prefix+'_difference']))<=TOL,label+'/'+metric)
                low=float(previous[prefix+'_CI_low']);high=float(previous[prefix+'_CI_high']);reuse=True
            else:
                estimates=[]
                for idx in indices:
                    if metric=='MAE':estimates.append((a['mae'][idx]-b['mae'][idx]).mean())
                    elif metric=='MAE_7days':estimates.append((a['week'][idx]-b['week'][idx]).mean())
                    else:estimates.append(np.sqrt(a['mse'][idx].mean(axis=0)).mean()-np.sqrt(b['mse'][idx].mean(axis=0)).mean())
                low,high=map(float,np.percentile(estimates,[2.5,97.5]));reuse=False
            rows.append(dict(new_model=new,reference_model=ref,metric=metric,scope='product_macro_equal_weight',difference_new_minus_reference=point,CI95_low=low,CI95_high=high,includes_zero=low<=0<=high,reused_existing=reuse,resamples=1000,block_origins=7,seed=42,paired_same_origins_products=True,source='additional_models_paired_block_bootstrap_v4.csv' if reuse else '38 new missing statistic only'))
    result=pd.DataFrame(rows);save(result,'model_comparison_bootstrap_v4.csv');return result


# 저장된 학습기록·아티팩트·입력 필요성을 표로 비교한다. 기록된 fit+추론 시간과 순수fit 시간을 같다고 보지 않는다.
def operational():
    ext=read('extended_rf_training_runs_v4');specs=read('rf_model_specs_v4');ts=read('two_stage_rf_training_runs_v4');hy=read('hybrid_training_runs_v4');execution=read('analysis_execution_v4');coeff=read('farm_herd_coefficients_v4');rows=[]
    for model in MODELS:
        row=dict(model=model,input_data='사업자/상품 일별 주문',feature_count=np.nan,learner_count=0,training_rows_total=np.nan,recorded_fit_or_fit_plus_eval_seconds=np.nan,script_execution_seconds=np.nan,serialized_model_bytes=np.nan,artifact_status='NOT_REQUIRED_RULE_MODEL',time_measurement_definition='규칙 모델: 학습 없음/별도 학습 시간 미측정',shared_artifact_group='',Oracle_data_feasibility='ORDER_TABLES_SUFFICIENT_STRUCTURALLY',qualitative_maintainability='낮음: 단순 규칙',qualitative_explainability='높음: 수식 설명 가능',qualitative_prediction_complexity='과거 주문 통계 후 7일 계산',Oracle_code_note='BASELINE은 계열 코드일 뿐 상세 알고리즘 연결 계약 확인 필요')
        if model.startswith('MA') or model=='Historical Mean':
            row['feature_count']=np.nan;row['script_execution_seconds']=float(execution.loc[execution.script=='14_moving_average_forecast.py','elapsed_seconds'].iloc[0]);row['time_measurement_definition']='이동평균 4방식 전체 스크립트 8.09초(전처리/평가/그래프 포함), 개별 방식 학습 시간이 아님'
        elif model in ['Farm Cycle A','Farm Cycle B','RELATIVE_STOCK_THRESHOLD_PROXY']:
            row['input_data']='농가별 주문 이력';row['feature_count']=np.nan
            if model!='Farm Cycle A':row['input_data']+=' + 농가별 일별 소비';row['Oracle_data_feasibility']='STRUCTURALLY_YES_IF_DAILY_CONSUMPTION_AVAILABLE'
            row['Oracle_code_note']='연구 명칭: Oracle 모델 코드로 직접 등록 불가; 별도 실행 매핑 검토'
            row['qualitative_prediction_complexity']='농가별 계산 후 사업자/상품 합산'
            if model=='RELATIVE_STOCK_THRESHOLD_PROXY':
                row.update(input_data='확정 출고 대용 수령 + 일별 소비 + 학습 상대 기준점',Oracle_data_feasibility='PROXY_ONLY_ABSOLUTE_STOCK_UNAVAILABLE',artifact_status='270_TRAINING_THRESHOLDS_CSV_ONLY',qualitative_maintainability='높음: 수령 대용/실제 재고 미식별',qualitative_explainability='수식은 명료하나 실제 재고 소진 설명은 검증 불가')
        elif model=='Farm Cycle C':
            row.update(input_data='농가별 주문 + 직전 완료 원월 전체/단계 두수 + 학습 회귀계수',feature_count=3,learner_count=int(coeff.product_code.nunique()),training_rows_total=int(coeff.groupby('product_code').training_rows.first().sum()),artifact_status='COEFFICIENT_CSV_ONLY',serialized_model_bytes=(DATA/'farm_herd_coefficients_v4.csv').stat().st_size,Oracle_data_feasibility='NO_MONTHLY_HERD_TABLE',qualitative_maintainability='높음: 별도 월별 수집/공개 시각 관리',qualitative_explainability='계수 수식 설명 가능; 원 생성 계수와 구분',Oracle_code_note='연구명 직접 등록 불가')
        else:
            row.update(input_data='농가별 주문 이력',learner_count=27,Oracle_code_note='RANDOM_FOREST 계열 버전/입력/실행 계약 확인 필요; 연구명 직접 등록 불가',artifact_status='NOT_SAVED_CANNOT_DEPLOY_FROM_RESULTS_ALONE',qualitative_maintainability='중간: 학습/특징 버전 관리',qualitative_explainability='중간: 변수 중요도는 인과 설명 아님',qualitative_prediction_complexity='사업자/상품별 학습 모델에 7일 특징 행렬 입력')
            if model=='Random Forest':
                row.update(input_data='사업자/상품 일별 주문',learner_count=len(specs),feature_count=12,training_rows_total=int(specs.training_rows.sum()),script_execution_seconds=float(execution.loc[execution.script=='15_random_forest_forecast.py','elapsed_seconds'].iloc[0]),time_measurement_definition='전체 스크립트 85.16초. 별도 순수 학습 시간은 미측정')
            elif model in ['RF-0','RF-A','RF-B','RF-C']:
                r=ext[ext.model==model];row.update(learner_count=int(r.product_id.nunique()),feature_count=int(r.features.iloc[0]),training_rows_total=int(r.training_rows.sum()),recorded_fit_or_fit_plus_eval_seconds=float(r.elapsed_seconds.sum()),time_measurement_definition='기존 기록: fit+예측+불변성 검사 경과 합. 순수 fit만은 분리 불가',qualitative_prediction_complexity='농가 표본을 결합한 27개 공통 모델 후 농가 예측 합산')
                if model in ['RF-B','RF-C']:row['input_data']+=' + 농가 일별 소비';row['Oracle_data_feasibility']='STRUCTURALLY_YES_IF_DAILY_CONSUMPTION_AVAILABLE'
                if model=='RF-C':row['input_data']+=' + 직전 완료 원월 전체/단계 두수';row['Oracle_data_feasibility']='NO_MONTHLY_HERD_TABLE';row['qualitative_maintainability']='높음: 월별 두수 시점/중복 정보 관리'
            elif model in ['TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED']:
                paths=list((DATA/'additional_models_work_v4/two_stage_models').glob('*.joblib'))
                row.update(input_data='농가별 주문 + 일별 소비',feature_count=21,learner_count=len(paths),training_rows_total=int(ts.rows.sum()),recorded_fit_or_fit_plus_eval_seconds=float(ts.elapsed_seconds.sum()),time_measurement_definition='분류+조건부 회귀 fit 및 모델 저장 시간 합; 두 방식이 같은 모델 공유',serialized_model_bytes=sum(p.stat().st_size for p in paths),artifact_status='SAVED_SHARED_54_MODELS',shared_artifact_group='TWO_STAGE_RF',Oracle_data_feasibility='STRUCTURALLY_YES_IF_DAILY_CONSUMPTION_AVAILABLE',qualitative_maintainability='높음: 분류/확률/조건부량 두 경로 관리',qualitative_prediction_complexity='농가별 확률+조건부량 산출 후 gate 또는 곱, 합산')
            elif model=='HYBRID_FARM_CYCLE_RF':
                paths=list((DATA/'additional_models_work_v4/hybrid_models').glob('*.joblib'))
                row.update(input_data='농가별 주문 + 일별 소비 + 기준일 과거 Farm Cycle B',feature_count=23,learner_count=len(paths),training_rows_total=int(hy.rows.sum()),recorded_fit_or_fit_plus_eval_seconds=float(hy.elapsed_seconds.sum()),time_measurement_definition='잔차 회귀 fit 및 모델 저장 시간 합; 수학적 기준 경로 별도',serialized_model_bytes=sum(p.stat().st_size for p in paths),artifact_status='SAVED_27_RESIDUAL_MODELS',Oracle_data_feasibility='STRUCTURALLY_YES_IF_DAILY_CONSUMPTION_AVAILABLE',qualitative_maintainability='높음: 기준 수식+잔차 특징 동기화',qualitative_prediction_complexity='Farm Cycle B 7일 계산+잔차 RF+합산/0제한')
        rows.append(row)
    result=pd.DataFrame(rows);save(result,'model_operational_comparison_v4.csv');return result

# 원지표의 집계 범위와 단위를 구분해 그림을 저장하거나 완료된 그림을 재사용한다.
def make_figures(summary,business,feed,stage,products_metric,horizon,under,boot):
    FIG.mkdir(exist_ok=True);plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white'})
    existing=sorted(FIG.glob('17_*.png'))
    if len(existing)==14 and all(p.stat().st_size>0 for p in existing):
        check('완료된 그래프 14개 재사용',True)
        return existing
    macro=summary[summary.scope=='product_macro_mean'].set_index('model').reindex(MODELS)
    micro=summary[summary.scope=='all_product_cases_micro'].set_index('model').reindex(MODELS)
    paths=[]
    def store(fig,name):fig.tight_layout();path=FIG/name;fig.savefig(path,dpi=140,bbox_inches='tight');plt.close(fig);paths.append(path)
    for number,metric,title,unit in [(1,'MAE','전체 16개 방식 일별 MAE','kg'),(2,'RMSE','전체 16개 방식 일별 RMSE','kg'),(3,'MAE_7days','전체 16개 방식 7일 누적 MAE','kg'),(4,'WAPE','전체 물량 기준 WAPE','%')]:
        values=(micro if metric=='WAPE' else macro)[metric].sort_values();fig,ax=plt.subplots(figsize=(13,10));ax.barh(values.index,values.values);ax.invert_yaxis();ax.set(xlim=(0,values.max()*1.15),xlabel=f'{metric} ({unit}) - 낮을수록 우수',title=title)
        for y,v in enumerate(values):ax.text(v+values.max()*.006,y,f'{v:.2f}',va='center',fontsize=8)
        store(fig,f'17_{number:02d}_overall_{metric}.png')
    fig,ax=plt.subplots(figsize=(13,10));values=macro.Bias;ax.barh(values.index,values.values,color=np.where(values.values<0,'steelblue','darkorange'));ax.axvline(0,color='black');ax.invert_yaxis();ax.set(title='Bias=예측-실제 (상품 동일 비중 평균)',xlabel='kg - 음수: 과소 방향, 양수: 과대 방향');store(fig,'17_05_bias.png')
    fig,axes=plt.subplots(1,3,figsize=(17,6))
    for ax,metric in zip(axes,['MAE','RMSE','MAE_7days']):
        macro.loc[TOP,metric].plot.bar(ax=ax,rot=35);ax.set(ylim=(0,None),ylabel='kg - 낮을수록 우수',title=metric)
    fig.suptitle('상위 세 후보: 작은 점 차이와 통계적 불확실성을 함께 검토');store(fig,'17_06_top_three.png')
    def heatmap(data,index,columns,value,name,title,unit):
        matrix=data.pivot(index=index,columns=columns,values=value).reindex(MODELS)
        fig,ax=plt.subplots(figsize=(max(12,len(matrix.columns)*.6),10));im=ax.imshow(matrix.to_numpy(),aspect='auto',cmap='YlOrRd',vmin=0);ax.set(yticks=np.arange(len(matrix)),yticklabels=matrix.index,xticks=np.arange(len(matrix.columns)),xticklabels=matrix.columns,title=title);ax.tick_params(axis='x',rotation=90 if len(matrix.columns)>6 else 0)
        if len(matrix.columns)<=6:
            for (i,j),v in np.ndenumerate(matrix.to_numpy()):ax.text(j,i,f'{v:.2f}',ha='center',va='center',fontsize=8)
        fig.colorbar(im,ax=ax,label=f'{value} ({unit}) - 낮을수록 우수');store(fig,name)
    heatmap(business[business.scope=='product_macro_mean'],'model','business_id','MAE','17_07_business.png','사업자별 상품 MAE 평균 비교','kg')
    heatmap(feed[feed.scope=='all_businesses_sum_products_first'],'model','group','WAPE','17_08_feed_type.png','사료별 WAPE: 단계/사업자 실제량·예측량 먼저 합산','%')
    heatmap(stage[stage.scope=='all_businesses_product_macro_mean'],'model','group','MAE','17_09_growth_stage.png','성장 단계별 상품 MAE 동일 비중 평균','kg')
    data=products_metric.copy();data['product_label']='B'+data.business_id.astype(str)+':'+data.product_code
    heatmap(data,'model','product_label','MAE','17_10_product_heatmap.png','27개 사업자 상품별 모델 MAE','kg')
    fig,ax=plt.subplots(figsize=(12,6));h=horizon[(horizon.scope=='product_macro_mean')&horizon.model.isin(TOP)]
    for name,g in h.groupby('model'):ax.plot(g.sort_values('horizon_day').horizon_day,g.sort_values('horizon_day').MAE,marker='o',label=name)
    ax.set(ylim=(0,None),xticks=range(1,8),xlabel='예측 일차 (기준일 다음 날=1)',ylabel='MAE (kg) - 낮을수록 우수',title='1~7일 후 오차: 항상 단조 증가하는지 확인');ax.legend();ax.grid(alpha=.2);store(fig,'17_11_horizon.png')
    u=under.set_index('model').reindex(MODELS);fig,axes=plt.subplots(1,2,figsize=(19,11),sharey=True);positions=np.arange(len(u));axes[0].barh(positions,u.under_rate_pct,label='과소');axes[0].barh(positions,u.over_rate_pct,left=u.under_rate_pct,label='과대');axes[0].set(yticks=positions,yticklabels=u.index,xlim=(0,100),xlabel='평가 사례 비율 (%)',title='과소/과대 발생 비율; 나머지는 허용오차 내 일치');axes[0].invert_yaxis();axes[0].legend()
    axes[1].barh(positions,-u.under_total_kg,label='과소 오차량',color='steelblue');axes[1].barh(positions,u.over_total_kg,label='과대 오차량',color='darkorange');axes[1].axvline(0,color='black');axes[1].set(xlabel='평가 오차량 합계 (kg, 중복 예측 사례 포함)',title='실제 고유 거래량/재고 부족량이 아님');axes[1].legend();store(fig,'17_12_under_over.png')
    fig,axes=plt.subplots(1,3,figsize=(18,6))
    for ax,metric in zip(axes,['MAE','RMSE','MAE_7days']):
        g=boot[boot.metric==metric].reset_index(drop=True);labels=[r.new_model+' - '+r.reference_model for r in g.itertuples()]
        for j,r in enumerate(g.itertuples()):ax.plot([r.CI95_low,r.CI95_high],[j,j],color='steelblue');ax.plot(r.difference_new_minus_reference,j,'o',color='darkorange')
        ax.axvline(0,color='black',linestyle='--');ax.set(yticks=range(len(g)),yticklabels=labels,xlabel='신규-기준 차이 (kg), 95% 구간',title=metric+' (차이 축 범위 확대)');ax.tick_params(axis='y',labelsize=7);ax.grid(axis='x',alpha=.2)
    fig.suptitle('동일 기준일/상품을 함께 재추출한 7일 이동블록 부트스트랩');store(fig,'17_13_bootstrap_ci.png')
    fig,ax=plt.subplots(figsize=(18,7));ax.plot(range(len(MODELS)),macro.MAE,marker='o',label='일별 MAE');ax.plot(range(len(MODELS)),macro.MAE_7days,marker='o',label='7일 누적 MAE');ax.set(xticks=range(len(MODELS)),xticklabels=MODELS,ylim=(0,None),ylabel='오차 (kg)',title='개발 순서상 성능 변화 - 확장/복잡화가 항상 개선은 아님');ax.tick_params(axis='x',rotation=75);ax.legend();ax.grid(alpha=.2);store(fig,'17_14_development_path.png')
    check('요청 그래프 14개 저장',len(paths)==14 and all(p.exists() and p.stat().st_size>0 for p in paths))
    return paths


# 관측된 수치와 가능한 설명·업무 활용·사후 해석의 한계를 보고서 문장으로 반환한다.
def graph_notes(summary,business,feed,stage,pm,trends,boot):
    macro=summary[summary.scope=='product_macro_mean'].set_index('model');micro=summary[summary.scope=='all_product_cases_micro'].set_index('model')
    facts=[]
    for metric in ['MAE','RMSE','MAE_7days']:
        s=macro[metric].sort_values();facts.append(f'점 추정 최저는 {s.index[0]} {s.iloc[0]:.6f}kg. 상위 후보 차이는 CI와 함께 판단한다.')
    s=micro.WAPE.sort_values();facts.append(f'물량 기준 WAPE 최저는 {s.index[0]} {s.iloc[0]:.6f}%. 작은 상품과 큰 상품의 절대오차 가중 효과가 다르다.')
    facts.append('Bias의 절댓값이 작아도 과소/과대 오차가 상쇄된 것일 수 있다. MAE와 따로 읽는다.')
    facts.append('RF-B/HARD/Hybrid는 서로 다른 지표에서 점 순위가 다르다. 주간 최저와 일별 최저가 다르며 확정적 전면 우위가 아니다.')
    b=business[(business.scope=='product_macro_mean')&(business.rank_daily_MAE==1)];facts.append('사업자별 최저 점 추정: '+', '.join(f'B{r.business_id} {r.model} ({r.MAE:.4f}kg)' for r in b.itertuples()))
    facts.append('서로 다른 물량의 사료를 WAPE로 함께 본다. 이 그림은 사료별 단계/사업자 실제량·예측량을 먼저 합산한 값이다.')
    facts.append('두수 추가의 효과는 단계별 차이 CSV에서 확인한다. 성능 차이가 중복 정보/시차의 인과적 증거는 아니다.')
    winners=pm[pm.rank_daily_MAE==1].model.value_counts();facts.append('27개 상품의 일별 점 1위 분포: '+', '.join(f'{k} {v}개' for k,v in winners.items())+'. 동일 상품군별 선택은 이미 본 평가 구간의 사후 선택이다.')
    t=trends[trends.model.isin(TOP)];facts.append('상위 세 후보의 h7-h1 MAE 차이: '+', '.join(f'{r.model} {r.difference_h7_minus_h1:+.6f}kg' for r in t.itertuples())+'. 단조 증가를 가정하지 않는다.')
    facts.append('음수 예측 오차는 과소 방향, 양수는 과대 방향이다. 누적 사례량은 겹치는 7일 예측으로 중복되며 실제 손실/재고 부족을 뜻하지 않는다.')
    facts.append(f'{int(boot.reused_existing.sum())}개 통계량은 기존 CI를 재사용하고 {int((~boot.reused_existing).sum())}개 빠진 통계량만 계산했다. 0을 포함하면 우위를 확정하지 않는다.')
    facts.append('주기 정보/소비 추가 뒤 큰 개선과 두수/상대 재고 확장 뒤 악화가 함께 보인다. 개발 순서와 성능 차이는 인과관계가 아니다.')
    specs=[('전체 MAE','모델','MAE kg','낮은 평균 절대오차와 근접 후보','일별 기준 후보군 압축'),('전체 RMSE','모델','RMSE kg','큰 오차의 영향','드문 큰 납품 수요 오차 감시'),('7일 누적 MAE','모델','7일 합계 오차 kg','일별과 주간 순위 차이','주간 수요계획 후보 비교; 발주량은 별도 재고/미입고 필요'),('WAPE','모델','절대오차/실제량 %','물량 크기에 대한 상대 오차','물량 규모가 다른 상품/사료 비교'),('Bias','모델','예측-실제 kg','방향과 상쇄 가능성','부족/과잉 방향 감시; 실제 손실 비용 추정은 불가'),('상위 세 후보','모델','각 오차 kg','작은 점 차이를 CI와 함께 읽기','운영 복잡성과 목적별 절충'),('사업자','사업자','모델별 MAE kg','사업자 물량/주기 차이','사업자별 성능 감시'),('사료 종류','기존 사료','WAPE %','단계 합산 후의 물량 오차','사료별 공급 계획 점검'),('성장 단계','단계','MAE kg','두수 추가 효과의 비일관성','단계별 드리프트 점검'),('개별 상품','사업자:상품 코드','모델별 MAE kg 색상','전 상품 동일 우승 모델인지','취약 상품 확인; 사후 상품별 앙상블을 새로 개발하지 않음'),('예측 일차','h=1~7','MAE kg','단조 증가/감소 여부','리드타임별 모니터링'),('과소/과대','모델','비율 % 및 오차량 kg','동일 Bias라도 양방향 위험 존재','실제 비용 자료 확보 전 방향별 지표로 판단'),('통계 비교','오차 차이 kg','모델 쌍/지표','구간의 0 포함과 의존성','점 순위만으로 운영 교체하지 않음'),('개발 과정','기록상 모델 확장 순서','오차 kg','복잡화=개선이 아님','추가 입력의 비용/정보 가치를 평가')]
    blocks=[]
    for i,((name,x,y,focus,use),fact) in enumerate(zip(specs,facts),1):
        blocks.append(f'''### 그래프 {i:02d}: {name}

- 보여주는 내용: {name}의 기존 평가 결과 재계산 비교.
- 가로축/세로축: {x} / {y}. 히트맵은 가로축 범주·세로축 모델, 색상이 지표다. 가로 막대는 모델이 세로축이고 수치가 가로축이다.
- 읽을 부분: {focus}.
- 사전 예상: 이 38단계 그래프별 새 가설의 사전 기록은 없다. 기존 결과를 이미 본 상태의 **사후 해석**이다.
- 실제 결과: {fact}
- 예상과 실제 차이: 사전 가설이 없어 차이를 사전 예측의 적중/실패로 판정하지 않는다.
- 사실/가능한 원인 구분: 위 수치가 관측된 사실이다. 고정 주문 주기, 입력 중복, 월별 시차, 자료 단위/추정 방식은 가능한 설명이며 인과적으로 확정되지 않았다.
- 업무 활용: {use}.
''')
    return '\n'.join(blocks)


# 후보의 지표·운영비용·신뢰구간을 함께 설명한 선정안이다. 연구명이 곧 Oracle 등록 코드나 실제 배포 완료를 뜻하지 않는다.
def reports(products,train,test,frames,pm,summary,business,feed,stage,horizon,under,trends,effects,boot,ops,paths,hashes,start):
    macro=summary[summary.scope=='product_macro_mean'].set_index('model').reindex(MODELS);micro=summary[summary.scope=='all_product_cases_micro'].set_index('model').reindex(MODELS)
    tops=pm[pm.rank_daily_MAE==1];best=business[(business.scope=='product_macro_mean')&(business.rank_daily_MAE==1)]
    selection=pd.DataFrame([
        dict(purpose='일별 주문량 정밀도 후보',proposal='TWO_STAGE_RF_HARD',reason='일별 MAE 점 최저. RF-B 대비 CI는 0 포함; 기본 운영 교체의 확정 근거 아님',condition='소비 수집/54개 공유 모델 버전·확률 경로 검토 후 shadow 검증'),
        dict(purpose='주간 발주량 계획용 수요 후보',proposal='HYBRID_FARM_CYCLE_RF',reason='주간 점 최저. HARD/RF-B 대비 구간이 겹치므로 확정 우위 아님',condition='재고·미입고·미출고와 별도로 결합해야 실제 발주량 산출 가능'),
        dict(purpose='설명 가능성 중심',proposal='Farm Cycle B',reason='주문 주기×관측 평균 소비라는 규칙. 상위 RF보다 오차 큼',condition='고정 주기 모의 특성/지연 처리 가정 명시'),
        dict(purpose='운영 기본 모델 선정안',proposal='TWO_STAGE_RF_HARD',reason='일별 MAE/WAPE 점 최저, RF-B 대비 RMSE/주간 구간 감소 신호, 54개 모델 artifact 보존. Hybrid 대비 확정 우열 없음',condition='분류/양수회귀 두 경로 유지보수 비용·고정 주기 한계 감안. 사용자 승인·입력/버전/결측 계약 및 별도 운영 검증 전 변경 없음'),
        dict(purpose='소비량 미확보 대체 후보',proposal='Farm Cycle A; RF-A는 artifact 확보 후 대안, MA30은 단순 비교 기준',reason='모두 주문 이력 기반. Farm Cycle A는 별도 학습 파일 없이 설명 가능, RF-A는 오차가 더 낮으나 artifact 미저장',condition='원 주기 변화/지연 정책 검토. 이번에는 재학습/새 운영 실행 없이 제안만 함'),
        dict(purpose='실제 농가 재고 확보 후 연구',proposal='농가 재고/수령 기반 모델 재검토',reason='현재 상대 기준점 대용 모델은 실제 초기/수령 정보 없어 절대 소진 불명, 예측 성능도 낮음',condition='실제 초기 잔량·수령·반품·손실·재고 보고·주문 기준점 확보 후 별도 연구')])
    save(selection,'model_selection_recommendations_v4.csv')
    (DATA/'model_selection_decision_v4.json').write_text(json.dumps(dict(stage=38,status='PROPOSAL_PENDING_USER_REVIEW',primary_operating_candidate='TWO_STAGE_RF_HARD',daily_precision_candidate='TWO_STAGE_RF_HARD',weekly_shadow_candidate='HYBRID_FARM_CYCLE_RF',simple_regression_research_alternative='RF-B (serialized artifact unavailable)',no_consumption_fallback='Farm Cycle A; RF-A after approved artifact preparation',Oracle_current_codes=sorted(read('forecast_configs',ORACLE).model_code.unique().tolist()),direct_research_code_registration=False,operating_settings_changed=False,deployment_completed=False,new_training=False,future_forecasting_performed=False),ensure_ascii=False,indent=2),encoding='utf-8')
    elapsed=time.monotonic()-start
    source_info='\n'.join(f'- {k}_forecast_results_v4.csv → '+', '.join(v) for k,v in REGISTRY.items())
    report=f'''# FeedForecast V4 38단계 전체 비교 및 모델 선정안

## 간결한 요약

기존 16개 방식의 예측 CSV를 다시 읽어 동일한 68,040행/모델, 27상품, 360기준일, 향후7일과 실제량을 검증했다. 새 모델 학습·개발·튜닝·미래 예측을 하지 않았다. 주요 후보는 RF-B/HARD/Hybrid이며 일별 점 순위와 주간 점 순위가 다르다. **운영 기본 선정안은 TWO_STAGE_RF_HARD**다. 이는 정확도·통계 구간·보존 모델 파일 및 두 경로의 유지보수 부담을 함께 고려한 제안이며, 사용자 최종 검토 전 기존 운영 설정/Oracle/ZIP을 바꾸지 않았다.

RF-B 및 RF-A의 기존 학습 완료 기록은 있으나 프로젝트에 직렬화 모델 파일이 저장되지 않아 평가 CSV만으로 즉시 운영할 수 없다. 선정안인 two-stage/HARD 및 Hybrid의 모델 파일은 있다. 파일 존재만으로 운영 버전·입력·승인 계약이 완료된 것은 아니다. 이 단계는 추가 학습으로 artifact를 만들지 않는다.

## 목적과 기존 관찰

37-1은 농가 단위/주기/소비/두수 추가, 37-2는 발생/수량 분리, 37-3은 수학 기준+잔차 보정, 37-4는 상대 재고 대용을 평가했다. RF-B·HARD·Hybrid 근접, 두수 추가의 악화, 상대 재고 식별 한계는 이미 기존 보고서에서 관찰했다. 이번 자료는 이미 탐색한 평가 구간을 재사용하므로 새로운 독립 최종 성능 검증이 아니다. 새 사전 가설을 과거에 세운 것처럼 만들지 않았다.

## 공통 평가와 원본

학습 분리 CSV 2021-11-22~2025-11-20, 평가 2025-11-21~2026-11-21을 확인했다. 예측 CSV 자체에 학습 구간은 없으므로 선행 검증/실행 코드/분리 자료와 대조한 범위이며 모델 재학습으로 원 훈련을 재현하지 않았다. 모든 예측 키·사업자 소속·상품명·날짜·일차·표본·중복/누락·유한/비음수·실제량을 검증했다. 실제량의 허용오차는 {TOL}kg다. 센트 단위 원자료가 농가 합산 과정에서 갖는 부동소수점 차이만 표준 test 실제량에 맞췄으며 기존 파일을 수정하지 않았다.

{source_info}

같은 예측 대상 실제량을 여러 기준일·horizon에서 재사용한다. evaluation_case_volume은 겹치는 평가 사례 합계이고 실제 고유 거래량이 아니다. 고유 평가 기간 실제 주문량은 {test.demand_kg.sum():.2f}kg다. WAPE 분모 0은 정의 불가/NaN이며 평균에서 정의된 상품 수를 따로 기록한다. 현재 자료에서 정의 불가 상품 WAPE 수는 {int(pm.WAPE.isna().sum())}개다.

## 전체 비교: 상품 동일 비중 평균

{md(macro[METRICS].reset_index())}

MAE는 동일 표본 수여서 전체 상품 사례 평균과 같지만 RMSE는 sqrt(평균 제곱오차)와 상품별 RMSE 평균이 다르다. WAPE의 상품 평균은 상품을 동일 비중으로, 물량 기준 WAPE는 실제량 분모를 합한 비율로 계산한다.

### 전체 상품 사례 물량/오차 기준 (micro)

{md(micro[METRICS].reset_index())}

national_sum_products_first는 전체 실제/예측을 먼저 합친 국가 합계 단위다. 각 상품 오차가 상쇄될 수 있어 상품 MAE와 같은 문제로 해석하지 않는다. 상위 단위 CSV의 scope 열을 반드시 구분한다.

## 사업자·사료·성장 단계

사업자 전체 주문량을 먼저 합산한 지표와 사업자 상품 9개의 평균을 별도로 저장했다. 사업자별 macro MAE 점 1위:

{md(best[['business_id','model','MAE','MAE_7days','WAPE','actual_unique_test_period_kg']])}

사업자 과소/과대 방향은 by_business Bias로, 물량/사례/학습 주기 차이는 같은 파일 및 제품/일차 자료로 확인한다. 단순한 사업자 MAE 차이가 데이터 품질/규모의 인과효과는 아니다.

사료별 CSV는 같은 사업자의 같은 사료 3단계를 먼저 합산한 business_sum_products_first를 기본 상위 단위로 제공하고, product macro 및 사업자 전체 합산도 별도로 기록한다. 물량이 다른 사료는 WAPE를 함께 본다. 성장 단계에도 동일한 구분을 적용했다.

두수 추가의 단계별 변화 (신규-기준, 음수는 감소):

{md(effects)}

특정 단계의 개선/악화만으로 두수가 쓸모없다고 하거나 입력 중복/월별 시차가 원인이라고 확정하지 않는다. 실제 월별 공개 시각 부재에 따른 직전 완료 원월 가정, 총두수/단계/대응두수의 중복은 가능한 원인이다. 새 제거/재학습 실험은 하지 않았다.

## 27개 개별 상품

모델별 5지표·일별/주간 순위를 by_product에, 일별 상위3을 product_top3에 저장했다. 모든 상품에서 같은 모델이 점 1위인 것은 아니다. 일별 1위 빈도:

{md(tops.model.value_counts().rename_axis('model').reset_index(name='products'))}

상품별 최저/상위3은 이미 본 같은 구간의 사후 비교다. 상품별 최고를 묶어 새 앙상블을 만들거나 그 성능을 독립 검증으로 주장하지 않았다. 상품마다 물량, 농가 주기·소비 변화 및 잔차 크기가 달라 점 순위가 바뀔 수 있으나 그 원인을 인과적으로 확인하지 않았다.

## 예측 일차와 오차 방향

by_horizon은 h별 MAE/RMSE/Bias/WAPE이며 단일 h에 7일 누적 MAE를 잘못 붙이지 않고 NaN으로 둔다. 다음은 주목한 세 후보의 h1/h7 변화다.

{md(trends[trends.model.isin(TOP)])}

고정 주기, 같은 기준일의 직접 7일 특징, h별 대상 날짜 구성 때문에 오차가 항상 단조 증가할 필요는 없다. under_over 파일은 1e-8kg 이내를 수치상 일치로 두고 비율·총량·조건부 평균·signed 분위수·절대오차 95/99분위수를 제공한다. large_errors에는 모델별 절대오차 상위20사례를 저장했다.

과소예측은 부족/납품지연/추가발주 위험 방향, 과대는 과잉/보관/유통기한 위험 방향이다. 실제 재고와 입출고·비용을 확인하지 않아 실제 부족량·손실액을 뜻하지 않는다. 같은 Bias라도 과소/과대가 상쇄될 수 있다. 임의의 비용 가중치나 종합 점수를 만들지 않았다.

## 상위 세 모델 통계 비교

기존 설정: 7일 원형 이동블록, 1000회, seed42. 같은 날짜 기준일을 모든 상품/모형에서 함께 추출해 시간 중첩과 상품 상관을 일부 유지했다. MAE/주간 MAE의 완료된 두 쌍은 재사용했고, 누락 RMSE 및 Hybrid-HARD 비교만 새 계산했다. RMSE bootstrap 통계량은 상품별 sqrt(MSE)를 먼저 계산한 동일 비중 평균이다.

{md(boot)}

구간이 0을 포함하면 우위를 확정하지 않는다. 7일 블록이 모든 14일 이상 주기 의존성까지 제거하는 것은 아니며 반복 비교·평가 자료 재사용·모의 생성 구조의 한계가 남는다. 다중 비교 후 새 최저 모델을 독립적인 확정 우승자로 해석하지 않는다.

## 운영 가능성과 선정안

정량값은 기존 기록·파일 크기로 측정하고, 유지보수/설명성/복잡성은 정성 판단으로 표시했다. 미기록 순수 학습 시간이나 미저장 모델 크기는 NaN(확인 불가)다. 두 단계 HARD/EXPECTED는 같은 54개 모델과 비용을 공유하므로 합산해 108개로 계산하지 않는다. 기존 실행시간의 측정 구간도 표에 명시했다.

{md(ops[['model','feature_count','learner_count','recorded_fit_or_fit_plus_eval_seconds','serialized_model_bytes','artifact_status','Oracle_data_feasibility']])}

사육 두수 원월 자료는 현재 Oracle에 없다. 소비 테이블이 있다고 실제 농가에서 매일 수집·확인될 것이라 가정하지 않는다. 소비 미수집/지연의 정책과 데이터 품질 계약이 필요하다. 상대 재고 대용 모델은 초기 재고/실제 수령 정보가 없고 성능도 낮아 실제 소진 운영안에서 제외한다.

{md(selection)}

HARD 선정안은 MAE 점 최저만으로 자동 선정한 것이 아니다. RF-B 대비 MAE 차이의 구간은 0을 포함하지만 RMSE/주간 MAE 구간에는 감소 신호가 있고, Hybrid 대비 세 지표 우열은 확정되지 않았다. 평가에 사용한 분류/조건부량 artifact가 모두 존재하고 별도 수학 기준+잔차 동기화 없이 같은 21변수에서 두 경로를 결합할 수 있다는 점을 함께 고려했다. 단일 RF-B보다 관리 대상이 늘며 확률/발생 오분류 드리프트 위험도 있어 별도 운영 검증이 필요하다. 초기 RF-B 단순 경로안을 검토했으나 이 아티팩트/구간 증거를 포함해 선정 제안을 HARD로 정리했다. RF-B는 단순 비교/대체 연구안으로 유지하되 artifact 부재를 해결하기 위해 이번에 재학습하지 않았다. 설명 중심 분석에는 Farm Cycle B, 소비가 없으면 Farm Cycle A를 우선 규칙 대체안으로, artifact 준비 후 RF-A를 더 정교한 대안으로 제안한다. Hybrid는 주간 shadow 비교 후보이며 어떤 운영 교체도 실행하지 않았다.

HWP 허용 모델 코드는 BASELINE/RANDOM_FOREST/LSTM이며 현재 CSV 활성 설정은 BASELINE/RANDOM_FOREST다. RF-B/HARD/Hybrid 등의 연구 명칭을 Oracle code로 직접 등록할 수 있다고 가정하지 않는다. RANDOM_FOREST 계열로 실행하려 해도 적용 버전·입력·Bottom-up 합산·전처리/결과 계약이 승인돼야 한다. Oracle 구조/설정은 바꾸지 않았다. LSTM은 이번 분석에서 개발하지 않았다.

다음 단계에서 검토할 자료는 기존 Oracle 주문/상품/농가/소비의 마감 시점 이력, 학습 artifact 및 버전/결측 정책, 실제 재고/미입고/미출고와 운영 비용이다. 이는 검토 목록이며 39단계 미래 수요 생성·재학습·운영 등록을 수행한 것이 아니다.

## 그래프별 한국어 해설

{graph_notes(summary,business,feed,stage,pm,trends,boot)}

## 학습 용어: 식/단위/예시

- Baseline: 비교 출발점. MA30은 최근 30일 주문 평균으로 7일을 예측하는 기준이다. 복잡한 모델은 이 기준 대비 이점을 설명해야 한다.
- Model Selection: 목적/검증/자료/운영비용을 함께 검토해 모형을 고르는 과정. 이번 HARD 기본안은 점 1위만이 아니라 통계 구간/아티팩트 존재/유지보수의 절충이다.
- Feature Engineering: 과거 관측을 예측 입력으로 바꾸는 작업. 예: (마지막 주문 후 경과일+h) MOD 반올림 주기는 대상일의 주기 위치이며 미래 실제 주문을 읽지 않는다.
- Feature Selection: 사용할 입력의 선택. RF-B의 21개에 두수 5개를 붙인 RF-C가 항상 좋아지지 않았다. 이것이 실제 두수의 일반적 무가치를 증명하지 않는다.
- MAE=평균(|예측-실제|), kg. 실제 [100,200], 예측 [90,230]이면 (10+30)/2=20kg.
- RMSE=sqrt(평균((예측-실제)^2)), kg. 같은 예는 sqrt((100+900)/2)=22.3607kg. 큰 오차를 더 강조한다.
- WAPE=절대오차 합/실제량 절댓값 합*100, %. 같은 예는 40/300*100=13.3333%. 실제 합이 0이면 정의 불가다.
- Bias=평균(예측-실제), kg. 같은 예는 (-10+30)/2=10kg. 반대 방향 오차가 상쇄될 수 있다.
- 7일 누적 MAE: 각 기준일/상품에서 7일 실제/예측을 먼저 합친 뒤 절대 차이를 평균. 일별 MAE 7배와 같지 않다.
- Block Bootstrap: 시간적으로 붙은 기준일 블록을 모형/상품에 같은 인덱스로 재추출한다. 이번 블록 7일/1000회 결과는 고정주기/반복 평가 한계 아래의 탐색적 불확실성이다.
- Trade-off: 한 기준의 개선과 다른 비용/목적의 절충. Hybrid 주간 점 성능과 RF-B 단일 경로 유지보수는 서로 다른 판단 요소다.
- Asymmetric Loss: 과소와 과대 오차의 비용이 다른 손실. 예를 들어 L=c_under*MAX(actual-pred,0)+c_over*MAX(pred-actual,0). 실제 c가 없으므로 수치 비용을 임의로 대입해 선정하지 않았다.

## 검증/실행

기존 파일 {len(hashes)}개 해시를 전후 대조했다. 새 학습·튜닝·기존 파일 변경 없이 지표와 구간만 재계산했다. 보고서 순위 연결 오류를 수정한 최종 성공 실행의 처리 경과는 보고서 기록 직전 {elapsed:.3f}초(기완료 구간/그래프 재사용, 누적 개발 시간 미측정)이며 최종 검증 JSON에 종료 직전 시간과 산출물 수를 남긴다. 38단계까지만 완료한다.
'''
    write('model_selection_report_v4.md',report)
    short=f'''# V4 38단계 요약

운영 기본 선정안: **TWO_STAGE_RF_HARD**. 사용자의 최종 검토 전 기존 모델/설정/Oracle/ZIP을 바꾸지 않았다. HARD의 분류/조건부량 54개 artifact는 보존돼 있으나 입력·버전·운영 검증 계약을 확인하기 전 배포 완료로 보지 않는다. 단순 RF-B는 artifact 미저장 상태이며 이번에 재학습하지 않는다.

아래는 상품별 지표의 동일 비중 평균이며 WAPE도 상품별 비율 평균(%)이다. 전체 물량 WAPE는 summary CSV의 all_product_cases_micro로 구분한다.

{md(macro.loc[TOP,METRICS].reset_index())}

HARD는 일별 MAE 점 최저, Hybrid는 RMSE/7일 누적 MAE 점 최저다. 통계 비교와 운영 복잡성을 함께 판단하며 특정 모형의 전면 우위를 단정하지 않는다. 설명용 Farm Cycle B, 소비 미확보 시 Farm Cycle A 규칙과 RF-A(artifact 준비 필요) 대안을 제안한다. 현재 상대 재고 모형은 실제 소진 모형이 아니다.

16개 모형 모두 같은 68,040행/모형에서 검증했다. 전체/사업자/사료/단계/상품/horizon/과소과대는 별도 CSV에 있고 14개 그래프와 해설은 상세 보고서에 있다. 전체 데이터는 고정 주문 주기의 모의 자료이며 평가 구간을 반복 탐색한 한계가 있다. 39단계는 수행하지 않았다.
'''
    write('model_comparison_brief_v4.md',short)


# 보존→동일평가 재집계→구간/운영비교→그림/선정안 저장을 연결한다. 모델fit이나 새 미래예측을 하지 않는다.
def main():
    start=time.monotonic();hashes=preserve()
    products,mapping,train,test,frames,pm=load_and_validate()
    summary,business,feed,stage,horizon,under,trends,effects=comparison_tables(products,mapping,test,frames,pm)
    pm=read('model_comparison_by_product_v4')
    boot=bootstrap(frames,products);ops=operational();save(pd.DataFrame(CHECKS),'model_comparison_validation_checks_v4.csv');paths=make_figures(summary,business,feed,stage,pm,horizon,under,boot)
    reports(products,train,test,frames,pm,summary,business,feed,stage,horizon,under,trends,effects,boot,ops,paths,hashes,start)
    verify(hashes);save(pd.DataFrame(CHECKS),'model_comparison_validation_checks_v4.csv')
    validation='# V4 38단계 검증 결과\n\n'+md(pd.DataFrame(CHECKS))+'\n\n모든 비교는 기존 예측 CSV 기반이며 재학습하지 않았다. 위 검증은 저장 자료의 평가 조건/지표 일치 검증이며 새 독립 holdout 검증이 아니다. 학습 기간은 분리 CSV와 선행 실행/검증 기록으로 확인한 범위다. 기존 입력·모델·설정은 변경하지 않았다.\n'
    write('model_comparison_validation_v4.md',validation)
    state=dict(status='PASS',models=len(frames),rows_per_model=len(next(iter(frames.values()))),origins=360,products=len(products),checks=len(CHECKS),failed=sum(r['status']=='FAIL' for r in CHECKS),old_files_preserved=len(hashes),graphs=len(paths),bootstrap_reused_statistics=int(boot.reused_existing.sum()),bootstrap_new_statistics=int((~boot.reused_existing).sum()),trained_models=0,operating_settings_changed=False,operating_proposal='TWO_STAGE_RF_HARD pending user review, input/version contract and operational validation',elapsed_seconds=round(time.monotonic()-start,3))
    (DATA/'model_comparison_completion_v4.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    outputs=[Path(__file__).resolve()]+[p for p in DATA.rglob('*') if p.is_file() and (p.name.startswith(PREFIXES) or (p.parent==FIG and p.name.startswith('17_'))) and p.name!='model_comparison_output_manifest_v4.csv']
    manifest=pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(set(outputs))]);save(manifest,'model_comparison_output_manifest_v4.csv')
    print(summary[summary.scope=='product_macro_mean'][['model']+METRICS].to_string(index=False));print(json.dumps(dict(**state,new_files=len(manifest)+1),ensure_ascii=False))

if __name__=='__main__':main()
