# 학습 안내: 39-1 엄격 학습 날짜 규칙의 실행·기록과 과거 A/B 대응 실험을 연결한다.
# 학습 관점: 학습 종료<예측 기준일 / A/B 날짜 정책 / 같은키 성능비교.
"""39-1단계 실행/보존/대응 실험. 원본·39단계 결과·평가 모델은 쓰지 않는다."""
from pathlib import Path
import argparse,ast,copy,difflib,json,time,hashlib
import numpy as np
import pandas as pd
import operational_forecast_v4 as e

OUT=e.DATA/'date_rule_39_1'
OLD_ROOT=e.ROOT/'data/operational_models_v4'
METRICS=['MAE','RMSE','MAE_7days','Bias','WAPE']

def save(df,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')

def preserved():
    baseline=json.loads((OUT/'preservation_before.json').read_text(encoding='utf-8'))
    failed=[p for p,h in baseline['sha256'].items() if Path(p).as_posix() not in baseline['allowed_modified'] and (not (e.ROOT/p).exists() or e.digest(e.ROOT/p)!=h)]
    e.require(not failed,'PRESERVATION_FAILED','기존 파일 변경',dict(paths=failed))
    return len(baseline['sha256'])-len(baseline['allowed_modified'])

# 소스 백업과 차이/해시/함수 흐름을 기록하는 감사 함수다. 주석 변경도 바이트 해시에는 영향을 준다.
def record_changes():
    before=json.loads((OUT/'preservation_before.json').read_text(encoding='utf-8'))
    rows=[]
    for relative in before['allowed_modified']:
        source=e.ROOT/relative;backup=OUT/'backup'/relative
        diff=''.join(difflib.unified_diff(backup.read_text(encoding='utf-8').splitlines(True),source.read_text(encoding='utf-8').splitlines(True),fromfile=str(backup),tofile=str(source)))
        (OUT/(source.stem+'_changes_39_1.diff')).write_text(diff,encoding='utf-8')
        rows.append(dict(path=str(source),backup=str(backup),before_sha256=before['sha256'][str(Path(relative))],after_sha256=e.digest(source),reason='학습/예측 날짜 엄격 조건과 신규 결과 경로 적용. 기존 알고리즘·특징 계약·설정 유지.'))
    save(pd.DataFrame(rows),OUT/'modified_files_39_1.csv')
    roles={'choose_origin':'완료 범위/예측 기준일 선택','training_window':'엄격 학습 종료일 선택','prepare':'실제 배열 날짜 필터','base_features':'기존 RF-B 학습/예측 특징 생성','expand':'직접7일 특징/대상 달력 확장','train':'학습 목표값/모델 저장/실제 학습 날짜 기록','load_metadata':'저장 버전 로딩/특징 계약','load_pair':'모델 SHA 확인/재로딩','predict':'저장 모델 날짜 적합성/최신 특징/예측','oracle_mapping':'Oracle 컬럼 대응/날짜 진단 기록','predict_and_publish':'39-1 별도 경로 결과 저장','compare_future':'수정 전후 미래 예측값 비교','study':'사전 선정 과거 A/B 검증'}
    flow=[]
    for path in [OUT/'backup/analysis_v4/operational_forecast_v4.py',e.ROOT/'analysis_v4/operational_forecast_v4.py',e.ROOT/'analysis_v4/future_forecast_reporting_v4.py',Path(__file__)]:
        for node in ast.parse(path.read_text(encoding='utf-8')).body:
            if isinstance(node,ast.FunctionDef) and node.name in roles:flow.append(dict(path=str(path.resolve()),version='before_backup' if 'backup' in path.parts else 'current',function=node.name,line=node.lineno,purpose=roles[node.name]))
    save(pd.DataFrame(flow),OUT/'code_flow_audit_39_1.csv')

# 실제/예측 kg 표에서 MAE·RMSE·7일합 MAE·Bias·분모0이면NaN인 WAPE를 사전으로 반환한다.
def metrics(frame,scope,**identity):
    actual=frame.actual_kg.to_numpy();error=frame.predicted_kg.to_numpy()-actual
    weekly=frame.groupby(['business_id','product_id','origin_date'])[['actual_kg','predicted_kg']].sum()
    denominator=np.abs(actual).sum()
    return dict(scope=scope,**identity,rows=len(frame),origins=frame.origin_date.nunique(),MAE=float(np.abs(error).mean()),RMSE=float(np.sqrt(np.mean(error**2))),MAE_7days=float((weekly.predicted_kg-weekly.actual_kg).abs().mean()),Bias=float(error.mean()),WAPE=float(np.abs(error).sum()/denominator*100) if denominator else np.nan)

# arm별 상품 지표·macro·micro·원점별 지표를 분리해 반환한다. 다른 집계 수준을 동일 점수로 비교하지 않는다.
def metric_tables(frame):
    rows=[]
    for arm,d in frame.groupby('arm'):
        product_rows=[]
        for (business,product),g in d.groupby(['business_id','product_id']):
            row=metrics(g,'product',arm=arm,business_id=int(business),product_id=int(product));rows.append(row);product_rows.append(row)
        macro=pd.DataFrame(product_rows)[METRICS].mean().to_dict()
        rows.append(dict(scope='product_macro_mean',arm=arm,rows=len(d),origins=d.origin_date.nunique(),**macro))
        rows.append(metrics(d,'all_product_cases_micro',arm=arm))
        for origin,g in d.groupby('origin_date'):rows.append(metrics(g,'origin_micro',arm=arm,origin_date=str(pd.Timestamp(origin).date())))
    return pd.DataFrame(rows)

# 과거 예측에 확정 주문 실제량을 연결한다. 평가 대상일이 주문 마감일 이후면 실제값 미확보로 거부한다.
def historical_actual(prediction,normalized):
    d=prediction['product'].copy().rename(columns={'forecast_base_date':'origin_date'})
    d=d.merge(normalized['events'].groupby(['product_id','date'],as_index=False).ordered_qty_kg.sum(),left_on=['product_id','forecast_date'],right_on=['product_id','date'],how='left')
    d['actual_kg']=d.ordered_qty_kg.fillna(0)
    e.require(pd.to_datetime(d.forecast_date).max()<=pd.Timestamp(normalized['metadata']['coverage']['orders']['complete_through']),'ACTUAL_NOT_AVAILABLE','평가 대상 실제값 미확보')
    d['error']=d.predicted_kg-d.actual_kg;d['absolute_error']=d.error.abs();d['squared_error']=d.error**2
    return d.drop(columns=['ordered_qty_kg','date'])

# 엄격 운영 predict를 호출하고 버전/기준일/새 실행 폴더에 결과를 저장한다. Oracle 대응 기록은 작성하지만 실제 INSERT는 하지 않는다.
def predict_and_publish(frames,metadata,version=None,model_root=e.MODEL_ROOT,as_of=None,horizon=7):
    prediction=e.predict(frames,metadata,version,model_root,as_of,horizon)
    version=prediction['model_metadata']['version'];base=prediction['forecast_base_date']
    folder=OUT/'runs'/version/base/e.token('forecast');folder.mkdir(parents=True,exist_ok=False)
    from future_forecast_reporting_v4 import aggregate,oracle_mapping,graph_files
    product=prediction['product'];farm=prediction['farm'];weekly=prediction['weekly']
    tables={'future_farm_demand_forecast_v4.csv':farm,'future_product_demand_forecast_v4.csv':product,'future_weekly_demand_forecast_v4.csv':weekly,'future_demand_by_business_v4.csv':aggregate(product,['business_id']),'future_demand_by_feed_type_v4.csv':aggregate(product,['feed_type']),'future_demand_by_stage_v4.csv':aggregate(product,['feeding_stage']),'future_demand_totals_v4.csv':aggregate(product,[]),'future_demand_by_farm_v4.csv':aggregate(farm,['business_id','farm_id'])}
    for name,df in tables.items():save(df,folder/name.replace('_v4','_39_1'))
    oracle=oracle_mapping(prediction,folder)
    # oracle_mapping의 기존 39단계 설명문은 동일일 충돌 전용이다. 신규 디렉터리에서 정확한 39-1 기록으로 대체한다.
    (folder/'future_oracle_mapping_v4.md').unlink()
    (folder/'future_oracle_mapping_v4.json').rename(folder/'oracle_date_compatibility_39_1.json')
    oracle.update(stage='39-1',date_rule='training_from <= training_to < forecast_base_date',date_rule_pass=True,actual_database_constraint_verified=False)
    e.atomic_json(folder/'oracle_date_compatibility_39_1.json',oracle)
    info=dict(status='PASS',version=version,archive_directory=str(folder),forecast_base_date=base,forecast_from=prediction['forecast_from'],forecast_to=prediction['forecast_to'],training_from=prediction['model_metadata']['training_from'],training_to=prediction['model_metadata']['training_to'],total_predicted_kg=prediction['total_predicted_kg'],farm_rows=len(farm),product_rows=len(product),weekly_rows=len(weekly),prediction_seconds=prediction['prediction_seconds'],trained_during_prediction=False,Oracle_mapping_status=prediction['Oracle_mapping_status'],actual_insert_performed=False)
    e.atomic_json(folder/'execution_39_1.json',info);e.atomic_json(OUT/'latest_forecast_39_1.json',info)
    save(pd.DataFrame(prediction['selection']['completeness_by_combo']),folder/'data_completeness_39_1.csv')
    old=pd.read_csv(e.DATA/'future_product_demand_forecast_v4.csv',usecols=['forecast_base_date'])
    if old.forecast_base_date.unique().tolist()==[base]:compare_future(folder)
    return info

# 동일 기준일·대상기간의 수정 전후 예측량 차이를 비교한다. 미래 정답이 없으므로 정확도 개선 지표가 아니다.
def compare_future(folder):
    old_f=pd.read_csv(e.DATA/'future_farm_demand_forecast_v4.csv');new_f=pd.read_csv(folder/'future_farm_demand_forecast_39_1.csv')
    old_p=pd.read_csv(e.DATA/'future_product_demand_forecast_v4.csv');new_p=pd.read_csv(folder/'future_product_demand_forecast_39_1.csv')
    e.require(old_p.forecast_base_date.unique().tolist()==new_p.forecast_base_date.unique().tolist() and set(old_p.forecast_date)==set(new_p.forecast_date),'COMPARISON_DATE_MISMATCH','동일 기준일/기간만 수정 전후 비교합니다.')
    def join(old,new,keys,level):
        a=old.groupby(keys,dropna=False).predicted_kg.sum().rename('before_kg');b=new.groupby(keys,dropna=False).predicted_kg.sum().rename('after_kg')
        j=pd.concat([a,b],axis=1);e.require(j.notna().all().all(),'COMPARISON_SCOPE_MISMATCH','수정 전후 대상 불일치')
        j['change_kg']=j.after_kg-j.before_kg;j['change_pct']=np.where(j.before_kg.ne(0),j.change_kg/j.before_kg*100,np.nan);j['level']=level
        return j.reset_index()
    rows=[]
    old_p['all']='ALL';new_p['all']='ALL'
    for level,keys,a,b in [('total',['all'],old_p,new_p),('date',['forecast_date'],old_p,new_p),('business',['business_id'],old_p,new_p),('feed',['feed_type'],old_p,new_p),('stage',['feeding_stage'],old_p,new_p),('product',['business_id','product_id','product_code','product_name'],old_p,new_p),('farm',['business_id','farm_id'],old_f,new_f),('product_date',['business_id','product_id','forecast_date'],old_p,new_p)]:rows.append(join(a,b,keys,level))
    save(pd.concat(rows,ignore_index=True),OUT/'future_demand_before_after_39_1.csv')
    keys=['business_id','farm_id','product_id','forecast_date'];j=old_f.merge(new_f,on=keys,suffixes=('_before','_after'),validate='one_to_one')
    j['change_kg']=j.predicted_kg_after-j.predicted_kg_before;j['occurrence_changed']=j.predicted_order_occurs_before.ne(j.predicted_order_occurs_after)
    save(j,OUT/'farm_prediction_changes_39_1.csv')
    pj=old_p.merge(new_p,on=['business_id','product_id','forecast_date'],suffixes=('_before','_after'),validate='one_to_one');pj['absolute_change_kg']=(pj.predicted_kg_after-pj.predicted_kg_before).abs();top=pj.loc[pj.absolute_change_kg.idxmax()]
    e.atomic_json(OUT/'future_comparison_summary_39_1.json',dict(before_total_kg=float(old_p.predicted_kg.sum()),after_total_kg=float(new_p.predicted_kg.sum()),change_kg=float(new_p.predicted_kg.sum()-old_p.predicted_kg.sum()),farm_daily_mean_absolute_difference_kg=float(j.change_kg.abs().mean()),product_daily_mean_absolute_difference_kg=float(pj.absolute_change_kg.mean()),occurrence_changed_cases=int(j.occurrence_changed.sum()),largest_product_date_change=dict(business_id=int(top.business_id),product_id=int(top.product_id),product_code=top.product_code_after,product_name=top.product_name_after,forecast_date=top.forecast_date,before_kg=float(top.predicted_kg_before),after_kg=float(top.predicted_kg_after),change_kg=float(top.predicted_kg_after-top.predicted_kg_before),absolute_change_kg=float(top.absolute_change_kg)),is_accuracy_measure=False))

# 사전 정한 과거 원점에서 A는 동일일 포함 연구, B는 기준일 이전 학습으로 비교한다. 연구 경로와 운영 모델을 구분한다.
def study():
    plan=json.loads((OUT/'historical_comparison_plan_39_1.json').read_text(encoding='utf-8'))
    frames,metadata=e.read_csv_input();normalized=e.normalize(frames,metadata);results=[];timings=[]
    complete=e.choose_origin(normalized)[0]
    for origin in plan['origins']:
        e.require(pd.Timestamp(origin)+pd.Timedelta(days=7)<=complete,'ACTUAL_NOT_AVAILABLE','사전 선정 구간의 실제값 미확보')
        for arm in ['A','B']:
            root=OUT/'validation_models'/origin/arm;path=OUT/'historical_predictions'/f'{origin}_{arm}_39_1.csv'
            if path.exists():results.append(pd.read_csv(path,parse_dates=['origin_date','forecast_date']));continue
            if (root/'latest.json').exists():model,_=e.load_metadata(None,root)
            else:model=e.train(frames,metadata,root,as_of=origin,_inclusive_research=arm=='A')
            e.require(model['forecast_base_at_training']==origin,'STUDY_MODEL_ORIGIN_MISMATCH','검증 모델 기준일 불일치')
            prediction=e.predict(frames,metadata,model['version'],root,origin,_inclusive_research=arm=='A')
            actual=historical_actual(prediction,normalized);actual['arm']=arm
            save(actual,path);results.append(actual)
            timings.append(dict(origin_date=origin,arm=arm,version=model['version'],training_to=model['training_to'],training_seconds=model['elapsed_seconds'],prediction_seconds=prediction['prediction_seconds'],model_count=model['model_count']))
            save(pd.DataFrame(timings),OUT/'historical_execution_39_1.csv')
            print(json.dumps(dict(study_origin=origin,arm=arm,completed=True),ensure_ascii=False),flush=True)
    result=pd.concat(results,ignore_index=True);save(result,OUT/'historical_paired_predictions_39_1.csv');measures=metric_tables(result);save(measures,OUT/'historical_paired_metrics_39_1.csv')
    summary=measures[measures.scope=='product_macro_mean'].set_index('arm')[METRICS]
    delta=(summary.loc['B']-summary.loc['A']).rename('B_minus_A').reset_index().rename(columns={'index':'metric'});save(delta,OUT/'historical_metric_changes_39_1.csv')
    audit_existing_evaluation()
    return dict(status='PASS',origins=len(plan['origins']),model_count=len(plan['origins'])*2*len(frames['products'])*2,rows=len(result),macro=summary.to_dict('index'))

# 기존 평가 중 학습 종료일과 같은 원점을 제외한 부분을 따로 재집계한다. 운영모델 재학습의 효과와 동일시하지 않는다.
def audit_existing_evaluation():
    d=pd.read_csv(e.DATA/'two_stage_rf_forecast_results_v4.csv',parse_dates=['origin_date','forecast_date']);d=d[d.model==e.MODEL_NAME].copy()
    oldmodels=sorted((e.DATA/'additional_models_work_v4/two_stage_models').glob('*.joblib'))
    # 기존 학습 범위는 37-2 공유 정의의 실제 train split 및 38단계 보존 결과와 대조한다.
    train=pd.read_csv(e.DATA/'train_demand_v4.csv');date_col='date' if 'date' in train else 'demand_date';training_to=pd.to_datetime(train[date_col]).max()
    check=d.origin_date>training_to;d['arm']='existing_all';strict=d[check].copy();strict['arm']='existing_strict_subset'
    rows=pd.concat([metric_tables(d),metric_tables(strict)],ignore_index=True);save(rows,OUT/'existing_evaluation_date_rule_metrics_39_1.csv')
    audit=dict(training_to=str(training_to.date()),first_origin=str(d.origin_date.min().date()),last_origin=str(d.origin_date.max().date()),all_origins=int(d.origin_date.nunique()),equal_origins=int(d.loc[d.origin_date==training_to,'origin_date'].nunique()),strict_origins=int(strict.origin_date.nunique()),all_rows=len(d),strict_rows=len(strict),excluded_rows=int((~check).sum()),existing_model_files=len(oldmodels),note='기존 평가를 날짜 조건으로 재집계. 운영 모델의 마지막 1일 제외 효과가 아님.')
    e.atomic_json(OUT/'existing_evaluation_date_audit_39_1.json',audit)

# 명령별 학습/예측/연구/검증/보고를 분기하고 ForecastError를 JSON과 종료코드2로 반환한다. 이번에는 호출하지 않는다.
def main(argv=None):
    parser=argparse.ArgumentParser(description='39-1 엄격 학습 날짜 TWO_STAGE_RF_HARD')
    parser.add_argument('command',choices=['train','predict','study','validate','report'])
    parser.add_argument('--input-dir',type=Path,default=e.ROOT/'data/oracle_v4');parser.add_argument('--coverage',type=Path)
    parser.add_argument('--model-root',type=Path,default=e.MODEL_ROOT);parser.add_argument('--model-version');parser.add_argument('--resume-version');parser.add_argument('--as-of');parser.add_argument('--horizon',type=int,default=7)
    args=parser.parse_args(argv);preserved()
    try:
        if args.command=='study':result=study()
        elif args.command in ['validate','report']:
            from date_rule_revision_reports_v4 import validate,report
            result=validate() if args.command=='validate' else report()
        else:
            frames,metadata=e.read_csv_input(args.input_dir,args.coverage)
            if args.command=='train':
                m=e.train(frames,metadata,args.model_root,args.resume_version,args.as_of)
                result=dict(version=m['version'],training_from=m['training_from'],training_to=m['training_to'],forecast_base_date=m['forecast_base_at_training'],elapsed_seconds=m['elapsed_seconds'],model_count=m['model_count']);e.atomic_json(OUT/'operating_training_39_1.json',result)
            else:result=predict_and_publish(frames,metadata,args.model_version,args.model_root,args.as_of,args.horizon)
        record_changes();preserved();print(json.dumps(result,ensure_ascii=False),flush=True);return 0
    except e.ForecastError as exc:print(json.dumps(exc.result(),ensure_ascii=False),flush=True);return 2

if __name__=='__main__':raise SystemExit(main())
