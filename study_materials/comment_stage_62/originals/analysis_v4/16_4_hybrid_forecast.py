"""37-3: 과거 자료로 만든 Farm Cycle B 예측의 학습구간 잔차만 RF로 학습한다."""
from pathlib import Path
import importlib.util,json,time
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
spec=importlib.util.spec_from_file_location('additional_common',Path(__file__).with_name('16_additional_common.py'));a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

def error_stats(actual,pred,label):
    diff=pred-actual;return dict(model=label,rows=len(actual),underprediction_cases=int((diff<0).sum()),overprediction_cases=int((diff>0).sum()),total_underprediction_kg=float(np.maximum(-diff,0).sum()),total_overprediction_kg=float(np.maximum(diff,0).sum()),zero_actual_cases=int((actual==0).sum()),positive_prediction_on_zero_cases=int(((actual==0)&(pred>1e-8)).sum()),positive_prediction_on_zero_kg=float(pred[actual==0].sum()))

def main():
    assert json.loads((a.DATA/'two_stage_rf_validation_v4.json').read_text(encoding='utf-8'))['status']=='PASS'
    start=time.monotonic();ctx,base,cycle,split,signature=a.load_shared();models=a.WORK/'hybrid_models';models.mkdir(exist_ok=True)
    aggregate=np.zeros((len(ctx['eval_origins']),len(ctx['pids']),a.H));runs=[];importance=[];farmframes=[]
    features=a.FEATURES+['cycle_b_forecast_kg','cycle_b_expected_order']
    for p,indices in ctx['groups'].items():
        xt,yt,bt=a.design(ctx,indices,ctx['train_origins'],base[:,:split],cycle[:,:split],True)
        xe,ye,be=a.design(ctx,indices,ctx['eval_origins'],base[:,split:],cycle[:,split:],True)
        residual=yt-bt;assert np.isfinite(residual).all()
        run=dict(product_id=int(p),business_id=int(ctx['products'].set_index('product_id').loc[p,'business_id']),farms=len(indices))
        reg,rr=a.fitted(RandomForestRegressor(**a.PARAMS),models/f'{p}_residual_regressor.joblib',xt,residual,signature,run,'cycle_residual_regressor')
        correction=reg.predict(xe);prediction=np.maximum(be+correction,0)
        aggregate[:,ctx['pi'][p],:]=prediction.reshape(len(indices),len(ctx['eval_origins']),a.H).sum(axis=0)
        xm,positions=a.probe_x(ctx,indices,base,split,True,cycle)
        mutated=reg.predict(xm).reshape(len(indices),len(positions),a.H)
        assert np.allclose(mutated,correction.reshape(len(indices),len(ctx['eval_origins']),a.H)[:,positions,:],atol=1e-8,rtol=0)
        runs.append(rr);importance.extend(dict(product_id=int(p),business_id=run['business_id'],feature=f,importance=float(v)) for f,v in zip(features,reg.feature_importances_))
        origin=np.tile(np.repeat(ctx['dates'][ctx['eval_origins']].to_numpy(),a.H),len(indices));horizon=np.tile(np.arange(1,a.H+1),len(indices)*len(ctx['eval_origins']))
        farmframes.append(pd.DataFrame(dict(business_id=run['business_id'],farm_id=np.repeat(ctx['combos'].iloc[indices].farm_id.to_numpy(),len(ctx['eval_origins'])*a.H),product_id=p,origin_date=origin,forecast_date=origin+pd.to_timedelta(horizon,unit='D'),horizon_day=horizon,actual_kg=ye,cycle_b_predicted_kg=be,predicted_residual_kg=correction,predicted_kg=prediction)))
        a.save(pd.DataFrame(runs),'hybrid_training_runs_v4.csv');print(json.dumps(dict(product_id=int(p),completed_models=len(runs))),flush=True)
    farm=pd.concat(farmframes,ignore_index=True);a.save(farm,'hybrid_farm_forecast_results_v4.csv')
    zero=farm.actual_kg.eq(0);introduced=zero&farm.cycle_b_predicted_kg.le(1e-8)&farm.predicted_kg.gt(1e-8)
    diagnostics=[error_stats(farm.actual_kg.to_numpy(),farm.cycle_b_predicted_kg.to_numpy(),'Farm Cycle B'),error_stats(farm.actual_kg.to_numpy(),farm.predicted_kg.to_numpy(),'HYBRID_FARM_CYCLE_RF')]
    a.save(pd.DataFrame(diagnostics),'hybrid_error_diagnostics_v4.csv')
    result,metric=a.finish_results(ctx,{'HYBRID_FARM_CYCLE_RF':aggregate},'hybrid_forecast_results_v4.csv','hybrid_forecast_metrics_v4.csv')
    a.save(pd.DataFrame(importance),'hybrid_feature_importance_v4.csv');a.save(a.grouped_metrics(result,ctx),'hybrid_grouped_metrics_v4.csv')
    preserved=a.verify_protection()
    a.write_json('hybrid_validation_v4.json',dict(status='PASS',model_fits=len(runs),result_rows=len(result),farm_cases=len(farm),features=features,hyperparameters=a.PARAMS,residual_training='actual training targets minus origin-past-only cycle baseline; no evaluation targets',max_training_target_date=str(ctx['dates'][ctx['train_end']].date()),future_mutation='PASS',independent_metrics='PASS',new_positive_correction_on_zero_actual_cases=int(introduced.sum()),new_positive_correction_on_zero_actual_kg=float(farm.loc[introduced,'predicted_kg'].sum()),clipped_negative_forecast_cases=int((farm.cycle_b_predicted_kg+farm.predicted_residual_kg<0).sum()),protected_files=preserved,elapsed_seconds=round(time.monotonic()-start,3)))
    print(metric.groupby('model')[['MAE','RMSE','MAE_7days','Bias']].mean().to_string(),flush=True)

if __name__=='__main__':main()
