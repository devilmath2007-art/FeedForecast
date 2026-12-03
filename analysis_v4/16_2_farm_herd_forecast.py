# 학습 안내: 학습기간 두수·소비로 추정한 성장 단계 계수를 주문 주기와 결합한 Farm Cycle C 연구다.
# 학습 관점: 비음수 선형회귀 / kg/마리/일 / 평가기간 누수 차단.
"""37-1 Farm Cycle C: 학습기간의 과거 두수/소비로만 계수를 추정한다.
16_1 실행 완료 후 실행. 기존 Farm Cycle A/B 및 공유 ZIP은 수정하지 않는다.
"""
from pathlib import Path
import importlib.util
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('extended371',Path(__file__).with_name('16_1_extended_rf_forecast.py'))
ext=importlib.util.module_from_spec(spec);spec.loader.exec_module(ext)
DATA=ext.DATA


# 사료 종류 base별로 학습 종료일까지 알려진 단계 두수 X와 합산 소비 kg/일 y, 제외 관측 기록을 반환한다.
def coefficient_design(ctx,base):
    combos=ctx['combos'];codes=ctx['mapping'].set_index('new_product_id').old_product_code
    x=[];y=[];audit=[]
    for farm in ctx['farms'].farm_id:
        indices=combos.index[(combos.farm_id==farm)&combos.product_id.map(codes).eq(base)].to_numpy()
        assert len(indices)==len(ext.STAGE_COLUMN)
        c=ctx['consumption'][indices,:ctx['train_end']+1]
        heads=ctx['head_values'][farm][:ctx['train_end']+1,1:4]
        known=(heads>=0).all(axis=1)&np.isfinite(c).all(axis=0)
        targets=c.sum(axis=0)
        x.append(heads[known]);y.append(targets[known])
        audit.append(dict(product_code=base,farm_id=int(farm),eligible_days=int(known.sum()),excluded_days=int((~known).sum()),training_last_date=str(ctx['dates'][ctx['train_end']].date()),reason='직전 완료 월 두수 미확보 또는 소비 결측 제외'))
    return np.concatenate(x),np.concatenate(y),audit


# 과거 주기·경과일·단계 두수로 주문일을 잡고 두수×학습계수×평균간격을 kg로 예측해 상품 배열과 미확보 건수를 반환한다.
def forecast_from_bases(ctx,coefficients,origins,bases):
    """주문 일정은 37단계와 동일, 수량은 이전 완료 월 두수×학습계수×평균간격."""
    output=np.zeros((len(origins),len(ctx['pids']),ext.HORIZON));missing=0
    codes=ctx['mapping'].set_index('new_product_id').old_product_code
    for oi,origin in enumerate(origins):
        for k,combo in enumerate(ctx['combos'].itertuples()):
            b=bases[origin][k];mean=float(b[12]);elapsed=float(b[14]);heads=float(b[25])
            if mean<0 or elapsed<0 or heads<0:
                missing+=1;continue
            period=max(1,int(np.floor(mean+.5)));last=int(origin-elapsed);due=last+period
            if due<=origin:due+=((origin-due)//period+1)*period
            quantity=heads*coefficients[codes[combo.product_id],combo.feeding_stage]*mean
            for day in range(due,origin+ext.HORIZON+1,period):output[oi,ctx['pi'][combo.product_id],day-origin-1]+=quantity
    return output,missing


# 이미 계산한 표를 Markdown 문자열로 바꾸는 출력 도우미이며 새 통계 추정은 하지 않는다.
def table(frame):
    lines=['| '+' | '.join(map(str,frame.columns))+' |','| '+' | '.join(['---']*len(frame.columns))+' |']
    for row in frame.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)


# 계수 학습→이용 가능한 두수 연결→주기 예측→기존모델 고정 비교를 연결한다. 평가 소비 변조로 계수 불변성을 확인한다.
def main():
    before=ext.protect()
    ctx=ext.load_data();coefficients={};rows=[];audit=[]
    base_codes=sorted(ctx['mapping'].old_product_code.unique())
    for base in base_codes:
        x,y,a=coefficient_design(ctx,base);assert np.linalg.matrix_rank(x)==3 and np.isfinite(x).all() and np.isfinite(y).all()
        # 두수×계수×간격의 예측식을 유지하기 위해 절편 없는 비음수 회귀를 사용한다.
        # positive=True는 비음수 계수, fit_intercept=False는 두수0에서 소비0인 식을 유지하기 위한 절편 제외다.
        # 최소제곱으로 소비를 근사하며 단위는 kg/마리/일이다. 원본 생성 계수는 이후 참고 비교에만 읽는다.
        model=LinearRegression(positive=True,fit_intercept=False);model.fit(x,y)
        for stage,value in zip(ext.STAGE_COLUMN,model.coef_):
            coefficients[base,stage]=float(value)
            rows.append(dict(product_code=base,feeding_stage=stage,coefficient_kg_per_head_day=float(value),training_rows=len(y),training_from='2021-11-22',training_to=str(ctx['dates'][ctx['train_end']].date()),fit_intercept=False,positive=True,head_information='previous completed original month'))
        audit.extend(a)
        # 평가 기간의 소비를 변조해도 학습 행렬과 정답이 바뀌지 않는지 확인한다.
        mutated=dict(ctx);mutated['consumption']=ctx['consumption'].copy();mutated['consumption'][:,ctx['train_end']+1:]=1e12
        xm,ym,_=coefficient_design(mutated,base);assert np.array_equal(x,xm) and np.array_equal(y,ym)
    # 원 생성 계수는 여기서 참고용으로만 읽고 학습/예측에 대입하지 않는다.
    reference=ext.read(ROOT/'data/original','stage_profiles');reference_columns={'P001':'rice_straw_kg_head_day','P002':'concentrate_kg_head_day','P003':'corn_silage_as_fed_kg_head_day'}
    for row in rows:
        si=list(ext.STAGE_COLUMN).index(row['feeding_stage']);row['reference_generator_mean']=float(reference.iloc[si][reference_columns[row['product_code']]])
        row['difference_from_reference']=row['coefficient_kg_per_head_day']-row['reference_generator_mean']
    ext.save(pd.DataFrame(rows),'farm_herd_coefficients_v4.csv');ext.save(pd.DataFrame(audit),'farm_herd_coefficient_training_audit_v4.csv')
    # 기존 37단계 기준일별 통계를 재사용하고, 새로 계산한 과거 특징과 대표 기준일에서 대조한다.
    origins=ctx['eval_origins'];combos=ctx['combos'];combo_index={(r.farm_id,r.product_id):k for k,r in enumerate(combos.itertuples())}
    stats=ext.read(DATA,'farm_cycle_statistics_v4',parse_dates=['origin_date','last_order_date'])
    assert len(stats)==len(origins)*len(combos) and not stats.duplicated(['origin_date','farm_id','product_id']).any()
    assert (stats.last_order_date<=stats.origin_date).all()
    bases={o:np.zeros((len(combos),len(ext.FEATURES)),dtype=np.float32) for o in origins}
    for r in stats.itertuples():
        o=ctx['dateidx'][r.origin_date];k=combo_index[r.farm_id,r.product_id]
        bases[o][k,12]=r.interval_mean_days;bases[o][k,14]=(r.origin_date-r.last_order_date).days
        bases[o][k,25]=ctx['head_values'][r.farm_id][o,ext.STAGE_COLUMN[r.feeding_stage]]
    predictions,missing=forecast_from_bases(ctx,coefficients,origins,bases)
    probes=[origins[i] for i in [0,len(origins)//2,-1]]
    leakage,maxdiff,mutated_bases=ext.future_probe(ctx,probes)
    for o in probes:
        for k in range(len(combos)):
            assert np.array_equal(bases[o][k,[12,14,25]],mutated_bases[o][k][[12,14,25]])
    changed,_=forecast_from_bases(ctx,coefficients,np.array(probes),mutated_bases)
    assert np.array_equal(changed,predictions[[0,len(origins)//2,-1]])
    result,metrics=ext.result_frame(ctx,predictions,'Farm Cycle C');ext.validate_result(ctx,result)
    ext.save(result,'farm_herd_forecast_results_v4.csv');ext.save(metrics,'farm_herd_forecast_metrics_v4.csv')
    # C 계산은 RF 학습과 독립이다. RF 완료 후에만 최종 고정 비교표를 만든다.
    import time
    state_path=DATA/'extended_rf_validation_v4.json';deadline=time.monotonic()+1200
    if not state_path.exists():print('Farm Cycle C 검증 완료. RF의 고정 1회 학습 완료 후 비교표를 작성합니다.',flush=True)
    # RF 비교용 저장 검증 완료를 제한시간 안에서 기다린다. C 예측 자체는 RF 재학습과 독립적이다.
    while not state_path.exists():
        if time.monotonic()>deadline:raise RuntimeError('RF 검증 결과 대기 초과: RF 실행 상태 확인 필요')
        time.sleep(5)
    state=json.loads(state_path.read_text(encoding='utf-8'));assert state['status']=='PASS'
    oldrf=ext.read(DATA,'rf_forecast_metrics_v4');newrf=ext.read(DATA,'extended_rf_forecast_metrics_v4');oldfc=ext.read(DATA,'farm_cycle_forecast_metrics_v4')
    rf_summary=pd.concat([oldrf,newrf]).groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().reindex(['Random Forest','RF-0','RF-A','RF-B','RF-C'])
    fc_summary=pd.concat([oldfc,metrics]).groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().reindex(['Farm Cycle A','Farm Cycle B','Farm Cycle C'])
    ext.save(rf_summary.reset_index(),'extended_rf_model_comparison_v4.csv');ext.save(fc_summary.reset_index(),'farm_herd_model_comparison_v4.csv')
    ablation=[]
    for previous,current in [('Random Forest','RF-0'),('RF-0','RF-A'),('RF-A','RF-B'),('RF-B','RF-C'),('Farm Cycle B','Farm Cycle C')]:
        source=rf_summary if previous in rf_summary.index else fc_summary
        row=dict(previous_model=previous,new_model=current)
        for metric in source.columns:row[metric+'_difference']=float(source.loc[current,metric]-source.loc[previous,metric])
        ablation.append(row)
    ext.save(pd.DataFrame(ablation),'extended_forecast_ablation_v4.csv')
    importance=ext.read(DATA,'extended_rf_importance_summary_v4');top=importance.sort_values(['model','importance'],ascending=[True,False]).groupby('model').head(7)
    ext.check_protection(before)
    validation=dict(status='PASS',result_rows=len(result),coefficient_rows=len(rows),coefficient_models=len(base_codes),coefficient_training_rows_per_feed=int(rows[0]['training_rows']),coefficient_excluded_farm_feed_days=sum(r['excluded_days'] for r in audit),coefficient_evaluation_mutation='PASS',future_features=leakage,future_prediction_mutation='PASS',max_future_feature_difference=maxdiff,missing_herd_or_cycle_eval_decisions=missing,protected_files=len(before),comparison_scope='37-1 설명변수 확장의 고정 비교만 수행. 38단계/튜닝 미수행.')
    (DATA/'farm_herd_validation_v4.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf-8')
    (DATA/'farm_herd_preservation_v4.json').write_text(json.dumps(dict(status='PASS',files=len(before),sha256=before),ensure_ascii=False,indent=2),encoding='utf-8')
    report=f'''# V4 37-1단계 확장 예측 재검증 — 실제 실행 결과

## 구조와 비교 조건

기존 사업자별 RF, Farm Cycle A/B, 원본/V2/V3/V4 Oracle CSV 및 공유 ZIP을 보존했다. RF 검증은 extended_rf_validation_v4.json, Farm Cycle C 검증은 farm_herd_validation_v4.json으로 제공한다. 기존 파일 {len(before)}개는 SHA-256이 유지됐다. 38단계 이후 작업이나 평가 결과에 맞춘 반복 튜닝을 하지 않았다.

모든 모형은 학습 2021-11-22~2025-11-20, 평가 2025-11-21~2026-11-21, 기준일 360개, 향후 7일, 최종 27개 사업자/상품 단위에서 비교했다. 농가·상품 270개 조합의 실제 주문을 예측한 후 합산한다. RF는 사업자/상품마다 10개 농가의 표본을 결합한 27개 공통 모델을 각 변형에 학습했다. 총 {state['model_fits']}개 모델로, 농가 조합마다 270개 모델을 별도로 반복 학습하지 않는다. 농가 ID는 설명변수에 추가하지 않았다.

100개 트리, max_depth=12, min_samples_leaf=5, random_state=42, n_jobs=-1을 공통 적용했다. 기준일까지 30일 이력을 확보한 학습 기준일은 {state['train_origin_count']}개이고, 각 표본의 7일 학습 정답은 전부 학습 종료일 이하이다. 모든 변형에서 같은 학습 행을 유지하고 초기 두수 미확보는 -1로 표시했다.

## 설명변수

- RF-0 (12개): {', '.join(ext.BASE)}.
- RF-A (17개): RF-0 + {', '.join(ext.CYCLE)}.
- RF-B (21개): RF-A + {', '.join(ext.CONSUMPTION)}.
- RF-C (26개): RF-B + {', '.join(ext.HERD)}.

기존 RF의 12변수 함수를 AST로 읽어 농가별 적용 정의가 같은지 대조했다. 최근 소비 표준편차는 30일 관측값의 모집단 표준편차(ddof=0)다. 소비 누적은 마지막 실제 주문 다음 날부터 기준일까지이며 주문 당일 소비는 원본 주문에 이미 보충된 것으로 보고 제외한다. 주기 표준편차는 표본 표준편차(ddof=1), 간격이 1개뿐이면 0이다. 주기 정보가 없으면 평균 간격/경과일/위상은 -1로 표시한다. 소비 미관측은 0으로 채우지 않고 관측값으로 평균내며 전부 없으면 -1로 표시한다. 이번 자료의 소비 결측은 {state['missing_consumption']}건이다.

대상 주기 위치는 (기준일 마지막 주문 경과일+예측일차) MOD 사사오입한 평균 주문 간격이다. 같은 7일 예측 구간에서 실제 주문·소비로 특징을 갱신하지 않고 대상 요일·예측일차·주기 위치만 결정적으로 바꾼다. 일별 실제 주문 없는 날의 0은 기존 관측 주문 집계 정책을 따른다.

## RF 성능 (상품별 동일 비중 평균, kg)

{table(rf_summary.reset_index())}

## Farm Cycle 성능 (상품별 동일 비중 평균, kg)

{table(fc_summary.reset_index())}

## 변수 추가 단계별 변화

차이=신규−이전이다. MAE/RMSE/7일 누적 MAE의 음수는 감소, 양수는 증가다. Bias 부호 변화는 오차 방향 변화이며 그 자체로 개선을 뜻하지 않는다. RF-0은 농가 표본 결합 및 Bottom-up 분석 단위로 바뀐 효과를 포함하고, 나머지 RF 추가 단계는 동일한 표본/하이퍼파라미터에서 비교했다.

{table(pd.DataFrame(ablation))}

## 설명변수 중요도 (변형별 상위 7개 평균)

{table(top)}

상세는 extended_rf_feature_importance_v4.csv다. RF-C의 head_count는 성장 단계 3개 두수의 합이고 matching_stage_heads는 해당 상품에 대해 그중 한 단계 두수와 정확히 중복된다. 상관·중복 변수에 중요도가 분산될 수 있으므로 개별 중요도를 인과효과로 해석하지 않는다. 같은 변형 안에서 분할 기반 중요도를 평균했으며 모형 간 동일 수치의 중요도를 직접 효과 크기로 해석하지 않는다.

## 두수 이용 가능일 및 결측

원본 farm_monthly_herd는 월·농가·전체/세 단계 두수의 1800행 자료이며 전체 두수=세 단계 합계를 확인했다. 농가명 Fnnn과 원본 농가를 1:1 연결하고 상품 ID 대응표의 단계 코드를 사용했다. 관측/공개 시각이 없어 원본 월의 다음 달 1일+1421일을 최초 이용 가능일로 간주했다. 예측 기준일에서 1421일을 뺀 원본 날짜의 직전 완료 월 또는 그보다 이전의 마지막 자료만 as-of 연결한다. 이동된 V4 연월로 원본 월을 직접 연결하지 않는다.

평가 기간의 두수/주기 미확보 결정은 {missing}건이다. RF 학습 기준일·농가·상품 단위 두수 미확보는 {state['missing_herd_train_combo_origins']}건(7일 학습 행으로는 7배), 평가 미확보는 {state['missing_herd_eval_combo_origins']}건이다. 최초 원본 2018-01에는 2017-12 자료가 없어 미래의 2018-01 두수를 채우지 않았다. RF는 -1을 명시적 미확보 값으로 유지하고 C 계수 학습은 두수/소비 미확보 행을 제외했다. 상세 이용 가능일은 extended_herd_availability_v4.csv, 학습 제외는 farm_herd_coefficient_training_audit_v4.csv다.

## Farm Cycle C 계수

학습 구간의 농가/일별 세 단계 소비를 기존 사료 종류별로 합산한 값을 종속변수로 하고, 그 날짜에 이용 가능한 직전 완료 월의 세 단계 두수를 설명변수로 사용했다. 사료별로 절편 없는 비음수 다중선형회귀를 1회 학습했다. 자료가 없는 행은 제외했으며 각 사료 학습 행은 {rows[0]['training_rows']}개다. 예측은 기준일에 알려진 해당 단계 두수×학습 계수×원 실수 평균 주문 간격이고, 예정일은 기존 Farm Cycle과 같은 반올림/지연 정책이다. 미확보 시 0 예측과 별도 건수 보고 정책이며 이번 평가에는 미발생했다.

{table(pd.DataFrame(rows)[['product_code','feeding_stage','coefficient_kg_per_head_day','reference_generator_mean','difference_from_reference','training_rows']])}

원본 생성 평균 계수는 위 표의 참고 열에만 사용했다. 모든 5년 자료로 얻은 기존 회귀계수를 예측에 넣지 않았다. 이번 학습 계수는 한 달 늦은 두수로 소비를 설명한 추정치여서 원 생성 계수와 같을 필요가 없다. 평가 기간의 소비를 1e12로 바꾸어도 계수 학습 행렬·정답이 동일함을 확인했다.

## 미래 데이터 누출 검증

첫/중간/마지막 평가 기준일마다 미래 주문을 1e12로 변조하고 미래 소비를 삭제했으며, 기준일에 아직 이용할 수 없는 현재/미래 월 두수 행을 삭제해 다시 as-of 연결했다. 모든 농가/상품의 특징이 원래 값과 완전히 같았고 모든 RF 변형의 해당 기준일 예측값은 절대 허용오차 1e-8kg에서 같았고 Farm Cycle C는 배열 값이 완전히 같았다. 최대 특징 차이 {maxdiff:.12f}. 전체 이용 가능일이 기준일 이하이며 원 월이 원본 기준일 월보다 과거인지 확인했다. 같은 7일의 실제값을 재귀 입력하지 않았다.

예측 행은 RF 4종 합계 {state['result_rows']}행, C {len(result)}행이다. 중복/음수/NaN/무한대, 7일 범위, 기존 RF 평가 키 및 실제값 일치를 검증했다. RF와 C의 농가 예측 합산 결과를 기존 사업자/상품 실제량과 대조했다.

## 운영 및 해석 한계

사육 두수와 농가 소비는 현재 Oracle 22개 테이블만으로 모두 확보할 수 있는 정보가 아니다. 특히 월별 전체/단계 두수 테이블은 없으므로 운영 수집·공개 시각·품질·과거 스냅샷을 보장할 별도 데이터 계약이 필요하다. 이번 단계는 테이블·컬럼을 추가하지 않았다. 소비량의 업무일은 그날 마감에 확인된다고 가정했고 실제 수집 지연 시각은 없어 검증하지 못했다.

원본은 고정 주문 주기를 갖고 성장 단계 상품도 같은 원 주문에서 분할됐다. 주기·소비·두수 변수는 생성 규칙과 직접 연결되므로 좋은 모의 점수가 실제 성능을 보장하지 않는다. 이미 탐색한 같은 평가 구간을 재사용한 탐색적 추가 실험이며 독립 최종 성능 검증이 아니다. 평가 결과를 보고 하이퍼파라미터나 기간·특징 정의를 바꿔 반복 최적화하지 않았다. 악화 결과도 그대로 남겼다.

## 신규 파일

analysis_v4/16_1_extended_rf_forecast.py, 16_2_farm_herd_forecast.py. 결과는 data/processed_v4의 extended_rf_forecast_results_v4.csv, extended_rf_forecast_metrics_v4.csv, extended_rf_feature_importance_v4.csv, farm_herd_forecast_results_v4.csv, farm_herd_forecast_metrics_v4.csv 및 이 extended_forecast_validation_v4.md다. 보조 검증/계수/중요도 요약/단계 변화/보존 해시는 같은 폴더의 extended_* 및 farm_herd_* 신규 파일이다. 기존 Oracle CSV/분석 코드/결과/공유 ZIP은 변경하지 않았다.
'''
    (DATA/'extended_forecast_validation_v4.md').write_text(report,encoding='utf-8')
    print('[RF 비교]\n'+rf_summary.to_string());print('[Farm Cycle 비교]\n'+fc_summary.to_string());print(json.dumps(validation,ensure_ascii=False))

if __name__=='__main__':main()
