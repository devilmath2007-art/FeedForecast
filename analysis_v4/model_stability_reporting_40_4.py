"""40-4 한국어 해석과17개 흰 배경 그래프. 운영 교체 없음."""
from pathlib import Path
import json,time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import model_stability_core_40_4 as c
from model_stability_stats_40_4 import METRICS

def md(d):
    lines=['| '+' | '.join(d.columns)+' |','| '+' | '.join(['---']*len(d.columns))+' |']
    for row in d.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{x:,.6f}' if isinstance(x,float) else str(x) for x in row)+' |')
    return '\n'.join(lines)

def figures(product,only=None):
    plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white'})
    folder=c.OUT/'figures';folder.mkdir(exist_ok=True);paths=[];header='2026년8~10월 | A: 2025-11-20 고정 | B: 월초 재학습 | 모의 실제량으로 과거 검증'
    def finish(fig,name):
        if only is not None and name!=only:plt.close(fig);return
        fig.suptitle(header,fontsize=10);fig.tight_layout();p=folder/name;fig.savefig(p,dpi=140,bbox_inches='tight');plt.close(fig);paths.append(p)
    plan=c.plan();registry=c.read('monthly_model_registry_40_4.csv');monthly=c.read('model_stability_monthly_metrics_40_4.csv');macro=monthly[monthly.scope=='product_macro_mean'];micro=monthly[monthly.scope=='all_product_cases_micro']
    fig,axes=plt.subplots(1,2,figsize=(16,6));ranges=[('A 고정','2025-11-20','2026-08-01','2026-10-31')]+[('B '+r.month,r.training_to,r.month+'-01',str((pd.Timestamp(r.month+'-01')+pd.offsets.MonthEnd()).date())) for r in registry.itertuples()]
    for ax in axes:
        for i,(label,end,first,last) in enumerate(ranges):ax.plot([pd.Timestamp('2021-11-22'),pd.Timestamp(end)],[i,i],lw=8,color='steelblue',label='학습' if i==0 else None);ax.plot([pd.Timestamp(first),pd.Timestamp(last)],[i,i],lw=8,color='orange',label='평가 대상 월' if i==0 else None)
        ax.set(yticks=np.arange(len(ranges)),yticklabels=[r[0] for r in ranges],xlabel='달력 날짜',ylabel='모델/검증 월');ax.legend()
    axes[0].set_title('동일 시작일의 확장 학습 구간');axes[1].set(xlim=(pd.Timestamp('2026-07-01'),pd.Timestamp('2026-11-05')),title='평가 시기 확대 (월 경계 넘는7일 창 제외)');finish(fig,'40_4_01_expanding_windows.png')
    for i,metric in enumerate(METRICS,2):
        d=micro if metric=='WAPE' else macro;matrix=d.pivot(index='validation_month',columns='arm',values=metric);fig,ax=plt.subplots(figsize=(11,6));matrix.plot.bar(ax=ax);ax.axhline(0,color='gray',lw=.5);ax.set(xlabel='평가월',ylabel='%' if metric=='WAPE' else 'kg',title='월별 '+metric+(' (전체 물량 비율)' if metric=='WAPE' else ' (상품 지표 평균)'));ax.legend(['A 고정','B 월별 재학습']);finish(fig,f'40_4_{i:02d}_{metric}.png')
    fig,axes=plt.subplots(1,2,figsize=(15,6))
    for arm,g in product.groupby('arm'):
        for month,x in g.groupby('validation_month'):
            s=x.groupby('origin_date').absolute_error.mean();axes[0].plot(s.index,s,label=arm+' '+month)
    axes[0].set(xlabel='예측 기준일',ylabel='상품 일별 MAE kg',title='시점별 오차 (월간 빈 날짜를 연결하지 않음)');axes[0].legend(ncol=2)
    weekly=product.groupby(['arm','product_id','origin_date']).error.sum().reset_index();axes[1].boxplot([weekly[weekly.arm==arm].error for arm in ['A','B']],tick_labels=['A 고정','B 재학습'],showfliers=False);axes[1].set(xlabel='모형',ylabel='상품7일 누적 부호오차 kg',title='주간 오차 분포 (극단값은 별도 CSV)');finish(fig,'40_4_07_temporal_errors.png')
    for i,name in [(8,'business'),(9,'feed_type'),(10,'stage')]:
        d=c.read('model_stability_by_'+name+'_40_4.csv');d=d[d.period=='ALL'];fig,ax=plt.subplots(figsize=(12,6));d.pivot(index='group',columns='arm',values='MAE').plot.bar(ax=ax);ax.set(xlabel={'business':'사업자','feed_type':'사료 종류','stage':'성장 단계'}[name],ylabel='합산 후 일별 MAE kg',title='상위 수요를 먼저 합산한 재학습 효과');ax.legend(['A 고정','B 재학습']);finish(fig,f'40_4_{i:02d}_{name}.png')
    effects=c.read('model_stability_product_effects_40_4.csv');x=effects[effects.period!='ALL'].copy();x['label']='B'+x.business_id.astype(str)+':'+x.product_code;matrix=x.pivot(index='label',columns='period',values='MAE_change');fig,ax=plt.subplots(figsize=(12,10));lim=max(abs(matrix.min().min()),abs(matrix.max().max()),1e-6);im=ax.imshow(matrix,aspect='auto',cmap='RdBu_r',vmin=-lim,vmax=lim);ax.set(xticks=np.arange(len(matrix.columns)),xticklabels=matrix.columns,yticks=np.arange(len(matrix)),yticklabels=matrix.index,xlabel='검증월',ylabel='사업자:상품',title='상품별 MAE B-A (음수=감소, 양수=증가)');fig.colorbar(im,ax=ax,label='일별 MAE 변화 kg');finish(fig,'40_4_11_product_effects.png')
    cls=c.read('model_stability_classification_metrics_40_4.csv');cls=cls[cls.period=='ALL'].set_index('arm');fig,axes=plt.subplots(1,2,figsize=(13,6));cls[['Accuracy','Precision','Recall','F1','Brier']].T.plot.bar(ax=axes[0]);axes[0].set(xlabel='발생 분류 지표',ylabel='0~1',title='발생 분류 성능 (Brier는 작을수록 좋음)');axes[0].text(.03,.07,'Brier: '+', '.join(f'{arm}={cls.loc[arm,"Brier"]:.6f}' for arm in ['A','B']),transform=axes[0].transAxes)
    cls[['FP','FN']].T.plot.bar(ax=axes[1]);axes[1].set(xlabel='오분류 유형',ylabel='농가·상품·원점·horizon 사례 수',title='고정0.5 기준 오분류',ylim=(0,max(1,float(cls[['FP','FN']].max().max())*1.1)))
    if cls[['FP','FN']].to_numpy().sum()==0:axes[1].text(.5,.5,'A와 B 모두 FP=0, FN=0\n고정 주기 모의 자료의 결과',ha='center',va='center',transform=axes[1].transAxes)
    finish(fig,'40_4_12_classification.png')
    reg=c.read('model_stability_conditional_regression_40_4.csv');reg=reg[(reg.period=='ALL')&(reg.sample_definition=='actual_positive_same_samples')].set_index('arm');fig,ax=plt.subplots(figsize=(11,6));reg[['MAE','RMSE']].T.plot.bar(ax=ax);ax.set(xlabel='조건부 수량 지표 (실제 양수 동일 표본)',ylabel='kg',title='조건부 주문량 회귀 (HARD0 예측과 구분)');finish(fig,'40_4_13_conditional_regression.png')
    imp=c.read('model_stability_feature_importance_40_4.csv');wanted=['target_cycle_position','recent_5_order_mean','consumption_ma7','consumption_ma30','consumption_since_order'];fig,axes=plt.subplots(2,1,figsize=(13,10))
    for ax,component in zip(axes,['classifier','regressor']):
        d=imp[(imp.component==component)&imp.feature.isin(wanted)].copy();d['model']=np.where(d.arm=='A','A 고정','B '+d.validation_month);d.groupby(['model','feature']).importance.mean().unstack('model').plot.bar(ax=ax);ax.set(xlabel='기존 설명변수',ylabel='평균 impurity importance (0~1)',title=component+' 중요도 (인과효과 아님)');ax.tick_params(axis='x',rotation=20)
    finish(fig,'40_4_14_importance.png')
    boot=c.read('model_stability_bootstrap_40_4.csv');d=boot[(boot.period=='ALL')&(boot.scope=='product_macro_equal_weight')];fig,axes=plt.subplots(1,2,figsize=(14,6))
    for ax,subset,unit in [(axes[0],d[d.metric!='WAPE'],'kg'),(axes[1],d[d.metric=='WAPE'],'퍼센트포인트')]:
        y=np.arange(len(subset));ax.hlines(y,subset.CI95_low,subset.CI95_high,color='steelblue',label='95% 탐색 구간');ax.scatter(subset.B_minus_A,y,label='전체 표본 점추정');ax.axvline(0,color='gray');ax.set(yticks=y,yticklabels=subset.metric,xlabel='B-A '+unit,title='월별 층화7일 블록95% 구간 (조건부 탐색)');ax.legend()
    finish(fig,'40_4_15_bootstrap.png')
    fig,axes=plt.subplots(2,1,figsize=(13,10))
    for ax,label,file in [(axes[0],'개선 사례','model_stability_largest_improvements_40_4.csv'),(axes[1],'악화 사례','model_stability_largest_deteriorations_40_4.csv')]:
        r=c.read(file,parse_dates=['origin_date','forecast_date']).iloc[0];g=product[(product.product_id==r.product_id)&(product.origin_date==r.origin_date)];actual=g[g.arm=='A'].sort_values('forecast_date');ax.plot(actual.forecast_date,actual.actual_kg,color='black',marker='x',label='기록된 실제 모의 주문량')
        for arm,dd in g.groupby('arm'):dd=dd.sort_values('forecast_date');ax.plot(dd.forecast_date,dd.predicted_kg,marker='o',label=arm)
        ax.set(xlabel='대상 날짜',ylabel='상품 합산 kg',title=f'{label}: B{r.business_id} {r.product_code_A}, 기준일 {r.origin_date.date()} (사후 선택)');ax.legend()
    finish(fig,'40_4_16_examples.png')
    t=c.read('prediction_execution_times_40_4.csv');fig,axes=plt.subplots(1,2,figsize=(14,6));axes[0].bar(registry.month,registry.training_seconds,label='B54개 학습·저장·재로딩');axes[0].set(xlabel='검증월',ylabel='초',title='월별 재학습 비용');axes[0].legend();sample=t[t.task.str.startswith('same_origin_warm_inference')].copy();sample['arm']=sample.task.str[-1];sample.groupby(['month','arm']).seconds.sum().unstack('arm').plot.bar(ax=axes[1]);axes[1].set(xlabel='검증월 (동일 첫 원점)',ylabel='추론 초 (특징/로딩 제외)',title='동일 농가·horizon 표본의 무학습 warm 추론');finish(fig,'40_4_17_execution.png')
    return paths

def manifest():
    files=[p for p in c.OUT.rglob('*') if p.is_file() and p.name!='model_stability_output_manifest_40_4.csv']+[p for p in c.MODELS.rglob('*') if p.is_file()]+[c.ROOT/'analysis_v4/22_model_stability_validation.py']+list((c.ROOT/'analysis_v4').glob('model_stability_*40_4.py'))
    c.save(pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=c.e.digest(p)) for p in sorted(set(files))]),'model_stability_output_manifest_40_4.csv');return len(set(files))+1

def report(product,figure_paths):
    monthly=c.read('model_stability_monthly_metrics_40_4.csv');overall=c.read('model_stability_overall_metrics_40_4.csv');effects=c.read('model_stability_product_effects_40_4.csv');pooled=effects[effects.period=='ALL'];improved=int(pooled.MAE_change.lt(-1e-8).sum());worse=int(pooled.MAE_change.gt(1e-8).sum());tied=len(pooled)-improved-worse;monthly_effects=effects[effects.period!='ALL'];consistency=monthly_effects.groupby('product_id').MAE_change.agg(lambda s:int(s.lt(-1e-8).sum()));consistent=int(consistency.eq(3).sum());mixed=int(consistency.between(1,2).sum())
    macro=overall[overall.scope=='pooled_product_macro'].set_index('arm');micro=overall[overall.scope=='pooled_all_product_cases_micro'].set_index('arm');month_table=monthly[monthly.scope=='product_macro_mean'][['validation_month','arm']+METRICS];volumes=monthly[monthly.scope=='all_product_cases_micro'][['validation_month','arm','actual_unique_target_kg','actual_evaluation_case_kg','predicted_evaluation_case_kg','evaluation_rows']]
    bootstrap=c.read('model_stability_bootstrap_40_4.csv');boot=bootstrap[(bootstrap.period=='ALL')&(bootstrap.scope=='product_macro_equal_weight')];cls=c.read('model_stability_classification_metrics_40_4.csv');clas=cls[cls.period=='ALL'];reg=c.read('model_stability_conditional_regression_40_4.csv');regall=reg[reg.period=='ALL'];registry=c.read('monthly_model_registry_40_4.csv');times=c.read('model_stability_execution_times_40_4.csv');validation=json.loads((c.OUT/'model_stability_validation_summary_40_4.json').read_text(encoding='utf-8'));runtime=json.loads((c.OUT/'analysis_runtime_40_4.json').read_text(encoding='utf-8'))
    best=pooled.loc[pooled.MAE_change.idxmin()];worst=pooled.loc[pooled.MAE_change.idxmax()];changes=int(clas.changed_AB_cases.iloc[0]);predtime=c.read('prediction_execution_times_40_4.csv');warm=predtime[predtime.task.str.startswith('same_origin_warm_inference')].copy();warm['arm']=warm.task.str[-1];warm_summary=warm.groupby(['month','arm']).agg(seconds=('seconds','sum'),farm_horizon_cases=('farm_horizon_cases','sum')).reset_index()
    delta=macro.loc['B','MAE']-macro.loc['A','MAE'];judgment='감소' if delta<0 else ('증가' if delta>0 else '동일');first=month_table[month_table.arm=='A'].sort_values('validation_month');monotonic=bool(first.MAE.diff().dropna().gt(0).all())
    brief=f'''# 40-4 요약

고정A는2021-11-22~2025-11-20 학습 모델이며 기존 평가 파일을 재사용했다. 월별B는 시작일을 유지하고2026-07-30/08-30/09-29까지 새 학습했다. 운영 모델은 교체하지 않았다. 원점74개, 각7일, 상품{product.product_id.nunique()}개, A/B합계{len(product):,}행이다.

## 월별 상품평균 지표

{md(month_table)}

## 3개월 합친 동일 사례 지표

{md(overall[overall.scope.isin(['pooled_product_macro','pooled_all_product_cases_micro'])][['arm','scope']+METRICS])}

일별 MAE 점추정은 B에서 {judgment}했다. 개선 {improved}상품, 악화 {worse}상품, 동률 {tied}상품이다.3개월 모두 개선 {consistent}상품, 월별 효과가 서로 다른 상품 {mixed}개다. 최대 개선은 B{best.business_id} {best.product_code} {best.MAE_change:.6f}kg, 최대 악화는 B{worst.business_id} {worst.product_code} {worst.MAE_change:.6f}kg다. A의 월별 MAE가3개월 연속 증가했는가: {monotonic}. 이것만으로 장기 드리프트를 확정하지 않는다.

주문 발생 판단 변경 {changes}건. 분류와 수량의 별도 지표는 상세보고/CSV에 있다. 주간 누적 MAE는 A {macro.loc['A','MAE_7days']:.6f}→B {macro.loc['B','MAE_7days']:.6f}kg다.

## 대응 차이95% 탐색 구간 (B-A)

{md(boot[['metric','B_minus_A','CI95_low','CI95_high','includes_zero']])}

월별7일 비원형 이동블록,1000회,seed42로 같은 원점과 전체 상품을 함께 추출했다. 월 경계를 연결하지 않았다. 각 월24~25원점으로 유효 시간 블록이 적고, 이미 탐색한 평가 기간이다.0을 포함하면 우위를 확정하지 않으며, 포함하지 않더라도 실측 운영의 일반적 우위/최적주기를 입증한 것이 아니다.

신규 모델{int(registry.new_models.sum())}개, 이전 단계 동일월 모델 재사용{int(registry.reused_previous_stage_models.sum())}개, 고정54개는 재학습0회다. 월별 학습 합계 {registry.training_seconds.sum():.3f}초, 모델 용량 {runtime['new_model_bytes']/1024/1024:.3f}MiB. 전체 실행 {runtime['total_seconds']:.3f}초(학습+추론/검증/통계, 보고/그림 작성 전까지). 검증 {validation['checks']}개 통과, 기존 {validation['protected_files']}파일 보존.

현재 자료로 매월 재학습이 반드시 필요하거나 최적이라고 결론내리지 않는다. 기존 운영 버전은 유지하고 최신 자료 마감,최근 오차/분류/Bias,신규 사업자·상품·농가,입력 분포와 업무 변경을 모니터링해 재학습 검토한다. 실제 비용 기반 임계값은 정하지 않았다. 분기별 성능은 시험하지 않았으며 제안만 한다.
'''
    text=f'''# FeedForecast V4 40-4 시계열 안정성 및 재학습 효과

## 연구 목적·기존 검증과의 차이

운영 모델 TWO_STAGE_RF_HARD를 바꾸지 않고 월별 확장 학습의 정보를 검증했다. 기존37-2/38은2025-11-20 고정 학습 모델의360원점 시간순 평가다. 기존39-1은 네 시점에서 기준일 포함/제외 정책을 비교했다. 이번에는 세 월의 시작에만 재학습하고 월중24~25개 원점에서 모델을 고정한다. 기존자료를 먼저 조사한 existing_validation_audit_40_4.md와 모델 인벤토리가 근거다. 기존 A상품/농가 결과는 과거 보존 SHA와 역할별 하이퍼파라미터,원본 상품 합계,대표 원점 실제 저장모델 재현을 대조해 재사용했다. 같은 조건의 과거 월별B는 없어서162개를 새 학습했다. 새 모델은 {c.MODELS}, 운영 버전 tsrfh_20261120_20261127T150105_ffd792f4와 완전히 분리했다.

## 학습·평가 설계와 시간 정보

{md(registry)}

학습 시작일2021-11-22를 고정하고 종료일만 확장한다. 실제 모델 메타데이터의 학습 목표 마지막 날짜와 training_to가 일치하며 최초 평가 기준일보다 이전이다. 학습 입력·목표는 모두 제한했다. 최소30일 이력 후 완전한7일 학습 창만 사용한다. 예측 특징은 해당 원점까지의 확정 주문/소비를 사용한다.월중 다음 원점에서 실제 새 관측을 입력에 반영하지만 가중치를 fit하지 않는다. 이 구분 덕분에 A와B 모두 동일 최신 특징을 쓰며 추가 가중치 학습 효과를 비교한다. 자료의 양과 최신성이 함께 늘었으므로 둘의 기여를 분리한 실험은 아니다.

8월 원점7/31~8/24(25개),9월8/31~9/23(24개),10월9/30~10/24(25개)다. 각 창의7개 실제 날짜가 해당 월 안에 있다. 모든 실제값은 기존 모의 CSV의 기록된 확정 주문량이다. 신규 실측 자료가 아니다. A와B의 사업자/상품/원점/대상일/horizon/실제량은 동일하다. 상품 사례{len(product):,}행, 중복된 실제 대상 날짜가 여러 원점/horizon에서 재사용되므로 아래 평가사례 합계와 고유 월 거래량을 구별한다.

{md(volumes)}

## 사전 가설과 결과 해석
'''
    hypotheses=c.plan()['hypotheses']
    observations=[f'재학습 B의 pooled 상품평균 MAE는 {delta:+.6f}kg 차이. 다른 지표와 구간을 함께 본다.',f'A MAE의3개월 연속 증가 여부={monotonic}; 짧은 기간의 안정/악화로 장기성능을 확정하지 않는다.','A도 같은 최근 소비·주문 특징으로 대표 원점의 원본 예측을 재현했다. 특징 제거 실험을 하지 않아 최신 특징 자체의 인과 가치는 분리 측정하지 않았다.',f'개선{improved}/악화{worse}/동률{tied}개로 평균과 개별 효과를 구분했다.',f"주간 MAE B-A={macro.loc['B','MAE_7days']-macro.loc['A','MAE_7days']:+.6f}kg; 일별 MAE와 동시 개선 여부는 표로 확인한다.",'개선 비용과 불확실성은 있지만 실측 업무 손실이 없어 월별 필수 재학습/최적주기를 확정할 수 없다.','월별 고유 실제량 표와 월별 오차를 함께 읽는다. 재학습 이외의 달력/규모/주문 구성 원인을 통제한 인과 실험은 아니다.']
    for i,(h,o) in enumerate(zip(hypotheses,observations),1):text+=f'\n{i}. 변경하지 않은 가설: {h}\n\n확인·해석: {o}\n'
    text+='\n## 실제 분석 요약\n\n'+brief
    text+=f'''
## 집계 정의·월별 안정성·개별 효과

MAE는 kg 절대오차 평균,RMSE는 평균제곱오차의 제곱근,Bias=예측-실제 평균,주간 MAE는 상품·원점의7일 합계 오차 절댓값 평균,WAPE=절대오차합/실제량 절댓값합×100이다. 분모0은NaN이다. product_macro는 각 상품 지표를 계산한 동일 비중 평균이며 micro는 모든 상품 사례를 합친 통계량이다. RMSE/WAPE의 차이를 혼합하지 않는다. 월별 지표 단순 평균과74원점 pooled 지표는 표본수가25/24/25로 달라 구별했다.

{md(overall[['arm','scope']+METRICS])}

사업자/사료/성장 단계는 각 범주에서 actual/predicted를 먼저 날짜·원점별 합산한 후 지표를 계산했다. 상품 MAE 합계가 아니다. 상품간 오차 상쇄가 생길 수 있으므로 개별 상품 표도 본다. model_stability_product_effects_40_4.csv는 월별/통합 변화량과 변화율이며 기준A가0이면 비율은NaN이다. Bias의 변화율은 개선율이 아닌 부호 있는 오차의 이동이다. 연속3개월 모두 개선{consistent}상품, 월별 개선 방향이 혼합된 상품{mixed}개다. 큰오차·개선·악화 사례는 사후 설명용으로 선택했으며 가설/학습조건을 고르거나 튜닝하는 데 쓰지 않았다.

## 분류와 조건부 수량의 분리

{md(clas)}

{md(regall)}

발생 평가는 농가·상품·원점·horizon단위며 Accuracy/Precision/Recall/F1/Brier/FP/FN/실제발생률과 A/B 발생판단 변경을 계산했다. 실제 양수인 동일 표본의 조건부 회귀는 HARD의0출력과 구분한다. 양쪽 분류가 모두 옳은 공통 양수 표본은 추가 조건으로 선택된 쉬운 부분집합일 수 있어 실제양수 전체 지표와 바로 비교하지 않는다. 발생 판단 변경{changes}건이라는 사실과 조건부 수량 변화로 효과를 기술하되 분류/수량을 별도로 교체한 요인 실험이 아니므로 원인 기여를 완전히 분해했다고 주장하지 않는다.

## 변수 중요도·최신 자료 정보

기존 고정 모델과 월별B에서 같은21개 float32 RF-B 변수와0.5를 유지했다. classifier/regressor 각각의 impurity 기반 중요도를 별도로 저장했다. target_cycle_position,recent_5_order_mean,consumption_ma7/ma30,consumption_since_order를 중점 표시했다. 상관된 특징끼리 중요도가 분산될 수 있고, 중요도 변화는 인과효과나 드리프트 검출이 아니다. B의 월별 중요도는 새 학습의 요약이고 A의 동일 중요도 반복은 동일 모델의 재사용 사실이다. 최근 자료 입력 효과를 제거하는 ablation은 하지 않았다.

## 대응 통계·월 경계·독립성 한계

38단계는7일 원형 이동블록/1000회/seed42였다. 이번은 월별 층화 비원형 이동블록으로 월당24~25원점에서7일 블록을 추출하고 같은 인덱스를 A/B 및 전체 사업자·상품에 공동 적용했다. 같은 상품 집합을 독립적으로 재추출하지 않아 동시 상관을 유지했다. 월 말과 다음 월 시작을 이어 하나의 인위적 블록으로 만들지 않았다. 7일 예측 중첩을 일부 보존하지만 월당 유효블록3~4개로 구간이 불안정할 수 있다. 모델 자체의 재학습 불확실성/새 농가·새 지역의 표본 불확실성까지 포함한 것이 아니다. 모든 구간은 고정된 실현모델과 기존에 탐색한 자료에 조건부다.

{md(bootstrap[bootstrap.period=='ALL'][['scope','metric','B_minus_A','CI95_low','CI95_high','includes_zero']])}

0포함이면 우위를 확정하지 않는다. Bias의0미포함은 방향 이동이며 절댓값 개선의 검정이 아니다. 0미포함이라도 이미 모델선택에 쓴 기간과1000회 유한재표본,짧은 세 월 때문에 독립 최종 검증/보편적 운영 우위를 주장하지 않는다. 장기 성능·Data/Concept Drift를 검정한 실험도 아니다.

## 계산 비용·재사용

{md(times)}

동일 첫 원점의 warm 추론(A/B동일농가·horizon,특징/모델로딩 제외):

{md(warm_summary)}

A의 전체 평가 결과를 재사용했으므로 새 전체A 추론시간을 실제 측정한 것처럼 만들지 않았다. 위는 같은 원점/표본에서 직접 측정한 무학습 추론 시간이다. B의 전체 배치 시간은 특징검증/미래삭제·변조/대표A재현을 포함하므로 순수 서비스 응답시간이 아니다. 입출력은1회 공유하고74원점 특징을 캐시했으며 월별상품 모델은1회 로딩,고정A모델은 전체연구에서1회 로딩했다. 중간 원점마다 fit하거나 데이터 전체를 다시 읽지 않았다. 신규162모델 학습시간은 {registry.training_seconds.sum():.3f}초, 저장 용량 {runtime['new_model_bytes']:,}bytes다. 실제 비용자료가 없어 금액 환산하지 않았다.

## 운영 전략·모니터링·ERPModuleV2 교훈

고정 모델 유지: 모델 관리 비용이 작고 최신 특징은 계속 반영하지만 범위를 벗어난 수량/업무 변화에 약할 수 있다. 월별 재학습: 이번 직접 비교 대상이며 새 라벨을 반영하지만 계산·버전관리·검증 비용이 든다. 분기별 검토: 대안으로만 제시하며 그 성능을 측정하지 않았다. 성능 저하 확인 후 재학습: 실제 관측된 오차/분류/Bias와 품질을 함께 확인해야 하며 실측 비용 없는 임계값은 정하지 않는다. 신규 사업자/상품은 대응 모델 부재를 우선 확인하고,농가 추가는 범위·이력·분포 차이를 검토한다. 패턴 변화/계절/입력 품질 변화는 검토 신호지만 곧바로 재학습 필요의 증명은 아니다.

모니터링은 자료 마감/누락/출처,최근 실제값이 확보된 동일horizon 오차,발생분류Precision/Recall/Brier,과소·과대 Bias,상품별 편차,모델버전·학습일·특징 계약,신규 ID를 포함한다. 실제 라벨 확보 전 미래 정확도를 계산하지 않는다. 기존 운영 모델 자동교체·재학습 스케줄러를 구현하지 않았다. ERPModuleV2에서는 모델등록/버전과 학습/추론/평가·수집마감을 구별하고 입력정책·모델부재·모니터링 결과를 명시적으로 전달해야 한다는 설계 교훈만 제시한다. 41단계 모듈화/API는 수행하지 않았다.

## 재고·발주 해석

일별 과소예측은 해당 날짜 부족을,주간 누적오차는 준비 물량을 왜곡할 수 있다. 다만 실제 개선에는 상품별가용성/확정주문중복/공급납기/정책/모델 불확실성이 함께 작용한다. 이번에는 과거 재고와 공급 상태를 완전히 복원하거나40-1~3을 재계산하지 않았다. 따라서 실제 부족·발주비용 개선을 주장하지 않는다. 기존40단계 결과는 바이트까지 보존했다.

## 학습 용어 (이번 사례)

- Backtesting: 기록된2026년8~10월을 당시 기준일에서 예측한 것으로 평가한다.
- Expanding Window Validation: 시작2021-11-22를 유지하고 B종료일을7/30→8/30→9/29로 늘린다.
- Rolling Forecast: 월중 원점만 하루씩 이동하며7일을 예측한다. 모델 재학습과 다르다.
- Fixed Model: A는2025-11-20 학습 가중치를 계속 사용한다. B도 각 월 안에서는 고정이다.
- Model Retraining: B는 월초에 같은 알고리즘을 늘어난 과거 표본으로 새 fit한다.
- Data Drift: 입력 분포 변화. 이번은 중요도·월별량을 설명했을 뿐 분포변화 검정은 하지 않았다.
- Concept Drift: 입력과 타깃 관계 변화. 월별 오차 차이만으로 확인할 수 없다.
- Model Performance Drift: 시간에 따른 예측 성능 변화.3개월 측정값은 있지만 지속적 드리프트 확정은 아니다.
- Paired Comparison: 같은 사업자/상품/원점/대상일/실제량의 A-B 차이를 비교한다.

## 검증·보존·신규 경로

{validation['checks']}개 실행 검증 통과. 기본 날짜/실제량/중복/범위/음수/합계/독립sklearn 재계산,월별 실제학습 상한,미래 주문/소비 변조·삭제,모델 재로딩 및 월중fit 강제금지,고정원본 재현을 포함한다. 기존 {validation['protected_files']}파일 SHA 일치. 전체 새 학습은 검증용162개이고 운영 포인터/모델은 바꾸지 않았다. 데이터/설계/Oracle22CSV/ZIP/39/39-1/40기존코드·결과를 변경하지 않았다. 실제 Oracle 접속·외부 수집·추가 설치·실제 발주 없음.

신규 실행 코드 {c.ROOT/'analysis_v4/22_model_stability_validation.py'}. 검증 모델 {c.MODELS}. 신규 결과 {c.OUT}. 전체 파일 절대경로/용량/SHA256은 {c.OUT/'model_stability_output_manifest_40_4.csv'}다. 실행은 train(월초학습),predict(배치검증),analyze(지표/통계/보고),all(전체,완료모델 재학습안함)로 구분한다. 기존 함수는 호출만 하고 기존 코드는 수정하지 않았다.
'''
    graph_descriptions=[('학습/평가창','달력 날짜와 모델별 학습·평가 기간으로 확장/고정 차이를 확인한다.'),('월별MAE','평가월과 상품평균 절대오차kg를 읽는다.'),('월별RMSE','월별 상품RMSE평균kg로 큰 오차 민감도를 본다.'),('월별주간MAE','상품7일 누적절대오차kg로 준비물량의 차이를 본다.'),('월별Bias','예측-실제kg의 부호를 읽고 과소/과대 방향을 본다.'),('월별WAPE','전체 실제량 분모의 물량 오차%로 월별 규모 차이를 보완한다.'),('시점/오차분포','원점별MAE와 주간 부호오차 분포를 함께 읽는다. 빈 월 경계 연결을 피했다.'),('사업자','합산한 업체 실제/예측에서 MAEkg를 산정했다.'),('사료','기존 사료 종류를 먼저 합산한 MAEkg다.'),('성장단계','단계별 합산 MAEkg이며 단계간 대체재고를 뜻하지 않는다.'),('상품효과','월×상품의 MAE B-A kg 색상. 음수 개선과 양수 악화를 분리한다.'),('발생분류','0~1 분류 지표와FP/FN건수를 읽는다.'),('조건부수량','실제양수 동일 표본에서 수량회귀의 MAE/RMSEkg를 비교한다.'),('중요도','고정/월별 모형의 기존 중요도0~1을 역할별로 읽는다.'),('신뢰구간','B-A 점과95% 탐색구간의0포함 여부를 보되 단위와Bias해석을 구별한다.'),('개선/악화사례','사후 선택한 상품·원점의 같은7일 실제kg와A/B예측을 읽는다.'),('시간','학습초와같은표본 warm추론초를 별도축으로 비교한다.')]
    text+='\n## 그래프별 해설\n'
    for i,(title,description) in enumerate(graph_descriptions,1):
        hypothesis=hypotheses[min(i//3,len(hypotheses)-1)];text+=f'\n### {i}. {title}\n\n목적·축·읽기: {description}\n\n사전 예상: {hypothesis}\n\n실제 결과와 업무 의미: 전체 pooled MAE는 B에서 {judgment},상품 개선{improved}/악화{worse},발생판단 변경{changes}건이며 위 월별/범주별 표와 대응한다. 개별 그래프의 수치는 해당 CSV에 저장했다. 예상과 다른 경우 최근 표본·규모·고정주기·RF분할의 변화가 가능한 원인이지만 원인별 통제 실험은 하지 않았다. 확인된 수치와 이 가설을 구분하며 운영 검토/모니터링에 쓰고 자동 교체·발주 근거로 단정하지 않는다.\n'
    (c.OUT/'model_stability_report_40_4.md').write_text(text,encoding='utf-8');(c.OUT/'model_stability_brief_40_4.md').write_text(brief,encoding='utf-8')
    checks=c.read('model_stability_validation_checks_40_4.csv');(c.OUT/'model_stability_validation_40_4.md').write_text('# 40-4 검증\n\n'+md(checks)+'\n\n'+json.dumps(validation,ensure_ascii=False,indent=2)+'\n\n통계구간은 기존 탐색자료의 조건부 결과이며 실제 드리프트나 운영 효과를 검증한 것이 아니다.\n',encoding='utf-8')
    return dict(improved_products=improved,worsened_products=worse,classification_changed_cases=changes,macro_A=macro.loc['A',METRICS].to_dict(),macro_B=macro.loc['B',METRICS].to_dict())
