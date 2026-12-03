# 학습 안내: 동일 설정의 고정 A와 월초 재학습 B를 월중 고정 상태로 비교하는 연구 핵심이다.
# 학습 관점: 월별 워크포워드 / 엄격 날짜 / 고정 특징·추론 / 운영/연구 분리.
"""40-4 전용 학습/배치예측. 기존 파일과 운영 포인터는 쓰지 않는다."""
from pathlib import Path
import json,time,hashlib
import numpy as np
import pandas as pd
import joblib
import operational_forecast_v4 as e

ROOT=e.ROOT;OUT=e.DATA/'model_stability_40_4';MODELS=ROOT/'data/validation_models_v4_40_4';OLD=e.DATA/'additional_models_work_v4/two_stage_models'
KEYS=['business_id','farm_id','product_id','origin_date','forecast_date','horizon_day']

def save(df,name):df.to_csv(OUT/name,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
def read(name,**kw):return pd.read_csv(OUT/name,**kw)
def write(name,value):e.atomic_json(OUT/name,value)
def check(ok,msg):e.require(bool(ok),'STABILITY_VALIDATION_FAILED',msg)
def preserved():
    hashes=json.loads((OUT/'preservation_before_40_4.json').read_text(encoding='utf-8'))['sha256'];bad=[p for p,h in hashes.items() if not (ROOT/p).is_file() or e.digest(ROOT/p)!=h];check(not bad,'기존 파일 변경: '+str(bad));return len(hashes)
def plan():return json.loads((OUT/'preregistered_plan_40_4.json').read_text(encoding='utf-8'))
# 선택 월 안에서7일 대상 전체가 끝나는 기준일만 만든다. 월말 원점은 대상기간이 다음 월로 넘지 않게 제한한다.
def origins_for(month):
    begin=pd.Timestamp(month+'-01');end=begin+pd.offsets.MonthEnd(0)
    return pd.date_range(begin-pd.Timedelta(days=1),end-pd.Timedelta(days=7))

# 고정모델·원예측·기존 학습 종료와 설정을 대조하고 같은 조건 모델의 중복 학습을 피할 근거를 확인한다.
def audit():
    p=plan();validation=json.loads((e.DATA/'two_stage_rf_validation_v4.json').read_text(encoding='utf-8'));check(validation['status']=='PASS' and validation['features']==e.FEATURES and validation['hyperparameters']==e.PARAMS and validation['threshold']==.5,'기존 설정 불일치')
    prior=json.loads((e.DATA/'date_rule_39_1/preservation_before.json').read_text(encoding='utf-8'))['sha256']
    source=e.DATA/'two_stage_rf_farm_predictions_v4.csv';check(prior[str(source.relative_to(ROOT))]==e.digest(source),'기존 농가 결과 보존 해시 불일치')
    products=pd.read_csv(ROOT/'data/oracle_v4/products.csv');farms=pd.read_csv(ROOT/'data/oracle_v4/farms.csv');combo_count=len(farms[['farm_id','business_id']].merge(products[['product_id','business_id']],on='business_id'))
    old_models=list(OLD.glob('*.joblib'));check(len(old_models)==2*len(products),'기존 모델 누락')
    for path in old_models:
        check(e.digest(path)==prior[str(path.relative_to(ROOT))],'기존 모델 변경');meta=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'));check(meta['features']==len(e.FEATURES) and all(meta[k]==v for k,v in e.PARAMS.items()),'기존 개별 모델 설정')
    train=pd.read_csv(e.DATA/'train_demand_v4.csv',parse_dates=['date']);check(str(train.date.max().date())==p['fixed_training_to'],'기존 학습 종료일')
    prior_paths=[]
    for root in [ROOT/'data/operational_models_v4',ROOT/'data/operational_models_v4_39_1',e.DATA/'date_rule_39_1/validation_models']:
        prior_paths+=list(root.rglob('metadata.json'))
    inventory=[]
    for path in prior_paths:
        m=json.loads(path.read_text(encoding='utf-8'));inventory.append(dict(path=str(path),version=m['version'],training_from=m['training_from'],training_to=m['training_to'],features_match=m['features']==e.FEATURES,parameters_match=m['hyperparameters']==e.PARAMS))
    save(pd.DataFrame(inventory),'existing_model_inventory_40_4.csv')
    duplicate=[]
    for item in p['months']:
        matches=[r for r in inventory if r['training_from']==str(train.date.min().date()) and r['training_to']==item['training_to'] and r['features_match'] and r['parameters_match']];check(not matches,'동일 조건의 기존 모델 발견: 중복학습 대신 재사용 경로 검토');duplicate.append(dict(month=item['month'],matching_previous_models=0,new_required=2*len(products)))
    dates=sorted(d for item in p['months'] for d in origins_for(item['month']));old=pd.read_csv(source,parse_dates=['origin_date','forecast_date']);old=old[old.origin_date.isin(dates)].copy();old['predicted_kg']=old.hard_predicted_kg;old['arm']='A';old['model_version']='37-2_FIXED_20251120'
    old['validation_month']=(old.origin_date+pd.Timedelta(days=1)).dt.strftime('%Y-%m');check(len(old)==len(dates)*combo_count*7,'고정 모델 농가 행수');check(not old.duplicated(KEYS).any(),'고정 모델 중복')
    save(old,'fixed_farm_predictions_reused_40_4.csv')
    original=pd.read_csv(e.DATA/'two_stage_rf_forecast_results_v4.csv',parse_dates=['origin_date','forecast_date']);original=original[(original.model=='TWO_STAGE_RF_HARD')&original.origin_date.isin(dates)]
    agg=old.groupby(['business_id','product_id','origin_date','forecast_date','horizon_day'],as_index=False)[['actual_kg','predicted_kg']].sum();j=agg.merge(original,on=['business_id','product_id','origin_date','forecast_date','horizon_day'],suffixes=('_farm','_original'),validate='one_to_one');check(len(j)==len(original) and np.allclose(j.actual_kg_farm,j.actual_kg_original,atol=1e-7,rtol=0) and np.allclose(j.predicted_kg_farm,j.predicted_kg_original,atol=1e-7,rtol=0),'기존 농가/상품 예측 일치')
    text=f'''# 기존 검증 조사 (신규 학습 전)

37-2 고정 모델은 train_demand_v4.csv 기준 {train.date.min().date()}~{train.date.max().date()}, 재학습 없이 평가 기준일360개(2025-11-20~2026-11-14), 대상2025-11-21~2026-11-21에서 향후7일 직접 예측했다. 최초 동일일 기준일은 엄격 규칙에 맞지 않지만 이번 여름/가을74개 기준일은 모두 학습 종료일보다 뒤다. 16_3_two_stage_rf_forecast.py, 16_additional_common.py, 16_1_extended_rf_forecast.py의 train_origins+7<=train_end 및 기존 검증 JSON을 확인했다.

고정 예측 원본 {source}, 상품 원본 {e.DATA/'two_stage_rf_forecast_results_v4.csv'}, 모델 {OLD}. 과거 보존 해시와 개별 모델 설정/21변수/0.5를 대조했고 선택한 농가 합계가 원 상품 결과와 일치했다. A농가 {len(old)}행, 상품 {len(original)}행을 그대로 재사용한다. 이번 비교는 기존 평가 구간의 재분석이며 새로운 독립 평가가 아니다.

39-1 비교 시점은2025-12-15,2026-03-18,2026-06-19,2026-09-20(A 기준일까지/B 이전)이다. 이번 월초 학습 종료일들과 다르므로 중복이 아니다. 기존 모델 인벤토리의 정확히 같은 학습 범위/설정 모델은0개, 신규162개 필요. 운영용54개는 이번 과거 평가에 재대입하지 않는다. 기존 model_selection_report_v4.md, model_comparison_validation_v4.md, date_rule_revision_report_39_1.md도 보존한다.

평가월별 기준일수: {[(m['month'],len(origins_for(m['month']))) for m in p['months']]}. 가설은 preregistered_plan_40_4.json에 학습/지표 계산 전에 기록했다. 고정모델 재학습은0회다.
''';(OUT/'existing_validation_audit_40_4.md').write_text(text,encoding='utf-8')
    write('existing_validation_audit_40_4.json',dict(status='PASS',fixed_models_reused=len(old_models),fixed_farm_rows_reused=len(old),fixed_product_rows_reused=len(original),new_models_required=sum(x['new_required'] for x in duplicate),prior_exact_model_reuse=0,fixed_hashes={str(x):e.digest(x) for x in old_models}));return old

# 월초 기준일보다 앞선 날짜로만 학습해 연구 전용 폴더에 저장한다. 완료 버전은 재사용하고 운영 포인터로 교체하지 않는다.
def train_months():
    audit();frames,metadata=e.read_csv_input();records=[]
    for item in plan()['months']:
        root=MODELS/item['month'];root.mkdir(parents=True,exist_ok=True)
        if (root/'latest.json').exists():m,directory=e.load_metadata(None,root);new=0
        else:
            m=e.train(frames,metadata,root,as_of=item['first_origin']);directory=root/m['version'];new=m['model_count']
            m.update(validation_stage='40-4',research_only=True,purpose='VALIDATION_ONLY_NOT_OPERATIONAL',validation_month=item['month']);e.atomic_json(directory/'metadata.json',m)
        check(m['training_to']==item['training_to'] and m['actual_training_target_max_date']==item['training_to'] and pd.Timestamp(m['training_to'])<pd.Timestamp(item['first_origin']),'실제 학습 종료일/정답 상한')
        check(m['features']==e.FEATURES and m['hyperparameters']==e.PARAMS and m['threshold']==.5,'월별 모델 설정 변경')
        records.append(dict(month=item['month'],model_root=str(root),version=m['version'],training_from=m['training_from'],training_to=m['training_to'],training_seconds=m['elapsed_seconds'],model_count=m['model_count'],new_models=new,reused_previous_stage_models=0))
        save(pd.DataFrame(records),'monthly_model_registry_40_4.csv');print(json.dumps(records[-1],ensure_ascii=False),flush=True)
    preserved();return records

# 월별 원점의 과거 특징을 한 번 준비해 frames/meta/정규화자료/배열/원점/특징과 경과시간을 반환한다.
def prepare_shared():
    started=time.monotonic();frames,metadata=e.read_csv_input();n=e.normalize(frames,metadata);end,start,_=e.choose_origin(n);data=e.prepare(n,end,start)
    origins=pd.DatetimeIndex([d for item in plan()['months'] for d in origins_for(item['month'])]);indices=data['dates'].get_indexer(origins);check((indices>=29).all(),'이력 부족')
    features=e.base_features(data,indices)
    return frames,metadata,n,data,origins,indices,features,time.monotonic()-started

# 월별 저장 모델로7일 직접 추론하며 월중fit을 하지 않는다. 미래 변조 결과와 고정모델 원예측 재현 및 농가→상품 합계를 확인한다.
def batch_predict():
    from unittest.mock import patch
    started=time.monotonic();frames,meta,n,data,origins,ix,cache,feature_seconds=prepare_shared();registry=read('monthly_model_registry_40_4.csv');records=[];importance=[];timings=[];probes=[]
    fixed=read('fixed_farm_predictions_reused_40_4.csv',parse_dates=['origin_date','forecast_date']);fixed_loaded={};fn=e.feature_adapter()
    before_hashes={str(p):e.digest(p) for p in MODELS.rglob('*') if p.is_file()}
    # 월별 모델은 상품마다 한 번만 로딩. 날짜별 재학습/전체입력 재읽기 없음.
    with patch.object(e.RandomForestClassifier,'fit',side_effect=AssertionError('월중 fit 금지')),patch.object(e.RandomForestRegressor,'fit',side_effect=AssertionError('월중 fit 금지')):
        for row in registry.itertuples():
            t=time.monotonic();m,directory=e.load_metadata(row.version,Path(row.model_root));month_origins=origins_for(row.month);pos=origins.get_indexer(month_origins);selected=ix[pos]
            for entry in m['model_mapping']:
                pid=entry['product_id'];g=data['combos'][data['combos'].product_id==pid];ki=g.index.to_numpy();x=e.expand(cache[ki][:,pos,:],selected,data['dates']);clf,reg=e.load_pair(entry,directory)
                probability=clf.predict_proba(x)[:,list(clf.classes_).index(1)];conditional=np.maximum(reg.predict(x),0);hard=np.where(probability>=.5,conditional,0)
                actual=np.concatenate([data['demand'][k,selected[:,None]+np.arange(1,8)].reshape(-1) for k in ki]);od=np.tile(np.repeat(month_origins.to_numpy(),7),len(ki));h=np.tile(np.arange(1,8),len(ki)*len(month_origins))
                frame=pd.DataFrame(dict(business_id=entry['business_id'],farm_id=np.repeat(g.farm_id.to_numpy(),len(month_origins)*7),product_id=pid,origin_date=od,forecast_date=od+pd.to_timedelta(h,unit='D'),horizon_day=h,actual_kg=actual,order_probability=probability,conditional_quantity_kg=conditional,predicted_kg=hard,arm='B',model_version=m['version'],validation_month=row.month));records.append(frame)
                for role,est in [('classifier',clf),('regressor',reg)]:importance.extend(dict(arm='B',validation_month=row.month,business_id=entry['business_id'],product_id=pid,component=role,feature=f,importance=float(v)) for f,v in zip(e.FEATURES,est.feature_importances_))
                # 월의 첫/중간/마지막 원점을 전체 농가에 대해 미래 삭제·변조로 검증한다.
                if pid not in fixed_loaded:fixed_loaded[pid]=(joblib.load(OLD/f'{pid}_classifier.joblib'),joblib.load(OLD/f'{pid}_positive_regressor.joblib'))
                fixed_clf,fixed_reg=fixed_loaded[pid]
                for local in sorted(set([0,len(selected)//2,len(selected)-1])):
                    origin=selected[local];base_probe=[]
                    for k in ki:
                        deleted=fn(data['demand'][k,:origin+1],data['consumption'][k,:origin+1],np.array([origin]))[0]
                        dd=data['demand'][k].copy();cc=data['consumption'][k].copy();dd[origin+1:]=1e9;cc[origin+1:]=1e9
                        changed=fn(dd,cc,np.array([origin]))[0];check(np.array_equal(deleted,cache[k,pos[local]:pos[local]+1]) and np.array_equal(changed,deleted),'미래 특징 누출');base_probe.append(deleted)
                    xx=e.expand(np.array(base_probe),np.array([origin]),data['dates']);bt=time.monotonic();pr=clf.predict_proba(xx)[:,list(clf.classes_).index(1)];qr=np.maximum(reg.predict(xx),0)
                    if local==0:timings.append(dict(task='same_origin_warm_inference_B',month=row.month,product_id=pid,seconds=time.monotonic()-bt,farm_horizon_cases=len(xx)))
                    at=time.monotonic();fp=fixed_clf.predict_proba(xx)[:,list(fixed_clf.classes_).index(1)];fq=np.maximum(fixed_reg.predict(xx),0)
                    if local==0:timings.append(dict(task='same_origin_warm_inference_A',month=row.month,product_id=pid,seconds=time.monotonic()-at,farm_horizon_cases=len(xx)))
                    old=fixed[(fixed.product_id==pid)&(fixed.origin_date==month_origins[local])].sort_values(['farm_id','horizon_day'])
                    check(np.allclose(fp,old.order_probability,atol=1e-12,rtol=0) and np.allclose(fq,old.conditional_quantity_kg,atol=1e-8,rtol=0),'고정 모델 미래 삭제/변조 예측 또는 원본 재현')
                    rp=probability.reshape(len(ki),len(selected),7)[:,local,:].reshape(-1);rq=conditional.reshape(len(ki),len(selected),7)[:,local,:].reshape(-1)
                    check(np.allclose(pr,rp,rtol=0,atol=1e-12) and np.allclose(qr,rq,rtol=0,atol=1e-8),'삭제/변조 후 월별 예측 차이')
                for role,est in [('classifier',fixed_clf),('regressor',fixed_reg)]:importance.extend(dict(arm='A',validation_month=row.month,business_id=entry['business_id'],product_id=pid,component=role,feature=f,importance=float(v)) for f,v in zip(e.FEATURES,est.feature_importances_))
                probes.append(dict(month=row.month,product_id=pid,origins_mutated=3,farms=len(ki),features_equal=True,monthly_prediction_invariant=True,fixed_original_reproduced=True))
            timings.append(dict(task='monthly_batch_predictions_and_leak_probes',month=row.month,seconds=time.monotonic()-t,model_loads=m['model_count']));print(json.dumps(timings[-1]),flush=True)
    new=pd.concat(records,ignore_index=True);farm=pd.concat([fixed[KEYS+['actual_kg','order_probability','conditional_quantity_kg','predicted_kg','arm','model_version','validation_month']],new],ignore_index=True)
    check(not farm.duplicated(['arm']+KEYS).any(),'농가 예측 중복');check(np.isfinite(farm[['predicted_kg','order_probability','conditional_quantity_kg']]).all().all() and farm.predicted_kg.ge(0).all(),'예측 NaN/음수')
    pivot=farm.pivot(index=KEYS,columns='arm',values='actual_kg');check(np.allclose(pivot.A,pivot.B,rtol=0,atol=1e-7),'A/B 실제값 불일치')
    check(len(farm)==len(origins)*len(data['combos'])*7*2,'농가 행 수')
    save(farm,'model_stability_farm_predictions_40_4.csv')
    product=farm.groupby(['arm','validation_month','business_id','product_id','origin_date','forecast_date','horizon_day'],as_index=False)[['actual_kg','predicted_kg']].sum();product=product.merge(data['products'][['business_id','product_id','product_code','product_name','feeding_stage']],on=['business_id','product_id'],validate='many_to_one');product['feed_type']=product.product_code.str[:4].map({'P001':'볏짚','P002':'배합사료','P003':'옥수수 사일리지'});product['error']=product.predicted_kg-product.actual_kg;product['absolute_error']=product.error.abs();product['squared_error']=product.error**2
    check(len(product)==len(origins)*len(data['products'])*7*2,'상품 행 수');save(product,'model_stability_predictions_40_4.csv');save(pd.DataFrame(importance),'model_stability_feature_importance_40_4.csv');save(pd.DataFrame(probes),'model_stability_leakage_checks_40_4.csv')
    check(all(e.digest(__import__('pathlib').Path(p))==h for p,h in before_hashes.items()),'월중 예측에서 모델/포인터 변경')
    save(pd.DataFrame([dict(path=p,sha256_before=h,sha256_after=e.digest(Path(p))) for p,h in before_hashes.items()]),'model_stability_model_preservation_40_4.csv')
    timings.extend([dict(task='shared_input_and_feature_generation',seconds=feature_seconds,month='ALL'),dict(task='all_batch_prediction_validation_and_saving',seconds=time.monotonic()-started,month='ALL')]);save(pd.DataFrame(timings),'prediction_execution_times_40_4.csv');preserved();return product,farm
