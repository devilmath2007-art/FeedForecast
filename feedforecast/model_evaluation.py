# 학습 안내: 확정 실제값과 완전한7일 키가 일치하는 예측만 평가하며 성능 저하가 재학습을 호출하지 않는다.
# 학습 관점: 평가 키·완료일 / 농가합산 / 5지표·분류.
"""확정 실제값과 일치한 키만 평가한다. 성능 저하로 fit/교체를 호출하지 않는다."""
import time
from . import _legacy
from .contracts import AnalysisResult,Status
from .exceptions import AnalysisError

KEYS=['business_id','product_id','origin_date','forecast_date','horizon_day']

# predictions/actuals 표와 실제량 마감·확정 여부를 받아 평가 AnalysisResult를 반환한다. 실제 미확정·누락·중복·음수는 거부한다.
# 날짜 차이가 horizon_day와 같아야 하고 원점별1~7일 전체가 필요하다. 미래 실제값을 미리 평가하지 않는다.
def compute(predictions,actuals,*,actual_complete_through,actual_confirmed=False):
    import numpy as np,pandas as pd
    started=time.monotonic()
    if not actual_confirmed or actual_complete_through is None:raise AnalysisError('ACTUAL_NOT_CONFIRMED','미래/미확정 실제값은 평가하지 않습니다.',Status.DATA_INSUFFICIENT)
    if actuals is None or len(actuals)==0:raise AnalysisError('ACTUAL_NOT_AVAILABLE','실제값 없음',Status.DATA_INSUFFICIENT)
    p=predictions.copy(deep=True);a=actuals.copy(deep=True)
    for name,d,qty in [('predictions',p,'predicted_kg'),('actuals',a,'actual_kg')]:
        if not set(KEYS+[qty]).issubset(d):raise AnalysisError('SCHEMA_INVALID',name+' 평가 키/수량 누락')
        for col in ['origin_date','forecast_date']:
            try:d[col]=pd.to_datetime(d[col],errors='raise').dt.normalize()
            except (ValueError,TypeError) as exc:raise AnalysisError('INVALID_DATE',str(exc)) from exc
        keys=KEYS+(['farm_id'] if 'farm_id' in d else [])
        duplicate_keys=keys+(['model'] if name=='predictions' and 'model' in d else [])
        if d.duplicated(duplicate_keys).any() or d[keys].isna().any().any():raise AnalysisError('DUPLICATE_EVALUATION_KEY',name)
        if not np.isfinite(d[qty]).all() or d[qty].lt(0).any():raise AnalysisError('INVALID_QUANTITY',name)
        if (d.forecast_date-d.origin_date).dt.days.ne(d.horizon_day).any() or not d.horizon_day.between(1,7).all():raise AnalysisError('EVALUATION_HORIZON_MISMATCH',name)
    if a.forecast_date.max()>pd.Timestamp(actual_complete_through):raise AnalysisError('ACTUAL_NOT_CONFIRMED','수집 마감 이후 실제값',Status.DATA_INSUFFICIENT)
    keys=KEYS+(['farm_id'] if 'farm_id' in p and 'farm_id' in a else [])
    if ('farm_id' in p)!=('farm_id' in a):raise AnalysisError('EVALUATION_KEY_MISMATCH','농가/상품 단위 불일치')
    # 여러 모델의 동일 실제값 재사용은 허용하되 모델별 중복은 거부한다.
    if 'model' not in p:p['model']='MODEL'
    for _,g in p.groupby(['model','business_id','product_id','origin_date']+(['farm_id'] if 'farm_id' in p else [])):
        if len(g)!=7 or set(g.horizon_day)!=set(range(1,8)):raise AnalysisError('EVALUATION_PERIOD_INCOMPLETE','7일 전체 예측 키가 필요합니다.',Status.DATA_INSUFFICIENT)
    frames=[]
    for model,g in p.groupby('model'):
        # 예측에 포함된 actual_kg를 신뢰하지 않고 별도 확정 실제 표와 outer/one_to_one으로 키를 정확히 맞춘다.
        joined=g.drop(columns=['actual_kg'],errors='ignore').merge(a[keys+['actual_kg']],on=keys,how='outer',indicator=True,validate='one_to_one')
        if not joined['_merge'].eq('both').all():raise AnalysisError('EVALUATION_KEY_MISMATCH','예측/실제 대상 키 불일치')
        joined['model']=model;frames.append(joined.drop(columns='_merge'))
    d=pd.concat(frames,ignore_index=True);evaluation=_legacy.evaluation();products=[];overall=[];business=[];classification=[]
    for model,g in d.groupby('model'):
        per=[]
        for (b,pid),x in g.groupby(['business_id','product_id']):
            # 농가 입력은 상품·날짜로 합산한 후 창고 수요 지표를 계산한다.
            # 농가 입력은 상품·날짜로 먼저 합산해 창고 수요 지표를 계산한다. macro 상품평균과 전체 사례micro는 분리한다.
            x=x.groupby(KEYS,as_index=False)[['actual_kg','predicted_kg']].sum();m=evaluation.measures(x);per.append(m);products.append(dict(model=model,business_id=b,product_id=pid,**m))
        grouped=g.groupby(KEYS,as_index=False)[['actual_kg','predicted_kg']].sum();micro=evaluation.measures(grouped);macro={k:float(pd.DataFrame(per)[k].mean()) for k in ['MAE','RMSE','MAE_7days','Bias','WAPE']}
        overall.extend([dict(model=model,scope='product_macro_mean',**{**micro,**macro}),dict(model=model,scope='all_product_cases_micro',**micro)])
        for b,x in g.groupby('business_id'):business.append(dict(model=model,business_id=b,scope='sum_products_first',**evaluation.measures(evaluation.sum_first(x))))
        if 'order_probability' in g:
            from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,brier_score_loss
            # 확률이 있으면 p>=0.5 발생 분류와 Brier=평균(p-y)²를 추가한다. 회귀 kg 정확도와 별개의 목표다.
            prob=g.order_probability.to_numpy();truth=g.actual_kg.to_numpy()>0;pred=prob>=.5
            if not np.isfinite(prob).all() or not ((prob>=0)&(prob<=1)).all():raise AnalysisError('INVALID_PROBABILITY','발생확률 범위')
            classification.append(dict(model=model,rows=len(g),Accuracy=accuracy_score(truth,pred),Precision=precision_score(truth,pred,zero_division=0),Recall=recall_score(truth,pred,zero_division=0),F1=f1_score(truth,pred,zero_division=0),Brier=brier_score_loss(truth,prob),FP=int((~truth&pred).sum()),FN=int((truth&~pred).sum()),actual_order_rate=float(truth.mean())))
    return AnalysisResult(Status.OK,'evaluate_forecast',data=dict(overall=pd.DataFrame(overall),product=pd.DataFrame(products),business=pd.DataFrame(business),classification=pd.DataFrame(classification),matched=d),policies=dict(actual_complete_through=str(pd.Timestamp(actual_complete_through).date()),actual_confirmed=True,automatic_retraining=False),elapsed_seconds=time.monotonic()-started)
