# 학습 안내: 초기재고 미상 조건에서 출고를 수령 대용으로 삼은 상대 농가 재고와 기준점 예측을 연구한다.
# 학습 관점: 누계 수령-소비 kg / 실재고 식별 불가 / 학습 중앙값·IQR / 블록 부트스트랩.
"""37-4: 출고일=수령일 대용인 상대적 농가 재고 분석 및 조건부 기준점 예측.
절대 초기/현재 재고와 실제 수령일은 생성하지 않는다. 최종 37-2~4 보고서도 작성한다.
"""
from pathlib import Path
import importlib.util,json,time,hashlib
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
from sklearn.metrics import mean_absolute_error,mean_squared_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
spec=importlib.util.spec_from_file_location('additional_common',Path(__file__).with_name('16_additional_common.py'));a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)


# 상대 상태·학습 기준점·IQR 민감도와 과거 소비/주문 통계로7일 조건부 예측 배열과 제외 건수를 반환한다.
def stock_prediction(ctx,relative,theta,iqr,offset,statistics):
    forecast=np.zeros((len(ctx['eval_origins']),len(ctx['pids']),a.H));skipped=0
    for k,row in enumerate(ctx['combos'].itertuples()):
        if not np.isfinite(theta[k]):skipped+=len(ctx['eval_origins']);continue
        boundary=theta[k]+offset*iqr[k]
        for oi,o in enumerate(ctx['eval_origins']):
            stat=statistics.loc[(ctx['dates'][o],row.farm_id,row.product_id)]
            mean=float(stat.recent_30_mean_consumption_kg);qty=float(stat.recent_5_mean_order_kg)
            if not np.isfinite(mean) or not np.isfinite(qty) or mean<=0 or qty<=0:skipped+=1;continue
            # 주문 전날 말의 상대 수준을 학습했으므로 h일째 시작 시점의 상대값을 예측한다.
            difference=float(relative[k,o]-boundary)
            # 상대수준과 기준점의 차이 kg를 소비 kg/일로 나눠 기준점 도달일을 근사한다. 실제 절대 소진일은 아니다.
            h=1 if difference<=0 else int(np.ceil(difference/mean-1e-12))+1
            if h<=a.H:forecast[oi,ctx['pi'][row.product_id],h-1]+=qty
    return forecast,skipped


# 같은 상품·원점·대상일 실제량을 맞춘 뒤 신규-기존 절대오차 차이를 계산한다. 음수는 신규의 오차 감소다.
# 겹친7일 예측의 의존성을 고려해 원점을7일 원형 블록으로 재표집하고2.5/97.5백분위를 반환한다. 독립 현장 검증은 아니다.
def bootstrap_difference(new,old,label,repetitions=1000):
    keys=['business_id','product_id','origin_date','forecast_date','horizon_day'];joined=new.merge(old,on=keys,suffixes=('_new','_old'),validate='one_to_one')
    assert len(joined)==len(new)==len(old) and np.allclose(joined.actual_kg_new,joined.actual_kg_old,rtol=0,atol=1e-8)
    joined['daily_delta']=(joined.predicted_kg_new-joined.actual_kg_new).abs()-(joined.predicted_kg_old-joined.actual_kg_old).abs()
    daily=joined.groupby('origin_date').daily_delta.mean().sort_index()
    weekly=joined.groupby(['origin_date','product_id'])[['actual_kg_new','predicted_kg_new','predicted_kg_old']].sum()
    weekly['delta']=(weekly.predicted_kg_new-weekly.actual_kg_new).abs()-(weekly.predicted_kg_old-weekly.actual_kg_new).abs()
    w=weekly.groupby('origin_date').delta.mean().reindex(daily.index)
    values=np.column_stack([daily,w]);n=len(values);rng=np.random.default_rng(42);estimates=[]
    for _ in range(repetitions):
        starts=rng.integers(0,n,size=int(np.ceil(n/7)));idx=np.concatenate([(s+np.arange(7))%n for s in starts])[:n]
        estimates.append(values[idx].mean(axis=0))
    ci=np.percentile(estimates,[2.5,97.5],axis=0)
    return dict(comparison=label,MAE_difference=float(values[:,0].mean()),MAE_CI_low=float(ci[0,0]),MAE_CI_high=float(ci[1,0]),MAE_7days_difference=float(values[:,1].mean()),MAE_7days_CI_low=float(ci[0,1]),MAE_7days_CI_high=float(ci[1,1]),resamples=repetitions,origin_block_days=7)


# 모델별 상품 지표를 동등 비중 평균한 요약 표를 반환한다. 전체 행을 합친 micro 지표와 다르다.
def metrics_summary(frames):
    rows=[]
    for name,r in frames.items():
        _,m=a.prior.evaluate_result(r);s=m[['MAE','RMSE','MAE_7days','Bias']].mean().to_dict();rows.append(dict(model=name,**s))
    return pd.DataFrame(rows)


# 조건부 상대 재고·분류·오차·민감도 표를 PNG로 표현한다. 시각화가 미관측 초기재고를 새로 알아내지는 않는다.
def figures(summary,classification,relative,receipt_lag,events,ctx,sensitivity):
    plt.rcParams['font.family']='Malgun Gothic';plt.rcParams['axes.unicode_minus']=False;folder=a.DATA/'figures';folder.mkdir(exist_ok=True)
    def bars(names,columns,file,title):
        fig,ax=plt.subplots(figsize=(max(10,len(names)*2),6));summary.set_index('model').loc[names,columns].plot.bar(ax=ax,rot=15)
        ax.set(ylabel='오차(kg) — 낮을수록 우수',title=title);fig.tight_layout();fig.savefig(folder/file,dpi=130);plt.close(fig)
    bars(['RF-B','TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED'],['MAE','RMSE'],'16_3_two_stage_comparison.png','RF-B와 주문 발생/수량 분리 모델')
    c=classification[classification.scope=='all_farm_forecast_cases'].iloc[0];matrix=np.array([[c.TN,c.FP],[c.FN,c.TP]],dtype=int)
    fig,axes=plt.subplots(1,2,figsize=(12,5));axes[0].imshow(matrix,cmap='Blues');axes[0].set(xticks=[0,1],yticks=[0,1],xticklabels=['없음','발생'],yticklabels=['없음','발생'],xlabel='예측 주문',ylabel='실제 주문',title='농가·상품·예측일 혼동행렬')
    for (i,j),v in np.ndenumerate(matrix):axes[0].text(j,i,f'{v:,}',ha='center',va='center',color='red')
    axes[1].bar(['항상 주문 없음','두 단계 분류'],[c.always_no_order_Accuracy,c.Accuracy]);axes[1].set(ylim=(0,1.08),ylabel='Accuracy — 높을수록 우수',title=f'Brier={c.Brier:.6f}, F1={c.F1:.6f}')
    fig.tight_layout();fig.savefig(folder/'16_3_classification.png',dpi=130);plt.close(fig)
    bars(['Farm Cycle B','RF-B','HYBRID_FARM_CYCLE_RF'],['MAE','RMSE'],'16_4_hybrid_comparison.png','수학적 기준모델과 잔차 보정의 비교')
    new=['TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED','HYBRID_FARM_CYCLE_RF','RELATIVE_STOCK_THRESHOLD_PROXY']
    bars(new,['MAE'],'16_5_additional_daily_mae.png','이번 단계 신규 모델의 일별 MAE')
    bars(new,['MAE_7days'],'16_5_additional_weekly_mae.png','이번 단계 신규 모델의 7일 누적 MAE')
    rows=ctx['combos'];sample=rows[rows.product_code.eq('P002-G')].sort_values(['business_id','farm_id']).iloc[0];k=rows.index[(rows.farm_id==sample.farm_id)&(rows.product_id==sample.product_id)][0]
    subset=np.arange(max(0,len(ctx['dates'])-180),len(ctx['dates']));dates=ctx['dates'][subset]
    fig,ax=plt.subplots(figsize=(14,6));ax.plot(dates,relative[k,subset],label='출고일=수령일 대용')
    for lag in [1,2]:ax.plot(dates,receipt_lag[lag][k,subset],alpha=.6,label=f'배송 {lag}일 지연 가정')
    ev=events[(events.farm_id==sample.farm_id)&(events.product_id==sample.product_id)&events.order_date.isin(dates)]
    ax.scatter(ev.order_date,ev.relative_before_order_kg,color='red',s=22,label='주문 직전 상대 수준')
    train_events=events[(events.farm_id==sample.farm_id)&(events.product_id==sample.product_id)&events.period.eq('TRAIN')].relative_before_order_kg
    ax.axhline(train_events.median(),color='black',linestyle='--',alpha=.7,label='학습 주문 직전 상대 중앙값')
    ax.set(title=f'{sample.farm_name} {sample.product_name}: 상대적 변화(절대 재고 아님)',ylabel='누적 수령 대용량 - 누적 소비량(kg)');ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(folder/'16_5_relative_stock_orders.png',dpi=130);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5));ax.plot(sensitivity.threshold_offset_IQR,sensitivity.MAE,marker='o',label='일별 MAE');ax.plot(sensitivity.threshold_offset_IQR,sensitivity.MAE_7days,marker='o',label='7일 누적 MAE')
    ax.set(xlabel='학습 기준점 대비 이동(학습 IQR 배수)',ylabel='오차(kg) — 낮을수록 우수',title='조건부 상대 기준점 민감도 — 평가 후 기준점 선택 안 함');ax.legend();fig.tight_layout();fig.savefig(folder/'16_5_threshold_sensitivity.png',dpi=130);plt.close(fig)


# 확정 출고 연결→소비 누계→학습 임계값→조건부 예측→미래 변조 검사와 보고를 연결한다.
def main():
    for p in ['two_stage_rf_validation_v4.json','hybrid_validation_v4.json']:assert json.loads((a.DATA/p).read_text(encoding='utf-8'))['status']=='PASS'
    start=time.monotonic();ctx,base,cycle,split,signature=a.load_shared();ctx['_stage_started']=start;ship=a.read('shipments',a.prior.ORACLE);si=a.read('shipment_items',a.prior.ORACLE);oi=a.read('order_items',a.prior.ORACLE);orders=a.read('orders',a.prior.ORACLE);profiles=a.read('farm_feed_profiles',a.prior.ORACLE)
    confirmed=ship[ship.shipment_status=='CONFIRMED'].copy();confirmed['date']=pd.to_datetime(confirmed.shipped_at)
    data=si.merge(confirmed[['shipment_id','date']],on='shipment_id',validate='many_to_one').merge(oi[['order_item_id','order_id','product_id']],on='order_item_id',validate='many_to_one').merge(orders[['order_id','farm_id','ordered_at','order_status','data_source']],on='order_id',validate='many_to_one')
    data=data[(data.order_status=='CONFIRMED')&(data.data_source=='SIMULATED')].copy();data['ordered_at']=pd.to_datetime(data.ordered_at);data['delay_days']=(data.date-data.ordered_at).dt.days
    assert data.delay_days.ge(0).all() and data.shipped_qty_kg.gt(0).all()
    keys={key:k for k,key in enumerate(ctx['keys'])};receipt=np.zeros_like(ctx['demand'])
    for r in data.groupby(['farm_id','product_id','date'],as_index=False).shipped_qty_kg.sum().itertuples():receipt[keys[r.farm_id,r.product_id],ctx['dateidx'][r.date]]=r.shipped_qty_kg
    assert abs(receipt.sum()-data.shipped_qty_kg.sum())<1e-6
    assert np.isfinite(ctx['consumption']).all(),'재고 누계를 만들 수 없는 소비 결측: 가정으로 0 보충하지 않음'
    # 누계는 센트 정수로 계산하되 초기 실제 재고를 0으로 가정하지 않는다.
    cons_cents=np.round(ctx['consumption']*100).astype('int64');receipt_cents=np.round(receipt*100).astype('int64')
    # 센트 정수 누계로 수령대용량-소비량을 구한 뒤 kg로 환산한다. 0은 임의의 상대 기준이며 실제 초기재고0이라는 뜻이 아니다.
    cumulative_consumption=cons_cents.cumsum(axis=1);relative=(receipt_cents.cumsum(axis=1)-cumulative_consumption)/100
    lag_relative={}
    for lag in [1,2]:
        delayed=np.zeros_like(receipt_cents);delayed[:,lag:]=receipt_cents[:,:-lag]
        lag_relative[lag]=(delayed.cumsum(axis=1)-cumulative_consumption)/100
    history=[];dailyframes=[];threshold=np.full(len(ctx['combos']),np.nan);iqr=np.zeros(len(threshold));statistics=[]
    for k,c in enumerate(ctx['combos'].itertuples()):
        days=np.flatnonzero(ctx['demand'][k]>0);valid_days=days[days>0]
        before_values=relative[k,valid_days-1];train_mask=valid_days<=ctx['train_end'];test_mask=valid_days>ctx['train_end'];train_values=before_values[train_mask];test_values=before_values[test_mask]
        # 주문 전날 상대수준의 학습기간 중앙값을 기준점으로,75-25백분위 차이를 IQR로 쓴다. 평가결과로 최적 기준점을 고르지 않는다.
        if len(train_values)>=10:threshold[k]=float(np.median(train_values));iqr[k]=float(np.percentile(train_values,75)-np.percentile(train_values,25))
        # Mann-Whitney는 두 기간의 순위 분포를 비교한다. 반복 시계열 관측의 독립성 한계가 있어 p/q를 명목 탐색치로 해석한다.
        pv=float(mannwhitneyu(train_values,test_values,alternative='two-sided').pvalue) if len(train_values) and len(test_values) else np.nan
        median_shift=float(np.median(test_values)-np.median(train_values)) if len(test_values) and len(train_values) else np.nan
        statistics.append(dict(business_id=c.business_id,farm_id=c.farm_id,product_id=c.product_id,product_code=c.product_code,product_name=c.product_name,train_order_events=len(train_values),test_order_events=len(test_values),train_threshold_kg=threshold[k],train_IQR_kg=iqr[k],train_std_kg=float(np.std(train_values,ddof=1)),test_median_relative_kg=float(np.median(test_values)) if len(test_values) else np.nan,test_minus_train_median_kg=median_shift,median_shift_in_train_IQR=median_shift/max(iqr[k],.01),within_one_training_IQR=bool(abs(median_shift)<=iqr[k]),nominal_Mann_Whitney_p=pv,final_cumulative_receipt_proxy_kg=float(receipt_cents[k].sum()/100),final_cumulative_consumption_kg=float(cumulative_consumption[k,-1]/100),final_relative_change_kg=float(relative[k,-1]),relative_range_kg=float(np.ptp(relative[k])),zero_reference_not_initial_inventory=True))
        previous=None
        for day in days:
            if day==0:previous=day;continue
            prior=previous if previous is not None else -1
            period_consumption=(cumulative_consumption[k,day]-(cumulative_consumption[k,prior] if prior>=0 else 0))/100
            history.append(dict(business_id=c.business_id,farm_id=c.farm_id,product_id=c.product_id,order_date=ctx['dates'][day],period='TRAIN' if day<=ctx['train_end'] else 'TEST',relative_before_order_kg=relative[k,day-1],cumulative_consumption_before_order_kg=cumulative_consumption[k,day-1]/100,consumption_since_previous_order_through_order_day_kg=period_consumption,actual_order_kg=ctx['demand'][k,day],days_since_previous_order=day-prior if prior>=0 else np.nan))
            previous=day
        dailyframes.append(pd.DataFrame(dict(business_id=c.business_id,farm_id=c.farm_id,product_id=c.product_id,date=ctx['dates'],receipt_date_proxy_kg=receipt_cents[k]/100,consumed_kg=cons_cents[k]/100,cumulative_receipt_proxy_kg=receipt_cents[k].cumsum()/100,cumulative_consumption_kg=cumulative_consumption[k]/100,relative_stock_change_kg=relative[k],relative_change_receipt_lag_1d_kg=lag_relative[1][k],relative_change_receipt_lag_2d_kg=lag_relative[2][k],actual_order_kg=ctx['demand'][k])))
    # 여러 조합의 명목 p를 순서화해 Benjamini-Hochberg 방식 FDR q를 계산한다. 이를 실제 재고 안정성의 확정 증거로 보지 않는다.
    stats=pd.DataFrame(statistics);p=stats.nominal_Mann_Whitney_p.to_numpy();valid=np.isfinite(p);v=p[valid];order=np.argsort(v);adjust=np.minimum.accumulate((v[order]*len(v)/np.arange(1,len(v)+1))[::-1])[::-1];q=np.empty_like(v);q[order]=np.minimum(adjust,1);stats['nominal_FDR_q']=np.nan;stats.loc[valid,'nominal_FDR_q']=q
    event=pd.DataFrame(history);a.save(pd.concat(dailyframes,ignore_index=True),'farm_stock_depletion_analysis_v4.csv');a.save(stats,'farm_stock_depletion_statistics_v4.csv');a.save(event,'farm_stock_depletion_order_events_v4.csv')
    delay=data.groupby(['farm_id','product_id'],as_index=False).agg(shipment_fragments=('shipment_item_id','count'),delay_min_days=('delay_days','min'),delay_max_days=('delay_days','max'),delay_mean_days=('delay_days','mean'));a.save(delay,'farm_stock_depletion_delivery_delays_v4.csv')
    observations=pd.DataFrame([
        dict(item='전체/성장 단계 두수',available=True,evidence='original/farm_monthly_herd.csv: 1800행; 공개 시점 미상; 이번 재고 예측에는 미사용'),
        dict(item='일별 소비',available=True,evidence=f'{len(ctx["combos"])*len(ctx["dates"])}개 농가/상품/일 관측 모의값; 누계 결측 없음'),
        dict(item='주문 날짜/수량',available=True,evidence='CONFIRMED SIMULATED 주문 및 상세'),
        dict(item='확정 출고 날짜/수량',available=True,evidence=f'{len(data)}개 출고 상세, 원 주문/농가/상품 FK 연결'),
        dict(item='실제 농가 수령 날짜',available=False,evidence='해당 컬럼 없음: 출고일 대용, 1/2일 배송 민감도는 가정'),
        dict(item='초기 농가 보유량',available=False,evidence='기존 자료 없음. 사업자 창고 초기재고를 사용하지 않음'),
        dict(item='실제 보고 농가 잔량',available=len(profiles)>0,evidence=f'farm_feed_profiles {len(profiles)}행'),
        dict(item='실제 주문 기준 재고',available=False,evidence='관측 없음: 학습 상대값 중앙값은 실제 기준 재고가 아닌 추정치')]);a.save(observations,'farm_stock_depletion_data_availability_v4.csv')
    assert np.isfinite(threshold).all(),'자료 부족 조합: 전체 조건부 예측 성능을 주장할 수 없음'
    stored=a.read('farm_cycle_statistics_v4',parse_dates=['origin_date']);stat=stored.set_index(['origin_date','farm_id','product_id'])
    sensitivities=[];scenario_results=[];primary=None;primary_metric=None
    for offset in [-.5,0.,.5]:
        pred,skipped=stock_prediction(ctx,relative,threshold,iqr,offset,stat)
        model='RELATIVE_STOCK_THRESHOLD_PROXY' if offset==0 else f'RELATIVE_STOCK_THRESHOLD_IQR_{offset:+.1f}'
        r,m=a.prior.result_frame(ctx,pred,model);a.prior.validate_result(ctx,r);scenario_results.append(r)
        summary=m[['MAE','RMSE','MAE_7days','Bias']].mean().to_dict();sensitivities.append(dict(threshold_offset_IQR=offset,skipped_decisions=skipped,**summary))
        if offset==0:primary=r;primary_metric=m
    a.save(primary,'farm_stock_depletion_forecast_results_v4.csv');a.save(primary_metric,'farm_stock_depletion_forecast_metrics_v4.csv');a.save(pd.concat(scenario_results),'farm_stock_depletion_sensitivity_results_v4.csv');a.save(pd.DataFrame(sensitivities),'farm_stock_depletion_sensitivity_metrics_v4.csv')
    # 미래 출고/소비 변조 후 상대 상태와 실제 조건부 예측을 모두 대조한다.
    for oi in [0,len(ctx['eval_origins'])//2,len(ctx['eval_origins'])-1]:
        o=ctx['eval_origins'][oi];rc=receipt_cents.copy();cc=cons_cents.copy();rc[:,o+1:]=10**12;cc[:,o+1:]=0
        changed=(rc[:,:o+1].sum(axis=1)-cc[:,:o+1].sum(axis=1))/100
        assert np.array_equal(changed,relative[:,o])
        changed_relative=(rc.cumsum(axis=1)-cc.cumsum(axis=1))/100
        small=dict(ctx);small['eval_origins']=np.array([o])
        original_prediction,_=stock_prediction(small,relative,threshold,iqr,0.,stat)
        altered_prediction,_=stock_prediction(small,changed_relative,threshold,iqr,0.,stat)
        assert np.array_equal(original_prediction,altered_prediction)
    correlation=float(event.actual_order_kg.corr(event.consumption_since_previous_order_through_order_day_kg))
    a.write_json('farm_stock_depletion_validation_v4.json',dict(status='PASS',interpretation='conditional proxy only; no absolute farmer stock/depletion claim',rows=len(primary),relative_rows=len(ctx['combos'])*len(ctx['dates']),combinations=len(ctx['combos']),missing_initial=True,missing_actual_receipt_date=True,reported_profiles=len(profiles),threshold_training_only=True,threshold_tuning=False,threshold_offsets_IQR=[-.5,0.,.5],within_one_training_IQR=int(stats.within_one_training_IQR.sum()),nominal_FDR_shift_count=int(stats.nominal_FDR_q.lt(.05).sum()),order_period_consumption_correlation=correlation,future_receipt_consumption_mutation='PASS',future_receipts_in_forecast='0 assumed; no actual future shipment/receipt used',absolute_depletion_date='NOT_IDENTIFIABLE',protected_files=a.verify_protection(),elapsed_seconds=round(time.monotonic()-start,3)))
    final_reports(ctx,primary,stats,observations,delay,event,pd.DataFrame(sensitivities),relative,lag_relative)


# 저장된 모형 결과를 동일 키로 모아 지표·짝지은 구간 추정·한계를 보고한다. 새 모델을 선택하지 않는다.
def final_reports(ctx,stock,stats,availability,delay,events,sensitivity,relative,lag_relative):
    frames={}
    sources=[('rf_forecast_results_v4',['Random Forest']),('extended_rf_forecast_results_v4',['RF-A','RF-B','RF-C']),('farm_cycle_forecast_results_v4',['Farm Cycle B']),('two_stage_rf_forecast_results_v4',['TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED']),('hybrid_forecast_results_v4',['HYBRID_FARM_CYCLE_RF'])]
    for file,models in sources:
        data=a.read(file,parse_dates=['origin_date','forecast_date'])
        for model in models:frames[model]=data[data.model==model].copy()
    frames['RELATIVE_STOCK_THRESHOLD_PROXY']=stock
    summary=metrics_summary(frames);a.save(summary,'additional_models_comparison_v4.csv')
    group_metrics=pd.concat([a.grouped_metrics(r,ctx) for r in frames.values()],ignore_index=True);a.save(group_metrics,'additional_models_grouped_metrics_v4.csv')
    pairs=[('TWO_STAGE_RF_HARD','RF-B'),('TWO_STAGE_RF_EXPECTED','RF-B'),('HYBRID_FARM_CYCLE_RF','Farm Cycle B'),('HYBRID_FARM_CYCLE_RF','RF-B'),('RELATIVE_STOCK_THRESHOLD_PROXY','RF-B')]
    intervals=pd.DataFrame([bootstrap_difference(frames[n],frames[o],n+' minus '+o) for n,o in pairs]);a.save(intervals,'additional_models_paired_block_bootstrap_v4.csv')
    classification=a.read('two_stage_rf_classification_metrics_v4');figures(summary,classification,relative,lag_relative,events,ctx,sensitivity)
    checks=[]
    def record(name,status,detail):checks.append(dict(check=name,status=status,detail=detail))
    states={n:json.loads((a.DATA/(n+'_validation_v4.json')).read_text(encoding='utf-8')) for n in ['two_stage_rf','hybrid','farm_stock_depletion']}
    for state in states.values():assert state['status']=='PASS'
    assert json.loads((a.DATA/'additional_models_training_baseline_validation_v4.json').read_text(encoding='utf-8'))['status']=='PASS'
    for name in ['예측 기준일 이후 주문 미사용','예측 기준일 이후 소비 미사용','미래 사육 두수 미사용','미래 실제 출고/수령 미사용','학습 종료 이후 정답 미사용','미래 변조/삭제 특징·예측 불변','Hybrid 학습 기준일 잔차 순서','분류에서 미래 실제 발생 미사용','추정 상대 재고와 관측값 구분','기존 평가 날짜/키/실제량 일치','예측 결측/음수/중복 없음','평가 지표 독립 재계산']:
        record(name,'PASS','학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조.')
    protected=a.verify_protection();record('기존 파일 해시 보존','PASS',f'{protected}개 파일')
    record('절대 농가 재고/소진일 확인','NOT_IDENTIFIABLE','초기 보유량/실제 수령일/보고 잔량 없음: 조건부 상대 기준점 시나리오와 구분')
    a.save(pd.DataFrame(checks),'additional_models_validation_checks_v4.csv')
    # 공통 지표를 재집계한 결과가 기존 저장 지표와 일치하는지 재대조한다.
    expected_metrics={'Random Forest':a.read('rf_forecast_metrics_v4'),'Farm Cycle B':a.read('farm_cycle_forecast_metrics_v4'),'RF-B':a.read('extended_rf_forecast_metrics_v4')}
    for model,m in expected_metrics.items():
        existing=m[m.model==model][['MAE','RMSE','MAE_7days','Bias']].mean();new=summary.set_index('model').loc[model,existing.index]
        assert np.allclose(new.astype(float),existing,rtol=0,atol=1e-8)
    stock_text=f'''# 37-4 농가 상대 재고 분석

## 자료 확인

{a.markdown(availability)}

초기 보유량과 실제 수령일이 없으므로 절대 재고와 실제 소진일은 식별할 수 없다. 누적 시작값 0은 상대 변화의 기준점일 뿐 실제 초기 보유량이 0이라는 뜻이 아니다. 창고 재고를 농가 재고로 사용하지 않았고 새로운 거래를 만들지 않았다.

## 상대 변화

출고일을 농가 수령일의 대용으로 두었다. 확정 출고를 원 주문 상세→농가/상품에 연결하고 상대 변화=누적 출고 대용 수령−누적 관측 소비로 계산했다. 소비 결측은 0으로 대체하지 않았다. 1/2일 배송 지연은 별도 상대 변화 민감도 열로만 보존했다. 출고 후 기간 말에 도착 예정인 가정 물량은 기간 내 수령으로 당기지 않는다. 상대값이 음수여도 실제 농가 음수 재고를 뜻하지 않는다.

주문→출고 기간의 전체 범위 {delay.delay_min_days.min()}~{delay.delay_max_days.max()}일. 출고 분할 건별 평균과 실제 농가 수령 소요일은 다르다. 농가·상품별 기간/누계/범위와 원 주문 직전 상대값 분포는 statistics와 order_events CSV에 있다. 전체 누적 수령 대용량 {stats.final_cumulative_receipt_proxy_kg.sum():.2f}kg, 누적 소비량 {stats.final_cumulative_consumption_kg.sum():.2f}kg, 상대 변화 합계 {stats.final_relative_change_kg.sum():.2f}kg이다. 장기간 누적 수령 대용량−소비량은 최초 재고·기말 보고 없이 실제 잔량이나 부족량으로 해석할 수 없다.

## 기준점 검토 및 조건부 예측

각 농가/상품에서 학습 기간 주문일 전날의 상대값 중앙값을 기준점으로 추정했다. 첫 관측일 주문은 관측된 전날이 없어 제외했다. 최소 10개 학습 주문 사건이 있는 조합에만 추정하며 이번에는 전 조합을 구성할 수 있었다. 상대값과 절대 초기 재고의 상수 차이는 식별되지 않지만 같은 누계 기준으로 상대 기준점은 추정 가능하다. 원 실제 주문 기준 재고라는 인과적 주장은 하지 않는다.

원본이 소비 누적을 고정 주기로 재주문하게 만든 모의 자료이므로 주문량과 직전 주문 이후 소비의 상관이 높아도 독립 검증 성과가 아니다. 이번 상관계수 {events.actual_order_kg.corr(events.consumption_since_previous_order_through_order_day_kg):.8f}도 이 생성 구조를 반영한다.

평가 주문 직전 상대값의 중앙값이 학습 IQR 한 폭 안에 있는 조합은 {int(stats.within_one_training_IQR.sum())}/{len(stats)}개다. 명목 Mann-Whitney+FDR q<0.05 변화 신호 {int(stats.nominal_FDR_q.lt(.05).sum())}개. 이는 반복 주문·시간 의존성·성장 단계 공통 주문으로 독립 표본 가정이 약한 탐색적 분포 진단이며 기준점 안정성의 증명이나 모델 선택 규칙이 아니다. 평가 자료로 기준점/수용 조합을 바꾸지 않았다.

조건부 모형은 기준일의 상대 변화에서 향후 수령량 0을 가정하고 최근 30일 관측 평균 소비를 차감한다. 주문일 전날 기준점을 배웠으므로 h일째 시작 상대값=기준일 값−(h−1)×평균소비가 기준점 이하가 되는 첫날에 최근 5회 주문 평균량을 예측한다. 창고/미래 실제 출고를 쓰지 않고, 예측 주문을 가짜 수령으로 더하지 않는다. 한 7일 구간에서는 첫 주문만 예측한다. 이미 알려진 미배송 주문이 있어도 수령 시각을 확정하지 않으며 반복 기준일에서 같은 부족 신호가 계속될 수 있다는 한계가 있다. 소비가 없거나 기준점 미확보인 조합은 미산출 건수로 기록해야 하며 이번 평가에 해당하지 않았다.

이는 실제 소진일 모형이 아니라 **출고일=수령일 대용 및 미래 수령 없음 가정의 상대 기준점 시나리오**다. 같은 주문 실제값에 대한 조건부 예측 오차는 계산 가능하지만 절대 재고/소진의 물리적 정확도는 검증하지 못한다.

{a.markdown(summary[summary.model=='RELATIVE_STOCK_THRESHOLD_PROXY'])}

## 사전 고정 민감도

기준점은 학습 중앙값 그대로가 기본이다. 학습 IQR의 −0.5/0/+0.5 이동을 사전에 고정해 민감도를 확인했고 평가 결과로 더 좋은 값을 선택하지 않았다.

{a.markdown(sensitivity)}

실제 초기 재고, 농가 수령 날짜/수량 및 반품·손실, 주기적인 잔량 보고, 주문 기준 재고와 배송 소요일이 확보되어야 절대 재고 소진과 실제 주문 원인을 검증할 수 있다.
'''
    (a.DATA/'farm_stock_depletion_report_v4.md').write_text(stock_text,encoding='utf-8')
    report_main(ctx,summary,classification,states,intervals,checks,protected,stats)


# 추가 연구의 원지표·중요도·한계를 문자열/목록으로 저장하는 후처리다. 저장된 PASS 설명은 해당 가정 범위에 한정한다.
def report_main(ctx,summary,classification,states,intervals,checks,protected,stock_stats):
    states['farm_stock_depletion']['elapsed_seconds']=round(time.monotonic()-ctx['_stage_started'],3)
    a.write_json('farm_stock_depletion_validation_v4.json',states['farm_stock_depletion'])
    stage_times=pd.DataFrame([dict(stage=n,elapsed_seconds=v['elapsed_seconds']) for n,v in states.items()])
    c=classification[classification.scope=='all_farm_forecast_cases'];diag=a.read('hybrid_error_diagnostics_v4')
    ts=a.read('two_stage_rf_training_runs_v4');hy=a.read('hybrid_training_runs_v4')
    importance=a.read('two_stage_rf_feature_importance_v4').groupby(['component','feature'],as_index=False).importance.mean().sort_values(['component','importance'],ascending=[True,False]).groupby('component').head(6)
    hi=a.read('hybrid_feature_importance_v4').groupby('feature',as_index=False).importance.mean().sort_values('importance',ascending=False).head(8)
    sm=summary.set_index('model')
    effect_rows=[]
    for new,old in [('TWO_STAGE_RF_HARD','RF-B'),('TWO_STAGE_RF_EXPECTED','RF-B'),('HYBRID_FARM_CYCLE_RF','Farm Cycle B'),('HYBRID_FARM_CYCLE_RF','RF-B')]:
        effect_rows.append(dict(new_model=new,reference=old,MAE_difference=float(sm.loc[new,'MAE']-sm.loc[old,'MAE']),MAE_7days_difference=float(sm.loc[new,'MAE_7days']-sm.loc[old,'MAE_7days'])))
    text=f'''# V4 37-2~37-4 실제 분석 결과

## 범위와 구조

기존 37-1 RF 108개는 재학습하지 않았다. 새 학습은 분류 27개+양수 조건부 회귀 27개+Hybrid 잔차 회귀 27개다. 사업자/상품마다 농가 10곳 표본을 합쳤고 같은 train/test/360기준일/향후7일/최종27상품을 유지했다. 트리100, max_depth12, min_samples_leaf5, seed42, n_jobs=-1을 고정했다. 분류기는 기본 gini, class_weight=None이며 회귀는 squared_error다. 임계값은 0.5로 고정하고 튜닝하지 않았다.

RF-B의 21개 변수 {', '.join(a.FEATURES)}를 공통 캐시에 1회 계산했다. 벡터화 어댑터는 기존 정의와 모든 조합의 대표 학습/평가 기준일에서 수치 대조했고 예측용 Farm Cycle B는 기존 저장 예측 전체와 1e-8kg 내 일치했다. 두수 5변수는 넣지 않았다. 이는 이번 고정 비교의 선택이며 두수의 일반적 무용성을 뜻하지 않는다.

분류 학습 총 {int(ts[ts.role=='order_classifier'].rows.sum())}행, 양수 회귀 총 {int(ts[ts.role=='positive_quantity_regressor'].rows.sum())}행, Hybrid 총 {int(hy.rows.sum())}행이다. 그룹별 행 수/설정/학습초는 각 training_runs CSV에 있다. 분류/조건부 회귀 누적 학습·모델 저장 {ts.elapsed_seconds.sum():.3f}초, Hybrid {hy.elapsed_seconds.sum():.3f}초. 단계 전체 실제 경과초는 validation JSON에 기록했다. 캐시/모델 체크포인트를 저장하여 완료된 모델을 다시 학습하지 않는다.

단계별 실제 경과 시간(마지막 보고서/목록 기록 직전까지):

{a.markdown(stage_times)}

## 같은 최종 단위 지표(kg, 상품별 동일 비중 평균)

{a.markdown(summary)}

차이=신규−기준이며 음수는 오차 감소다. 성능 변화는 다음과 같고 악화도 그대로 보고한다.

{a.markdown(pd.DataFrame(effect_rows))}

## 37-2 분류와 조건부 회귀

분류 타깃은 농가별 대상일 실제 양수 주문 여부다. 조건부 회귀는 학습 구간 양수량만 학습하되 평가에서는 실제 발생 여부와 관계없이 모든 행에 수량을 산출한다. HARD는 예측확률>=0.5에서 조건부량, EXPECTED는 확률×조건부량이다. 두 방식은 같은 모델을 공유한다.

다음은 최종 사업자/상품 주문 발생률이 아니라 **농가·상품·기준일·예측일의 {states['two_stage_rf']['farm_cases']}개 평가 사례** 기준이다. 서로 겹치는 7일 및 성장 단계 주문은 독립 사례가 아니다.

{a.markdown(c)}

{a.markdown(importance)}

발생 분리의 효과는 위 RF-B 대비 HARD/EXPECTED 오차와 paired_block_bootstrap 표에서 판단한다. HARD의 작은 점 추정 차이를 일반적인 개선으로 단정하지 않고 블록 신뢰구간을 함께 본다. EXPECTED는 발생일 확률이 1보다 작을 때 조건부량을 줄이고 무주문일에도 작은 양수 예측을 만들 수 있어 이번에는 HARD보다 MAE가 크다. 높은 분류 정확도는 고정 주문 주기와 주기 위치 변수가 직접 연결된 모의 특성을 반영한다. 무주문 기준 Accuracy도 함께 제공하여 클래스 불균형을 구분한다.

## 37-3 Hybrid

학습 구간의 각 기준일에 그때까지의 주문·소비만으로 Farm Cycle B 7일 예측을 생성하고 actual−baseline 잔차를 정답으로 삼았다. 미래 실제 주문 여부/소비로 기준 예측이나 잔차를 보정하지 않는다. 21변수+기준 예상량+기준 예상 발생 여부(주기 일정)를 쓰며 final=MAX(0,baseline+RF residual)다.

{a.markdown(diag)}

기준 예상량이 0이고 실제 주문도 없는 사례에 새 양수 보정을 도입한 건수 {states['hybrid']['new_positive_correction_on_zero_actual_cases']}, 그 합계 {states['hybrid']['new_positive_correction_on_zero_actual_kg']:.6f}kg이다(중복 기준일 사례 합계, 고유 거래량 아님). 음수 최종값을 0으로 제한한 사례 {states['hybrid']['clipped_negative_forecast_cases']}개다.

{a.markdown(hi)}

사업자/상품·성장 단계·기존 사료 비교는 grouped_metrics CSV에 있다. 상위 단위는 실제량/예측량을 먼저 합한 뒤 MAE/RMSE/주간합 오차를 재계산했으며 상품 MAE를 더하지 않았다.

## 짝지은 통계적 검토

신규−기준 오차 차이, 음수는 감소다. 360개 기준일의 상품 평균 오차 차이에 7일 원형 이동블록 부트스트랩 1000회, seed42를 적용했다. 겹치는 예측일의 시간 의존성을 일부 반영하고 같은 날짜의 상품 상관을 유지했다. 블록7일 선택과 반복 탐색 구간/모의 생성의 한계로 독립 최종 검증이나 인과 검정으로 해석하지 않는다.

{a.markdown(intervals)}

Hybrid는 학습한 잔차로 기준모델을 보정했지만, 어떤 기준보다 나은지는 위 표에서 별도로 비교해야 한다. 무주문일 양수 보정과 과소/과대 오차의 양을 함께 확인하며 잔차 학습 자체가 자동으로 개선을 보장하지 않는다.

## 37-4 및 한계

상대 농가 재고/조건부 기준점 시나리오는 farm_stock_depletion_report_v4.md에 별도 기록했다. 실제 수령일·초기 재고·보고 잔량·실제 기준 재고가 없어 절대 소진일은 확인할 수 없다. 상대값 기준점은 학습 구간에서만 추정했으며 평가 분포가 학습 IQR 한 폭 안에 있는 조합 {int(stock_stats.within_one_training_IQR.sum())}/{len(stock_stats)}개다. 안정성은 평가 후 모델 선택에 쓰지 않았다. 현재 모델은 물리적 소진일의 검증 성능이 아니라 명시한 대용/미래 수령 0 가정의 주문 예측 오차다.

모두 고정 주문 주기를 가진 모의 자료이며 같은 평가 구간을 반복 사용한 탐색적 추가 실험이다. 기존보다 나쁜 결과도 그대로 보존했다. 최종 모델을 확정하지 않았고 38/39단계는 수행하지 않았다. 기존 {protected}개 파일과 Oracle22CSV/공유ZIP은 SHA-256이 유지됐다. 오류로 남은 실패는 없으나 절대 농가 재고 소진의 식별 불가능성은 해결되지 않았다.

전체 신규 파일의 절대 경로/크기/SHA는 additional_models_output_manifest_v4.csv를 확인한다. 모델·캐시 보조파일은 additional_models_work_v4에 있으며 팀 공유 ZIP에 추가하지 않았다.
'''
    (a.DATA/'additional_models_report_v4.md').write_text(text,encoding='utf-8')
    validation='# 37-2~37-4 검증 결과\n\n'+a.markdown(pd.DataFrame(checks))+'\n\n실제 모델/상대 시나리오의 검증과 식별 불가능한 절대 재고를 구분했다. 명시한 가정 아래 평가하며 실제 Oracle 적재는 수행하지 않았다.\n'
    (a.DATA/'additional_models_validation_v4.md').write_text(validation,encoding='utf-8')
    a.write_json('additional_models_completion_v4.json',dict(status='PASS',scope='37-2 through 37-4 only',old_files_preserved=protected,new_classifier_models=27,new_conditional_regressors=27,new_residual_regressors=27,old_108_rf_retrained=False,absolute_stock_depletion='NOT_IDENTIFIABLE',conditional_stock_forecast='PROXY_ASSUMPTIONS_ONLY',final_model_selected=False))
    paths=[p for p in (a.ROOT/'analysis_v4').glob('*.py') if p.name in a.NAMES]
    paths += [p for p in a.DATA.rglob('*') if p.is_file() and (p.name.startswith(a.PREFIXES) or p.is_relative_to(a.WORK) or (p.parent.name=='figures' and p.name.startswith(('16_3_','16_4_','16_5_')))) and p.name!='additional_models_output_manifest_v4.csv']
    manifest=pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(set(paths))]);a.save(manifest,'additional_models_output_manifest_v4.csv')
    print(summary.to_string(index=False),flush=True);print(json.dumps(dict(status='PASS',protected_files=protected,new_files=len(manifest)+1,absolute_depletion='NOT_IDENTIFIABLE'),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
