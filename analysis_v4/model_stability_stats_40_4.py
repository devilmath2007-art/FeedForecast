# 학습 안내: 고정 A와 월별 B를 같은 표본에서 지표·분류·조건부 수량·의존성을 고려한 구간으로 비교한다.
# 학습 관점: macro와micro / B-A 차이 / 월별 층화 블록구간 / 단기 표본 한계.
"""대응 평가/상위 합산/분류와 수량/월별 층화 블록 부트스트랩."""
import time,json
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,brier_score_loss,mean_absolute_error,mean_squared_error
import model_stability_core_40_4 as c

METRICS=['MAE','RMSE','MAE_7days','Bias','WAPE']

# 실제/예측 표를 받아5지표와 중복 평가사례 kg·고유 대상일 kg를 구분해 반환한다. WAPE 분모0은NaN이다.
def measures(d):
    actual=d.actual_kg.to_numpy(float);error=d.predicted_kg.to_numpy(float)-actual;den=np.abs(actual).sum()
    keys=['origin_date']+(['product_id'] if 'product_id' in d else [])
    weekly=d.groupby(keys)[['actual_kg','predicted_kg']].sum()
    unique=['forecast_date']+(['product_id'] if 'product_id' in d else [])
    return dict(MAE=float(np.abs(error).mean()),RMSE=float(np.sqrt(np.mean(error**2))),MAE_7days=float((weekly.predicted_kg-weekly.actual_kg).abs().mean()),Bias=float(error.mean()),WAPE=float(np.abs(error).sum()/den*100) if den else np.nan,evaluation_rows=len(d),origins=d.origin_date.nunique(),actual_evaluation_case_kg=float(actual.sum()),predicted_evaluation_case_kg=float(d.predicted_kg.sum()),actual_unique_target_kg=float(d.drop_duplicates(unique).actual_kg.sum()))

def sum_first(d):
    return d.groupby(['origin_date','forecast_date','horizon_day'],as_index=False)[['actual_kg','predicted_kg']].sum()

# 월별/통합 상품macro·micro·합산후 지표를 별도로 계산한다. 단순3개월 평균과 전체 사례 합산은 같은 가중이 아니다.
def metrics_tables(product):
    monthly=[];products=[];overall=[]
    for (month,arm),d in product.groupby(['validation_month','arm']):
        per=[]
        for (b,p),g in d.groupby(['business_id','product_id']):
            m=measures(g);per.append(m);products.append(dict(period=month,arm=arm,business_id=b,product_id=p,product_code=g.product_code.iloc[0],product_name=g.product_name.iloc[0],**m))
        micro=measures(d);macro={k:float(pd.DataFrame(per)[k].mean()) for k in METRICS}
        monthly.extend([dict(validation_month=month,arm=arm,scope='product_macro_mean',**{**micro,**macro}),dict(validation_month=month,arm=arm,scope='all_product_cases_micro',**micro),dict(validation_month=month,arm=arm,scope='national_sum_products_first',**measures(sum_first(d)))])
    for arm,d in product.groupby('arm'):
        per=[]
        for (b,p),g in d.groupby(['business_id','product_id']):
            m=measures(g);per.append(m);products.append(dict(period='ALL',arm=arm,business_id=b,product_id=p,product_code=g.product_code.iloc[0],product_name=g.product_name.iloc[0],**m))
        micro=measures(d);macro={k:float(pd.DataFrame(per)[k].mean()) for k in METRICS};overall.extend([dict(arm=arm,scope='pooled_product_macro',**{**micro,**macro}),dict(arm=arm,scope='pooled_all_product_cases_micro',**micro),dict(arm=arm,scope='national_sum_products_first',**measures(sum_first(d)))])
    monthframe=pd.DataFrame(monthly)
    for (arm,scope),g in monthframe[monthframe.scope.ne('national_sum_products_first')].groupby(['arm','scope']):overall.append(dict(arm=arm,scope='simple_mean_3_months_'+scope,**g[METRICS].mean().to_dict()))
    pframe=pd.DataFrame(products);c.save(monthframe,'model_stability_monthly_metrics_40_4.csv');c.save(pd.DataFrame(overall),'model_stability_overall_metrics_40_4.csv');c.save(pframe,'model_stability_by_product_40_4.csv')
    for col,name in [('business_id','business'),('feed_type','feed_type'),('feeding_stage','stage')]:
        rows=[]
        for period,d in [('ALL',product)]+list(product.groupby('validation_month')):
            for (arm,value),g in d.groupby(['arm',col]):rows.append(dict(period=period,arm=arm,group=value,scope='sum_products_first',**measures(sum_first(g))))
        c.save(pd.DataFrame(rows),'model_stability_by_'+name+'_40_4.csv')
    effects=[]
    for (period,pid),g in pframe.groupby(['period','product_id']):
        a=g[g.arm=='A'].iloc[0];b=g[g.arm=='B'].iloc[0];row=dict(period=period,product_id=pid,business_id=a.business_id,product_code=a.product_code,product_name=a.product_name)
        for k in METRICS:row[k+'_A']=a[k];row[k+'_B']=b[k];row[k+'_change']=b[k]-a[k];row[k+'_change_pct']=(b[k]-a[k])/abs(a[k])*100 if a[k]!=0 else np.nan
        effects.append(row)
    c.save(pd.DataFrame(effects),'model_stability_product_effects_40_4.csv')
    changes=[]
    for (month,scope),g in monthframe.groupby(['validation_month','scope']):
        a=g[g.arm=='A'].iloc[0];b=g[g.arm=='B'].iloc[0]
        for k in METRICS:changes.append(dict(validation_month=month,scope=scope,metric=k,A=a[k],B=b[k],B_minus_A=b[k]-a[k],change_pct=(b[k]-a[k])/abs(a[k])*100 if a[k] else np.nan))
    c.save(pd.DataFrame(changes),'model_stability_monthly_changes_40_4.csv')

# 같은 농가 예측키의 A/B를 짝짓고 발생분류와 양수조건부 수량을 분리해 평가한다. 양쪽이 모두 맞힌 양수만 고르면 표본 선택이 달라진다.
def class_and_quantity(farm):
    keys=c.KEYS;paired=farm[farm.arm=='A'].merge(farm[farm.arm=='B'],on=keys,suffixes=('_A','_B'),validate='one_to_one');paired['changed']=(paired.order_probability_A>=.5)!=(paired.order_probability_B>=.5)
    c.save(paired[paired.changed],'model_stability_occurrence_changes_40_4.csv');classrows=[];regrows=[]
    for period,p in [('ALL',paired)]+list(paired.groupby('validation_month_A')):
        truth=p.actual_kg_A.to_numpy()>0;both=truth&(p.order_probability_A.to_numpy()>=.5)&(p.order_probability_B.to_numpy()>=.5)
        for arm in ['A','B']:
            prob=p['order_probability_'+arm].to_numpy();pred=prob>=.5
            classrows.append(dict(period=period,arm=arm,rows=len(p),Accuracy=accuracy_score(truth,pred),Precision=precision_score(truth,pred,zero_division=0),Recall=recall_score(truth,pred,zero_division=0),F1=f1_score(truth,pred,zero_division=0),Brier=brier_score_loss(truth,prob),actual_order_rate=float(truth.mean()),predicted_order_rate=float(pred.mean()),changed_AB_cases=int(p.changed.sum()),TP=int((truth&pred).sum()),FP=int((~truth&pred).sum()),FN=int((truth&~pred).sum()),TN=int((~truth&~pred).sum())))
            for label,mask in [('actual_positive_same_samples',truth),('both_correct_positive_common_samples',both)]:
                actual=p.loc[mask,'actual_kg_'+arm].to_numpy();q=p.loc[mask,'conditional_quantity_kg_'+arm].to_numpy();err=q-actual
                regrows.append(dict(period=period,arm=arm,sample_definition=label,rows=len(actual),MAE=float(np.abs(err).mean()) if len(err) else np.nan,RMSE=float(np.sqrt(np.mean(err**2))) if len(err) else np.nan,Bias=float(err.mean()) if len(err) else np.nan,WAPE=float(np.abs(err).sum()/np.abs(actual).sum()*100) if np.abs(actual).sum() else np.nan))
    c.save(pd.DataFrame(classrows),'model_stability_classification_metrics_40_4.csv');c.save(pd.DataFrame(regrows),'model_stability_conditional_regression_40_4.csv')

# 오차 분위수와 사후 최대 개선/악화 사례를 저장한다. 사례 선택은 탐색이며 일반 성능의 대표 표본이 아니다.
def distributions_and_examples(product):
    rows=[]
    for (month,arm),d in product.groupby(['validation_month','arm']):
        for level,v in [('daily_product_cases',d.error.to_numpy()),('weekly_product_origin',d.groupby(['product_id','origin_date']).error.sum().to_numpy())]:
            rows.append(dict(validation_month=month,arm=arm,unit=level,cases=len(v),error_p05=np.quantile(v,.05),error_median=np.median(v),error_p95=np.quantile(v,.95),absolute_p95=np.quantile(np.abs(v),.95),absolute_p99=np.quantile(np.abs(v),.99),absolute_max=np.max(np.abs(v))))
    c.save(pd.DataFrame(rows),'model_stability_error_distributions_40_4.csv')
    keys=['business_id','product_id','origin_date','forecast_date','horizon_day'];a=product[product.arm=='A'];b=product[product.arm=='B'];j=a.merge(b,on=keys,suffixes=('_A','_B'),validate='one_to_one');j['absolute_error_reduction_A_minus_B']=j.absolute_error_A-j.absolute_error_B
    c.save(j.sort_values('absolute_error_reduction_A_minus_B').head(20),'model_stability_largest_deteriorations_40_4.csv');c.save(j.sort_values('absolute_error_reduction_A_minus_B',ascending=False).head(20),'model_stability_largest_improvements_40_4.csv')
    c.save(product.sort_values('absolute_error',ascending=False).head(100),'model_stability_largest_errors_40_4.csv')

# 월별 원점 층 안에서 연속 블록을 재표집해 B-A 지표 차이의95% 백분위 구간을 계산한다. 두 방식에 같은 재표집 인덱스를 쓴다.
# 짧은 월별 표본과 겹친7일 예측의 의존성 한계를 남기며0 포함 여부만으로 현장 우수성을 확정하지 않는다.
def bootstrap(product):
    started=time.monotonic();p=c.plan()['bootstrap'];periods=['ALL']+sorted(product.validation_month.unique());rows=[]
    for period in periods:
        d=product if period=='ALL' else product[product.validation_month==period];origins=sorted(d.origin_date.unique());pids=sorted(d.product_id.unique());n=len(origins);panels={}
        for arm in ['A','B']:
            x=d[d.arm==arm].sort_values(['origin_date','product_id','horizon_day']);actual=x.actual_kg.to_numpy().reshape(n,len(pids),7);pred=x.predicted_kg.to_numpy().reshape(actual.shape);panels[arm]=(actual,pred-actual)
        months={m:np.array([i for i,x in enumerate(origins) if (pd.Timestamp(x)+pd.Timedelta(days=1)).strftime('%Y-%m')==m]) for m in sorted(d.validation_month.unique())}
        rng=np.random.default_rng(p['seed']);draws=[]
        for _ in range(p['resamples']):
            index=[]
            for m,ids in months.items():
                length=min(p['block_origins'],len(ids));starts=rng.integers(0,len(ids)-length+1,size=int(np.ceil(len(ids)/length)));index.extend(ids[np.concatenate([np.arange(s,s+length) for s in starts])[:len(ids)]])
            draws.append(np.array(index))
        # 표본 패널과 인덱스로 지표 배열을 반환한다. 상품macro RMSE/WAPE는 상품별 계산 후 평균하고 micro는 전체 사례에서 계산한다.
        def calculate(panel,index,scope):
            a,err=panel;a=a[index];err=err[index];axes=(0,2)
            mae=np.abs(err).mean();bias=err.mean();week=np.abs(err.sum(axis=2)).mean()
            if scope=='product_macro_equal_weight':
                rmse=np.sqrt((err**2).mean(axis=axes)).mean();den=np.abs(a).sum(axis=axes);rat=np.divide(np.abs(err).sum(axis=axes),den,out=np.full(len(pids),np.nan),where=den>0);wape=np.nanmean(rat)*100
            else:rmse=np.sqrt(np.mean(err**2));wape=np.abs(err).sum()/np.abs(a).sum()*100 if np.abs(a).sum() else np.nan
            return np.array([mae,rmse,week,bias,wape])
        for scope in ['product_macro_equal_weight','all_product_cases_micro']:
            point=calculate(panels['B'],np.arange(n),scope)-calculate(panels['A'],np.arange(n),scope)
            estimates=np.array([calculate(panels['B'],i,scope)-calculate(panels['A'],i,scope) for i in draws]);low,high=np.nanpercentile(estimates,[2.5,97.5],axis=0)
            for k,metric in enumerate(METRICS):rows.append(dict(period=period,scope=scope,metric=metric,B_minus_A=point[k],CI95_low=low[k],CI95_high=high[k],includes_zero=bool(low[k]<=0<=high[k]),resamples=p['resamples'],block_origins=p['block_origins'],seed=p['seed'],origins=n,month_stratified=True,circular=False,short_sample_warning=True,interpretation='조건부 탐색 구간; 월별 유효 블록 약3~4개, 기존 탐색 구간 재사용'))
    c.save(pd.DataFrame(rows),'model_stability_bootstrap_40_4.csv');c.write('bootstrap_execution_40_4.json',dict(seconds=time.monotonic()-started,settings=p));return rows

# A/B 동일 실제값·7일범위·농가합계·독립지표·학습일·모델 경로 분리를 대조해 체크목록을 반환한다.
def validate(product,farm):
    checks=[]
    def ok(name,value):c.check(value,name);checks.append(dict(check=name,status='PASS'))
    dates=[d for m in c.plan()['months'] for d in c.origins_for(m['month'])];products=sorted(product.product_id.unique());n=len(products)
    ok('74개 자동 기준일과2방식 상품행수',product.origin_date.nunique()==len(dates) and len(product)==len(dates)*n*7*2)
    ok('동일키 중복없음',not product.duplicated(['arm','product_id','origin_date','forecast_date']).any())
    ok('월경계 안의7일/기준일 이후',((product.origin_date+pd.Timedelta(days=1)).dt.strftime('%Y-%m')==product.forecast_date.dt.strftime('%Y-%m')).all() and product.forecast_date.gt(product.origin_date).all() and product.groupby(['arm','product_id','origin_date']).horizon_day.nunique().eq(7).all())
    ok('예측 음수/NaN/inf 없음',product.predicted_kg.ge(0).all() and np.isfinite(product[['predicted_kg','actual_kg']]).all().all())
    keys=['product_id','origin_date','forecast_date','horizon_day'];a=product[product.arm=='A'].set_index(keys).sort_index();b=product[product.arm=='B'].set_index(keys).sort_index();ok('A/B동일키 실제값',a.index.equals(b.index) and np.allclose(a.actual_kg,b.actual_kg,rtol=0,atol=1e-7))
    monthly=c.read('model_stability_monthly_metrics_40_4.csv')
    for (month,arm),g in product.groupby(['validation_month','arm']):
        m=monthly[(monthly.validation_month==month)&(monthly.arm==arm)&(monthly.scope=='all_product_cases_micro')].iloc[0];w=g.groupby(['product_id','origin_date'])[['actual_kg','predicted_kg']].sum()
        independent=[mean_absolute_error(g.actual_kg,g.predicted_kg),np.sqrt(mean_squared_error(g.actual_kg,g.predicted_kg)),mean_absolute_error(w.actual_kg,w.predicted_kg),np.average(g.predicted_kg-g.actual_kg),np.abs(g.predicted_kg-g.actual_kg).sum()/np.abs(g.actual_kg).sum()*100]
        ok('독립 sklearn 지표 '+month+' '+arm,np.allclose(independent,m[METRICS].astype(float),rtol=0,atol=1e-7))
    daily=pd.read_csv(c.e.DATA/'daily_demand_v4.csv',parse_dates=['date']);actual=product[product.arm=='A'].merge(daily[['business_id','product_id','date','demand_kg']],left_on=['business_id','product_id','forecast_date'],right_on=['business_id','product_id','date'],how='left',validate='many_to_one');ok('기존V4 실제일수요 일치',actual.demand_kg.notna().all() and np.allclose(actual.actual_kg,actual.demand_kg,rtol=0,atol=1e-7))
    ok('농가 HARD0.5',np.allclose(farm.predicted_kg,np.where(farm.order_probability>=.5,farm.conditional_quantity_kg,0),rtol=0,atol=1e-8))
    sums=farm.groupby(['arm','product_id','origin_date','forecast_date']).predicted_kg.sum().sort_index();target=product.set_index(['arm','product_id','origin_date','forecast_date']).predicted_kg.sort_index();ok('농가→상품합계',sums.index.equals(target.index) and np.allclose(sums,target,rtol=0,atol=1e-7))
    probes=c.read('model_stability_leakage_checks_40_4.csv');ok('미래삭제변조/동일최신특징/고정원본재현',len(probes)==n*3 and probes[['features_equal','monthly_prediction_invariant','fixed_original_reproduced']].all().all())
    registry=c.read('monthly_model_registry_40_4.csv')
    for r in registry.itertuples():
        m,_=c.e.load_metadata(r.version,__import__('pathlib').Path(r.model_root));month_origins=c.origins_for(r.month)
        ok('실제학습상한/월중모델고정 '+r.month,m['training_from']<=m['training_to']<str(month_origins.min().date()) and m['actual_training_target_max_date']==m['training_to'] and m['research_only'] and len(m['reload_checks'])==n*2 and all(x['status']=='PASS' for x in m['reload_checks']))
        ok('기존설정유지 '+r.month,m['features']==c.e.FEATURES and m['feature_dtype']=='float32' and m['hyperparameters']==c.e.PARAMS and m['threshold']==.5)
    ok('운영/검증 모델 경로 분리',not c.MODELS.is_relative_to(c.e.MODEL_ROOT))
    ok('기존파일 SHA 보존',c.preserved()>0)
    c.save(pd.DataFrame(checks),'model_stability_validation_checks_40_4.csv');c.write('model_stability_validation_summary_40_4.json',dict(status='PASS',checks=len(checks),failed=0,protected_files=c.preserved(),product_rows=len(product),farm_rows=len(farm),new_models=int(registry.new_models.sum()),operating_models_changed=False,monthly_prediction_fits=0));return checks
