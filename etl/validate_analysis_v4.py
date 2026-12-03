# 학습 안내: 저장된 V4 평가 결과를 독립 재집계하고 V3와 같은 사료 단위로 비교한다.
# 학습 관점: MAE·RMSE·Bias / 7일 누적 오차 / 동일 평가 조건 / 과거 이력 검증.
"""AI 평가 파일을 독립 대조하고 V3와 같은 사료 단위 성능을 계산한다."""
import json
import pandas as pd
import numpy as np
from v4_common import *

# 입력 예측 표와 집계 키에서 지표 표를 반환한다. 오차=예측−실제이며 Bias의 양수는 과대 예측, 음수는 과소 예측을 뜻한다.
def metrics(result,keys):
    d=result.copy();d['error']=d.predicted_kg-d.actual_kg;d['abs']=d.error.abs();d['sq']=d.error**2
    # MAE=평균 절대오차, RMSE=제곱오차 평균의 제곱근이다. 둘 다 kg 단위지만 RMSE는 큰 오차에 더 민감하다.
    m=d.groupby(keys,as_index=False).agg(MAE=('abs','mean'),MSE=('sq','mean'),Bias=('error','mean'));m['RMSE']=np.sqrt(m.pop('MSE'))
    # 7일 누적 MAE는 기준일별 합계 예측과 합계 실제의 차이에 절댓값을 취한 평균이다. 일별 절대오차를 단순 합한 값과 다르다.
    w=d.groupby(keys+['origin_date'],as_index=False).agg(a=('actual_kg','sum'),p=('predicted_kg','sum'));w['ae']=(w.p-w.a).abs()
    return m.merge(w.groupby(keys,as_index=False).agg(MAE_7days=('ae','mean')),on=keys,validate='one_to_one')

# 기존 저장 일별 수요·학습/평가 분할·모델 설정·예측 CSV를 대조하고 검증 보고서를 작성한다. 이번 작업에서는 이 연구 검증기를 실행하지 않는다.
def main():
    checks=[]
    def check(n,ok,detail=''):checks.append(dict(check=n,status='PASS' if bool(ok) else 'FAIL',detail=str(detail)))
    products=read('products',OUT);mapping=pd.read_csv(REPORT/'product_id_mapping.csv').set_index('new_product_id')
    daily=read('daily_demand_v4',PROC);train=read('train_demand_v4',PROC);test=read('test_demand_v4',PROC)
    check('연속 일별 수요 49302행/27상품',len(daily)==49302 and daily.product_id.nunique()==27 and not daily.duplicated(['date','business_id','product_id']).any() and daily.groupby('product_id').date.nunique().eq(1826).all())
    check('학습 39420행/2021-11-22~2025-11-20',len(train)==39420 and train.date.min()=='2021-11-22' and train.date.max()=='2025-11-20')
    check('평가 9882행/2025-11-21~2026-11-21',len(test)==9882 and test.date.min()=='2025-11-21' and test.date.max()=='2026-11-21')
    check('학습/평가 날짜 중복 없음',set(train.date).isdisjoint(test.date) and len(train)+len(test)==len(daily))
    # 성장 단계 상품을 구상품 ID로 되돌려 합산해야 V3의 동일 사료 실제량과 공정하게 비교할 수 있다.
    olddaily=read('daily_demand_v3',ROOT/'data/processed');agg=daily.assign(old=daily.product_id.map(mapping.old_product_id),c=cseries(daily.demand_kg)).groupby(['date','business_id','old']).c.sum();oldagg=olddaily.assign(c=cseries(olddaily.demand_kg)).set_index(['date','business_id','product_id']).c
    check('V3 동일 사료 일별 실제 수요 보존',agg.sort_index().equals(oldagg.sort_index().rename_axis(['date','business_id','old'])))
    execution=read('analysis_execution_v4',PROC);check('04~15 분석 사본 12개 실제 실행',len(execution)==12 and execution.status.eq('PASS').all())
    specs=read('rf_model_specs_v4',PROC)
    expected_features='lag_1|lag_3|lag_7|lag_14|lag_30|ma7|ma14|ma30|std7|std30|day_of_week|horizon_day'
    check('27 RF 모델/기존 12변수 및 설정',len(specs)==27 and specs.product_id.nunique()==27 and specs.n_estimators.eq(100).all() and specs.max_depth.eq(12).all() and specs.min_samples_leaf.eq(5).all() and specs.random_state.eq(42).all() and specs.n_jobs.eq(-1).all() and specs.features.eq(expected_features).all() and specs.training_rows.eq(9968).all())
    combined=[];comparison=[];aggregate_metrics=[]
    for prefix,expected,nmodels in [('ma',272160,4),('rf',68040,1)]:
        result=read(prefix+'_forecast_results_v4',PROC);actual_metrics=read(prefix+'_forecast_metrics_v4',PROC)
        check(prefix+' 예측행/모델/기준일 수',len(result)==expected and result.model.nunique()==nmodels and result.origin_date.nunique()==360)
        check(prefix+' 중복 없음',not result.duplicated(['business_id','product_id','model','origin_date','forecast_date']).any())
        check(prefix+' 미래 7일 범위',((pd.to_datetime(result.forecast_date)-pd.to_datetime(result.origin_date)).dt.days==result.horizon_day).all() and result.horizon_day.between(1,7).all())
        check(prefix+' 유한 비음수 예측',np.isfinite(result.predicted_kg).all() and result.predicted_kg.ge(0).all())
        actual_lookup=daily.set_index(['date','business_id','product_id']).demand_kg.to_dict()
        expected_actual=[actual_lookup[(r.forecast_date,r.business_id,r.product_id)] for r in result[['forecast_date','business_id','product_id']].itertuples(index=False)]
        check(prefix+' 실제값 원 일별수요와 일치',np.allclose(result.actual_kg,expected_actual,rtol=0,atol=1e-9))
        # 저장 지표를 그대로 신뢰하지 않고 같은 예측 행에서 다시 계산한 뒤 허용 오차 내 일치를 확인한다.
        computed=metrics(result,['business_id','product_id','product_name','model']);cols=['MAE','RMSE','MAE_7days','Bias'];joined=computed.merge(actual_metrics,on=['business_id','product_id','product_name','model'],suffixes=('_recomputed','_saved'),validate='one_to_one')
        check(prefix+' 평가 지표 독립 재계산',all(np.allclose(joined[c+'_recomputed'],joined[c+'_saved'],rtol=0,atol=1e-7) for c in cols))
        combined.append(computed)
        # 원래 9개 사업자/사료로 합산 후 V3와 동일한 예측 대상/기준일에서 평가한다.
        keys=['business_id','old_product_id','model','origin_date','forecast_date','horizon_day']
        # 먼저 세 단계 실제량·예측량을 합친 뒤 오차를 계산한다. 단계별 절대오차 평균과 합산 후 절대오차는 일반적으로 같지 않다.
        summed=result.assign(old_product_id=result.product_id.map(mapping.old_product_id)).groupby(keys,as_index=False)[['actual_kg','predicted_kg']].sum()
        v4m=metrics(summed,['business_id','old_product_id','model']);v4m['version']='V4_AGGREGATED';aggregate_metrics.append(v4m)
        oldresult=read(prefix+'_forecast_results_v3',ROOT/'data/processed').rename(columns={'product_id':'old_product_id'})
        same=oldresult.merge(summed,on=keys,suffixes=('_v3','_v4'),validate='one_to_one')
        check(prefix+' V3 동일 평가 조건/실제값',len(same)==len(oldresult)==len(summed) and np.allclose(same.actual_kg_v3,same.actual_kg_v4,rtol=0,atol=1e-8))
        v3m=metrics(oldresult,['business_id','old_product_id','model']);v3m['version']='V3';aggregate_metrics.append(v3m)
        comp=v3m.drop(columns='version').merge(v4m.drop(columns='version'),on=['business_id','old_product_id','model'],suffixes=('_v3','_v4'),validate='one_to_one')
        for c in cols:comp[c+'_difference']=comp[c+'_v4']-comp[c+'_v3']
        comparison.append(comp)
    allmetrics=pd.concat(combined,ignore_index=True);save(allmetrics.groupby('model',as_index=False)[['MAE','RMSE','MAE_7days','Bias']].mean(),REPORT/'ai_model_performance.csv','%.8f')
    save(pd.concat(comparison,ignore_index=True),REPORT/'v3_v4_ai_same_feed_comparison.csv','%.8f')
    ag=pd.concat(aggregate_metrics,ignore_index=True);save(ag,PROC/'aggregated_forecast_metrics_v4.csv','%.8f');save(ag.groupby(['version','model'],as_index=False)[['MAE','RMSE','MAE_7days','Bias']].mean(),REPORT/'ai_same_feed_summary.csv','%.8f')
    importance=read('rf_feature_importance_v4',PROC)
    check('변수 중요도 27×12/모델별 합 1',len(importance)==324 and importance.groupby('product_id').importance.sum().sub(1).abs().lt(1e-8).all())
    save(importance.groupby('feature',as_index=False).importance.mean().sort_values('importance',ascending=False),REPORT/'rf_feature_importance_summary.csv','%.10f')
    # 원 코드와 동일한 특징 생성기를 AST로 추출하여 평가 기준일 이력 범위만 사용하는지 대조한다.
    import ast
    script=(ROOT/'analysis_v4/15_random_forest_forecast.py').read_text(encoding='utf-8');tree=ast.parse(script);func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='make_features')
    # 이 역사적 검증기는 AST에서 특징 함수만 추출해 정의한 뒤 호출한다. 파일 전체 실행은 피하지만 실제 함수 호출이므로 이번 주석 보존 검증과는 다르다.
    ns={'np':np};exec(compile(ast.Module(body=[func],type_ignores=[]),'<features>','exec'),ns)
    check('RF 특징 함수는 과거 이력/대상 요일/예측일차만 사용',set(ns['make_features'](list(range(1,101)),pd.Timestamp('2025-11-21'),1))==set(expected_features.split('|')) and 'actual_values[:eval_i]' in script and 'train_values[i + h]' in script)
    # 각 모델/기준일에서 MA7은 그 기준일까지의 실제 이력만으로 계산한 값과 일치해야 한다.
    ma=read('ma_forecast_results_v4',PROC);daily_dt=daily.assign(date=pd.to_datetime(daily.date))
    audit=[]
    for p,g in daily_dt.groupby('product_id'):
        series=g.set_index('date').demand_kg.sort_index();subset=ma[(ma.product_id==p)&(ma.model=='MA7')&(ma.horizon_day==1)]
        # 각 기준일까지의 실제 이력 마지막 7일 평균과 저장 MA7 예측을 대조한다. 예측 대상 기간의 실제값을 평균 입력으로 사용하지 않는다.
        errors=[abs(float(r.predicted_kg)-series.loc[:pd.Timestamp(r.origin_date)].tail(7).mean()) for r in subset.itertuples()]
        audit.append(max(errors))
    check('MA7 전 기준일 과거 이력 독립 대조',max(audit)<1e-8)
    # 바이트 해시 기반 과거 보존 기록은 주석 추가에도 달라진다. 이번에는 과거 기준을 갱신하지 않고 실행 코드 동일성을 별도 AST·토큰 검사로 확인한다.
    check('원본 및 기존 분석 결과 보존',protected()==json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8')))
    checks_df=pd.DataFrame(checks);save(checks_df,REPORT/'ai_validation_checks.csv');fail=checks_df[checks_df.status=='FAIL']
    summary=dict(status='PASS' if fail.empty else 'FAIL',checks=len(checks_df),failed=len(fail),rf_models=len(specs),features=expected_features.split('|'),ma_rows=272160,rf_rows=68040,scope='제공 지침의 36단계 범위: 기존 04~15 분석 사본 및 Random Forest까지. 37단계 이후 미수행')
    (REPORT/'ai_validation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
    if not fail.empty:print(fail.to_string(index=False));raise RuntimeError('AI 검증 실패: ZIP 생성 금지')

if __name__=='__main__':main()
