# 학습 안내: 주문 발생 분류와 양수 주문량 회귀를 분리해 HARD와 EXPECTED 출력을 비교한다.
# 학습 관점: 발생확률 p / 조건부 수량 kg / 분류·회귀 / 미래 발생 누수 금지.
"""37-2: 주문 발생 확률×조건부 양수 주문량. 두 방식은 같은 54개 모델을 공유한다."""
from pathlib import Path
import importlib.util,json,time
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,confusion_matrix,brier_score_loss
spec=importlib.util.spec_from_file_location('additional_common',Path(__file__).with_name('16_additional_common.py'));a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

# 실제 kg>0을 발생 정답, 확률>=0.5를 분류로 삼아 Accuracy/Precision/Recall/F1·혼동행렬과 Brier=평균(p-y)²를 dict로 반환한다. 불균형에서는 항상 무주문 기준도 비교한다.
def classification(y,p,scope,**identity):
    truth=y>0;pred=p>=.5;tn,fp,fn,tp=confusion_matrix(truth,pred,labels=[False,True]).ravel()
    return dict(scope=scope,**identity,rows=len(y),Accuracy=accuracy_score(truth,pred),Precision=precision_score(truth,pred,zero_division=0),Recall=recall_score(truth,pred,zero_division=0),F1=f1_score(truth,pred,zero_division=0),Brier=brier_score_loss(truth,p),actual_order_rate=float(truth.mean()),always_no_order_Accuracy=float((~truth).mean()),TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp))

# 공통 과거 특징으로 상품별 분류기와 양수 표본 회귀기를 학습하고 같은 모델쌍에서 두 출력 방식을 만든다.
def main():
    start=time.monotonic();ctx,base,cycle,split,signature=a.load_shared()
    models=a.WORK/'two_stage_models';models.mkdir(exist_ok=True)
    names=['TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED']
    aggregate={n:np.zeros((len(ctx['eval_origins']),len(ctx['pids']),a.H)) for n in names}
    runs=[];importance=[];classmetrics=[];farmframes=[];probes=a.probe_indices(ctx)
    for p,indices in ctx['groups'].items():
        xt,yt,_=a.design(ctx,indices,ctx['train_origins'],base[:,:split],cycle[:,:split]);xe,ye,_=a.design(ctx,indices,ctx['eval_origins'],base[:,split:],cycle[:,split:])
        # 조건부 회귀 학습에는 양수 목표만 쓰며 분류에는 주문0과 양수를 모두 사용한다. 두 종류의 정답을 혼동하지 않는다.
        positive=yt>0;assert positive.any() and (~positive).any()
        run=dict(product_id=int(p),business_id=int(ctx['products'].set_index('product_id').loc[p,'business_id']),farms=len(indices))
        clf,cr=a.fitted(RandomForestClassifier(**a.PARAMS),models/f'{p}_classifier.joblib',xt,positive.astype(int),signature,run,'order_classifier')
        reg,rr=a.fitted(RandomForestRegressor(**a.PARAMS),models/f'{p}_positive_regressor.joblib',xt[positive],yt[positive],signature,run,'positive_quantity_regressor')
        assert set(clf.classes_)=={0,1}
        prob=clf.predict_proba(xe)[:,list(clf.classes_).index(1)];quantity=np.maximum(reg.predict(xe),0)
        assert np.isfinite(prob).all() and ((0<=prob)&(prob<=1)).all() and np.isfinite(quantity).all()
        # 조건부 수량은 모든 행에서 예측하며 미래 실제 주문 여부를 게이트로 사용하지 않는다.
        # HARD는 p>=0.5일 때만 조건부 kg, EXPECTED는 p×조건부 kg다. 같은 모델이어도 무주문일의 작은 양수 예측이 달라진다.
        # 평가일 실제 주문 발생 여부를 게이트로 쓰지 않으며 미래 변조 특징의 확률/수량 불변성을 따로 검사한다.
        hard=np.where(prob>=.5,quantity,0);expected=prob*quantity
        for name,values in zip(names,[hard,expected]):aggregate[name][:,ctx['pi'][p],:]=values.reshape(len(indices),len(ctx['eval_origins']),a.H).sum(axis=0)
        xm,positions=a.probe_x(ctx,indices,base,split)
        pm=clf.predict_proba(xm)[:,list(clf.classes_).index(1)].reshape(len(indices),len(positions),a.H)
        qm=reg.predict(xm).reshape(len(indices),len(positions),a.H)
        assert np.allclose(pm,prob.reshape(len(indices),len(ctx['eval_origins']),a.H)[:,positions,:],atol=1e-12,rtol=0)
        assert np.allclose(qm,quantity.reshape(len(indices),len(ctx['eval_origins']),a.H)[:,positions,:],atol=1e-8,rtol=0)
        classmetrics.append(classification(ye,prob,'business_product',product_id=int(p),business_id=run['business_id']))
        origin=np.tile(np.repeat(ctx['dates'][ctx['eval_origins']].to_numpy(),a.H),len(indices));horizon=np.tile(np.arange(1,a.H+1),len(indices)*len(ctx['eval_origins']))
        farmframes.append(pd.DataFrame(dict(business_id=run['business_id'],farm_id=np.repeat(ctx['combos'].iloc[indices].farm_id.to_numpy(),len(ctx['eval_origins'])*a.H),product_id=p,origin_date=origin,forecast_date=origin+pd.to_timedelta(horizon,unit='D'),horizon_day=horizon,actual_kg=ye,order_probability=prob,conditional_quantity_kg=quantity,hard_predicted_kg=hard,expected_predicted_kg=expected)))
        # 분류와 회귀 중요도는 서로 다른 목표의 분할 기여이므로 성분별로 구분해 해석한다.
        for role,estimator in [('classifier',clf),('positive_regressor',reg)]:importance.extend(dict(product_id=int(p),business_id=run['business_id'],component=role,feature=f,importance=float(w)) for f,w in zip(a.FEATURES,estimator.feature_importances_))
        runs.extend([cr,rr]);a.save(pd.DataFrame(runs),'two_stage_rf_training_runs_v4.csv');print(json.dumps(dict(product_id=int(p),completed_models=len(runs))),flush=True)
    farm=pd.concat(farmframes,ignore_index=True);a.save(farm,'two_stage_rf_farm_predictions_v4.csv')
    classmetrics.append(classification(farm.actual_kg.to_numpy(),farm.order_probability.to_numpy(),'all_farm_forecast_cases',product_id='ALL',business_id='ALL'))
    a.save(pd.DataFrame(classmetrics),'two_stage_rf_classification_metrics_v4.csv');a.save(pd.DataFrame(importance),'two_stage_rf_feature_importance_v4.csv')
    result,metric=a.finish_results(ctx,aggregate,'two_stage_rf_forecast_results_v4.csv','two_stage_rf_forecast_metrics_v4.csv')
    a.save(a.grouped_metrics(result,ctx),'two_stage_rf_grouped_metrics_v4.csv')
    preserved=a.verify_protection()
    a.write_json('two_stage_rf_validation_v4.json',dict(status='PASS',model_fits=len(runs),classifier_fits=len(ctx['groups']),regressor_fits=len(ctx['groups']),result_rows=len(result),farm_cases=len(farm),threshold=.5,features=a.FEATURES,hyperparameters=a.PARAMS,classes='actual positive training quantity only',future_mutation='PASS: classifier probability and conditional quantity',independent_metrics='PASS',protected_files=preserved,elapsed_seconds=round(time.monotonic()-start,3)))
    print(metric.groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().to_string(),flush=True)

if __name__=='__main__':main()
