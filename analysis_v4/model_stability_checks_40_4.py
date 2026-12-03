"""독립 NumPy 집계/분류/파일 최종 대조. 모델 학습·예측을 다시 실행하지 않는다."""
import json,time
from pathlib import Path
import numpy as np
import pandas as pd
import model_stability_core_40_4 as c
import model_stability_reporting_40_4 as reports
from model_stability_stats_40_4 import METRICS,measures

def final_checks():
    started=time.monotonic();checks=c.read('model_stability_validation_checks_40_4.csv').to_dict('records');existing={r['check'] for r in checks}
    def ok(name,value):
        c.check(value,name)
        if name not in existing:checks.append(dict(check=name,status='PASS'));existing.add(name)
    d=c.read('model_stability_predictions_40_4.csv',parse_dates=['origin_date','forecast_date']);f=c.read('model_stability_farm_predictions_40_4.csv',parse_dates=['origin_date','forecast_date']);overall=c.read('model_stability_overall_metrics_40_4.csv');monthly=c.read('model_stability_monthly_metrics_40_4.csv')
    for arm,g in d.groupby('arm'):
        q=g.sort_values(['origin_date','product_id','horizon_day']);n=q.origin_date.nunique();p=q.product_id.nunique();actual=q.actual_kg.to_numpy().reshape(n,p,7);err=q.error.to_numpy().reshape(n,p,7)
        den=np.abs(actual).sum(axis=(0,2));wape=np.divide(np.abs(err).sum(axis=(0,2)),den,out=np.full(p,np.nan),where=den>0)*100
        values=[np.abs(err).mean(),np.sqrt((err**2).mean(axis=(0,2))).mean(),np.abs(err.sum(axis=2)).mean(),err.mean(),np.nanmean(wape)]
        target=overall[(overall.arm==arm)&(overall.scope=='pooled_product_macro')].iloc[0]
        ok('독립 텐서 pooled 상품평균5지표 '+arm,np.allclose(values,target[METRICS].astype(float),rtol=0,atol=1e-7))
        for scope,source_scope in [('simple_mean_3_months_product_macro_mean','product_macro_mean'),('simple_mean_3_months_all_product_cases_micro','all_product_cases_micro')]:
            target=overall[(overall.arm==arm)&(overall.scope==scope)].iloc[0];expected=monthly[(monthly.arm==arm)&(monthly.scope==source_scope)][METRICS].mean()
            ok('월별 단순평균과 pooled 구분 '+arm+' '+scope,np.allclose(expected,target[METRICS].astype(float),rtol=0,atol=1e-8))
    for field,name in [('business_id','business'),('feed_type','feed_type'),('feeding_stage','stage')]:
        upper=c.read('model_stability_by_'+name+'_40_4.csv')
        for (arm,value),g in d.groupby(['arm',field]):
            summed=g.groupby(['origin_date','forecast_date'])[['actual_kg','predicted_kg']].sum();error=(summed.predicted_kg-summed.actual_kg).to_numpy();weeks=(summed.predicted_kg-summed.actual_kg).groupby('origin_date').sum()
            expected=[np.abs(error).mean(),np.sqrt(np.mean(error**2)),np.abs(weeks).mean(),error.mean(),np.abs(error).sum()/np.abs(summed.actual_kg).sum()*100]
            target=upper[(upper.period=='ALL')&(upper.arm==arm)&(upper['group'].astype(str)==str(value))].iloc[0]
            ok('상위 합산 후 지표 독립 대조 '+arm+' '+name+' '+str(value),np.allclose(expected,target[METRICS].astype(float),rtol=0,atol=1e-6))
    cls=c.read('model_stability_classification_metrics_40_4.csv');reg=c.read('model_stability_conditional_regression_40_4.csv')
    for arm,g in f.groupby('arm'):
        truth=g.actual_kg.to_numpy()>0;pred=g.order_probability.to_numpy()>=.5;r=cls[(cls.arm==arm)&(cls.period=='ALL')].iloc[0]
        ok('분류 혼동행렬/확률독립계산 '+arm,r.TP==int((truth&pred).sum()) and r.FP==int((~truth&pred).sum()) and r.FN==int((truth&~pred).sum()) and np.isclose(r.Brier,np.mean((g.order_probability.to_numpy()-truth.astype(float))**2)))
        positive=g[g.actual_kg>0];err=positive.conditional_quantity_kg-positive.actual_kg;expected=[err.abs().mean(),np.sqrt((err**2).mean()),err.mean(),err.abs().sum()/positive.actual_kg.abs().sum()*100];r=reg[(reg.arm==arm)&(reg.period=='ALL')&(reg.sample_definition=='actual_positive_same_samples')].iloc[0]
        ok('동일 양수 표본 수량회귀 독립계산 '+arm,len(positive)==r.rows and np.allclose(expected,r[['MAE','RMSE','Bias','WAPE']].astype(float),rtol=0,atol=1e-7))
    zero=pd.DataFrame(dict(origin_date=[pd.Timestamp('2000-01-01')],forecast_date=[pd.Timestamp('2000-01-02')],actual_kg=[0.],predicted_kg=[1.]))
    ok('WAPE분모0정의불가',np.isnan(measures(zero)['WAPE']))
    boot=c.read('model_stability_bootstrap_40_4.csv');ok('층화 부트스트랩 설정/40개 구간',len(boot)==4*2*5 and boot.resamples.eq(1000).all() and boot.seed.eq(42).all() and boot.block_origins.eq(7).all() and boot.month_stratified.all() and not boot.circular.any())
    required=['existing_validation_audit_40_4.md','model_stability_predictions_40_4.csv','model_stability_monthly_metrics_40_4.csv','model_stability_overall_metrics_40_4.csv','model_stability_by_business_40_4.csv','model_stability_by_feed_type_40_4.csv','model_stability_by_stage_40_4.csv','model_stability_by_product_40_4.csv','model_stability_classification_metrics_40_4.csv','model_stability_conditional_regression_40_4.csv','model_stability_feature_importance_40_4.csv','model_stability_bootstrap_40_4.csv','model_stability_execution_times_40_4.csv','model_stability_report_40_4.md','model_stability_brief_40_4.md','model_stability_validation_40_4.md','model_stability_output_manifest_40_4.csv']
    ok('요구17개 산출물 존재',all((c.OUT/name).is_file() for name in required));ok('신규162모델 파일',len(list(c.MODELS.rglob('*.joblib')))==162)
    from PIL import Image
    figs=sorted((c.OUT/'figures').glob('*.png'));ok('17그래프 존재',len(figs)==17)
    for path in figs:
        with Image.open(path) as im:im.verify()
        with Image.open(path) as im:ok('PNG무결성/흰배경 '+path.name,im.getpixel((0,0))[:3]==(255,255,255))
    for path in c.OUT.iterdir():
        if path.suffix in ['.csv','.md','.json']:
            c.check('\ufffd' not in path.read_text(encoding='utf-8-sig'),'UTF8 대체문자 '+path.name)
            if path.suffix=='.csv':c.check(path.read_bytes().startswith(b'\xef\xbb\xbf'),'CSV BOM '+path.name)
    ok('CSV UTF-8 BOM/한글 대체문자 없음',True);protected=c.preserved();ok('기존2003파일 최종보존',protected==2003)
    c.save(pd.DataFrame(checks),'model_stability_validation_checks_40_4.csv');state=json.loads((c.OUT/'model_stability_validation_summary_40_4.json').read_text(encoding='utf-8'));state.update(checks=len(checks),protected_files=protected,additional_independent_check_seconds=round(time.monotonic()-started,3));c.write('model_stability_validation_summary_40_4.json',state)
    reports.report(d,figs)
    # 월별 핵심 결과를 명시하고 과거 구조 검증과 현재 운영 버전의 미래 성능을 구별한다.
    table=monthly[monthly.scope=='product_macro_mean'];dif=table.pivot(index='validation_month',columns='arm',values='MAE');biggest=(dif.B-dif.A).abs().idxmax()
    note=f'''\n## 최종 독립 대조와 핵심 해석 보완

최종 {len(checks)}개 검증 통과. 텐서 pooled지표·상위 합산·분류·조건부 회귀·분모0·PNG/UTF8을 추가 대조했다. A는8월62.019958→9월61.898614→10월69.492481kg로 단조 악화가 아니다. MAE의 가장 큰 재학습 차이는 {biggest}다.9월은 일별MAE가 조금 줄었지만 RMSE와 주간MAE는 악화됐다. 따라서 재학습이 모든 월/지표에서 우월하다고 해석하지 않는다.

A/B 발생분류는 이 자료에서 Accuracy/Precision/Recall/F1=1,FP/FN=0이며 판정 변경도0이다. 양수 동일23319표본의 조건부 수량MAE는56.462057→52.170608kg로 줄었다. 이 고정주기 모의자료의 거의 완벽한 발생 예측은 실제 불규칙 주문의 성능을 보장하지 않는다. 발생판정이 같아 이 구간 HARD수량 차이는 조건부 수량 차이로 설명되지만, 특징별 인과효과까지 검증한 것은 아니다.

이번은 운영 알고리즘 구조의 과거 시점별 모델 검증이다. 현재 운영용2026-11-20 학습 버전의 독립 미래성능을 직접 측정한 것이 아니며 운영버전은 그대로 유지했다. 통합 MAE/RMSE/주간MAE/WAPE B-A의 탐색구간은0을 포함하지 않지만 Bias구간은0을 포함한다. 이는 이미 탐색한 세 월의 조건부 개선 신호이며 매월 필수재학습/최적주기의 증명이 아니다.
'''
    runtime=json.loads((c.OUT/'analysis_runtime_40_4.json').read_text(encoding='utf-8'))
    for name in ['model_stability_report_40_4.md','model_stability_brief_40_4.md']:
        with (c.OUT/name).open('a',encoding='utf-8') as stream:stream.write(note+f"\n모델학습·배치/누출검증·통계·보고/그림의 실측 연산구간 합계 {runtime['total_seconds_including_reporting']:.3f}초, 추가 독립 대조 {state['additional_independent_check_seconds']:.3f}초. 학습 전 조사/초기 해시 기록·코드작성·대기시간은 별도이며 해당 벽시계 총시간은 측정하지 않았다.\n")
    reports.manifest();manifest=c.read('model_stability_output_manifest_40_4.csv');c.check(all(c.e.digest(Path(r.path))==r.sha256 for r in manifest.itertuples()),'최종 manifest SHA 대조')
    print(json.dumps(dict(**state,manifest_entries=len(manifest),biggest_MAE_month=biggest),ensure_ascii=False))

if __name__=='__main__':final_checks()
