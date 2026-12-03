# 학습 안내: 완료 범위·출처·학습일을 검증한 뒤 두 단계 RF 운영 학습과 읽기 전용 추론을 분리한다.
# 학습 관점: 완료일과 무주문0 / HARD 확률 게이트 / 엄격 training_to<기준일 / 모델 해시.
"""39단계 운영 수요 예측 코어. DataFrame 입력/완료범위/학습/저장/예측 분리.
CSV 및 HTTP/DB 전달 계층과 독립이며 네트워크/Oracle 쓰기는 하지 않는다.
"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from decimal import Decimal,ROUND_HALF_UP
import importlib.util,json,hashlib,uuid,sys,time,platform
import numpy as np
import pandas as pd
import sklearn,joblib
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data/processed_v4';MODEL_ROOT=ROOT/'data/operational_models_v4_39_1'
TABLES=['farms','products','orders','order_items','farm_daily_consumptions']
MODEL_NAME='TWO_STAGE_RF_HARD';FEATURE_CONTRACT='RF_B_21_float32_v1';THRESHOLD=.5;H=7
PARAMS=dict(n_estimators=100,max_depth=12,min_samples_leaf=5,random_state=42,n_jobs=-1)
FEATURES=['lag_1','lag_3','lag_7','lag_14','lag_30','ma7','ma14','ma30','std7','std30','day_of_week','horizon_day','order_interval_mean','order_interval_std','days_since_order','recent_5_order_mean','target_cycle_position','consumption_ma7','consumption_ma30','consumption_std30','consumption_since_order']
NEW_SOURCES={'18_future_demand_forecast.py','operational_forecast_v4.py','test_operational_forecast_v4.py','future_forecast_reporting_v4.py'}

def now():return datetime.now(timezone(timedelta(hours=9),'KST'))
def token(prefix):return prefix+'_'+now().strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:8]
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
class ForecastError(Exception):
    def __init__(self,code,message,details=None):super().__init__(message);self.code=code;self.details=details or {}
    def result(self):return dict(status=self.code,message=str(self),details=self.details)
# 조건 위반을 코드·상세가 있는 ForecastError로 중단해 미완료·소속 오류를 정상 예측과 혼동하지 않게 한다.
def require(condition,code,message,details=None):
    if not condition:raise ForecastError(code,message,details)

def snapshot():
    path=DATA/'future_demand_preservation_v4.json'
    if path.exists():
        hashes=json.loads(path.read_text(encoding='utf-8'))['sha256'];verify_preserved(hashes);return hashes
    paths=[]
    for folder in ['data','analysis','analysis_v4','etl']:paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths+=list(ROOT.glob('*.zip'))+list(ROOT.glob('*.iml'));hashes={}
    for p in paths:
        if '__pycache__' in p.parts or p.name in NEW_SOURCES:continue
        if p.is_relative_to(MODEL_ROOT):continue
        if p.is_relative_to(DATA) and (p.name.startswith('future_') or (p.parent.name=='figures' and p.name.startswith('18_'))):continue
        hashes[str(p.relative_to(ROOT))]=digest(p)
    atomic_json(path,dict(status='RECORDED',files=len(hashes),sha256=hashes));return hashes

def verify_preserved(hashes=None):
    if hashes is None:hashes=json.loads((DATA/'future_demand_preservation_v4.json').read_text(encoding='utf-8'))['sha256']
    require(all((ROOT/p).exists() and digest(ROOT/p)==v for p,v in hashes.items()),'PRESERVATION_FAILED','기존 파일 해시 변경 감지')
    return len(hashes)


# CSV를 DataFrame 사전으로 읽고 명시 마감 또는 기존 생성범위·파일 해시 증빙을 연결해 frames,meta를 반환한다.
def read_csv_input(folder=ROOT/'data/oracle_v4',coverage_path=None):
    """파일 입력 어댑터. 코어에는 DataFrame 사전과 명시적인 완료 메타데이터를 전달한다."""
    folder=Path(folder);frames={t:pd.read_csv(folder/(t+'.csv'),encoding='utf-8-sig') for t in TABLES}
    if coverage_path is not None:
        meta=json.loads(Path(coverage_path).read_text(encoding='utf-8'));meta['metadata_file']=str(Path(coverage_path).resolve())
    else:
        proof=ROOT/'data/oracle_v4/reports/reproducibility.json'
        require(proof.exists(),'COMPLETENESS_UNKNOWN','수집 완료 범위 메타데이터가 필요합니다.')
        certified=json.loads(proof.read_text(encoding='utf-8'))
        require(certified.get('status')=='PASS' and all(digest(folder/(t+'.csv'))==certified['hashes'].get(t+'.csv') for t in TABLES),'COMPLETENESS_UNKNOWN','V4 인증 입력과 다릅니다. 신규 자료는 coverage JSON을 제공하세요.')
        audit=ROOT/'data/oracle_v3/reports/date_checks.csv';checks=pd.read_csv(audit)
        period=checks[(checks.file=='integrated/daily_demand.csv')&(checks.column=='date')]
        require(len(period)==1 and period[['shift_ok','weekday_ok','daily_counts_ok']].all().all(),'COMPLETENESS_UNKNOWN','기존 전체 생성 기간 증빙이 불완전합니다.')
        start=str(period.iloc[0].new_min);end=str(period.iloc[0].new_max)
        meta=dict(coverage={s:dict(complete_from=start,complete_through=end,incomplete_dates=[]) for s in ['orders','consumption']},data_policy=dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']),evidence=dict(kind='CERTIFIED_V4_FULL_SIMULATION',reproducibility_file=str(proof),reproducibility_sha256=digest(proof),range_audit_file=str(audit),range_audit_sha256=digest(audit),range_rule='V3 전체 일별 생성 범위+V4 동일 입력 5개 해시 인증. 마지막 주문 발생일을 종료일로 쓰지 않음'))
    meta['input_file_hashes']={t:digest(folder/(t+'.csv')) for t in TABLES};meta['input_directory']=str(folder.resolve())
    return frames,meta


# 필수 열·PK/FK·소속·양수 주문·비음수 소비를 검사하고 동일 농가·상품·일 주문을0.01kg 정수 단위로 합친다.
# 결과는 사건·소비·조합·출처 정책을 담은 사전이다. 실제 소비와 주문 목표를 서로 대체하지 않는다.
def normalize(frames,metadata):
    require(all(t in frames for t in TABLES),'INPUT_MISSING','필수 DataFrame 누락')
    f={t:frames[t].copy() for t in TABLES};farms=f['farms'];products=f['products'];o=f['orders'];items=f['order_items'];c=f['farm_daily_consumptions']
    columns={'farms':['farm_id','business_id'],'products':['product_id','business_id','product_code','product_name','feeding_stage'],'orders':['order_id','farm_id','ordered_at','order_status','data_source'],'order_items':['order_item_id','order_id','product_id','ordered_qty_kg'],'farm_daily_consumptions':['farm_id','product_id','usage_date','consumed_kg','data_source']}
    for t,cols in columns.items():require(set(cols).issubset(f[t]),'SCHEMA_INVALID',t+' 필수 컬럼 누락')
    for t,key in [('farms','farm_id'),('products','product_id'),('orders','order_id'),('order_items','order_item_id')]:require(f[t][key].notna().all() and f[t][key].is_unique,'DUPLICATE_OR_NULL_ID',t+' ID 중복/NULL')
    require(items.order_id.isin(o.order_id).all() and o.farm_id.isin(farms.farm_id).all() and items.product_id.isin(products.product_id).all(),'FK_INVALID','주문 FK 오류')
    owner=products.set_index('product_id').business_id;farm_owner=farms.set_index('farm_id').business_id
    policy=metadata.get('data_policy',dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']))
    selected=o[(o.order_status=='CONFIRMED')&o.data_source.isin(policy['order_sources'])].copy();selected['date']=pd.to_datetime(selected.ordered_at,errors='raise').dt.normalize()
    merged=selected.merge(items,on='order_id',validate='one_to_many');require(merged.farm_id.map(farm_owner).eq(merged.product_id.map(owner)).all(),'TENANT_MISMATCH','농가/주문 상품 사업자 불일치')
    require(np.isfinite(merged.ordered_qty_kg).all() and merged.ordered_qty_kg.gt(0).all(),'QUANTITY_INVALID','주문량은 유한 양수여야 합니다.')
    merged['cents']=(merged.ordered_qty_kg*100).round().astype('int64')
    require(np.allclose(merged.ordered_qty_kg*100,merged.cents,rtol=0,atol=1e-6),'QUANTITY_PRECISION','주문량은 센트 정밀도여야 합니다.')
    events=merged.groupby(['farm_id','product_id','date'],as_index=False).cents.sum();events['ordered_qty_kg']=events.cents/100
    c=c[c.data_source.isin(policy['consumption_sources'])].copy();c['date']=pd.to_datetime(c.usage_date,errors='raise').dt.normalize()
    require(not c.duplicated(['farm_id','product_id','date']).any(),'DUPLICATE_CONSUMPTION','소비 날짜/농가/상품 중복')
    require(c.farm_id.isin(farms.farm_id).all() and c.product_id.isin(products.product_id).all() and c.farm_id.map(farm_owner).eq(c.product_id.map(owner)).all(),'TENANT_MISMATCH','소비 FK/사업자 불일치')
    require(np.isfinite(c.consumed_kg).all() and c.consumed_kg.ge(0).all(),'QUANTITY_INVALID','소비량은 유한 비음수여야 합니다.')
    combos=farms[['farm_id','business_id']].merge(products[['product_id','business_id','product_code','product_name','feeding_stage']],on='business_id').sort_values(['business_id','product_id','farm_id']).reset_index(drop=True)
    require(len(combos)>0 and len(combos[['farm_id','product_id']].drop_duplicates())==len(combos),'SCOPE_INVALID','농가/상품 조합 오류')
    return dict(farms=farms,products=products,events=events,consumption=c,combos=combos,policy=policy,metadata=metadata)


# 전체 완료 범위에 사업자→농가상품 예외를 적용하고 첫 미완료일 전날까지 잘라 시작/끝/미완료 목록을 반환한다.
def coverage_for(metadata,source,row):
    coverage=metadata.get('coverage',{}).get(source)
    require(isinstance(coverage,dict),'COMPLETENESS_UNKNOWN',source+' 수집 완료 범위 없음')
    value=coverage.copy()
    for override in coverage.get('by_business',[]):
        if str(override['business_id'])==str(row.business_id):value.update(override)
    for override in coverage.get('by_farm_product',[]):
        if str(override['farm_id'])==str(row.farm_id) and str(override['product_id'])==str(row.product_id):value.update(override)
    require(value.get('complete_from') and value.get('complete_through'),'COMPLETENESS_UNKNOWN',source+' 시작/완료일을 확인할 수 없음')
    begin=pd.Timestamp(value['complete_from']).normalize();end=pd.Timestamp(value['complete_through']).normalize()
    require(end>=begin,'COVERAGE_INVALID',source+' 완료 범위 역전')
    incomplete=sorted(pd.Timestamp(d).normalize() for d in value.get('incomplete_dates',[]) if begin<=pd.Timestamp(d).normalize()<=end)
    if incomplete:end=min(end,incomplete[0]-pd.Timedelta(days=1))
    return begin,end,incomplete


# 모든 조합의 주문 마감과 연속 소비 관측의 공통 완료일을 고른다. 마지막 주문 발생일이 데이터 마감일인 것은 아니다.
# as_of는 그 공통 구간 안에서만 허용하고 최소30일 이력을 요구한다. 반환은 기준일·공통 시작일·선택 증빙이다.
def choose_origin(normalized,as_of=None):
    meta=normalized['metadata'];records=[];observations={key:set(g.date) for key,g in normalized['consumption'].groupby(['farm_id','product_id'])}
    starts=[];ends=[]
    for row in normalized['combos'].itertuples():
        ob,oe,oi=coverage_for(meta,'orders',row);cb,ce,ci=coverage_for(meta,'consumption',row)
        begin=max(ob,cb);end=min(oe,ce);require(end>=begin,'INPUT_INCOMPLETE','공통 완료 구간 없음',dict(farm_id=int(row.farm_id),product_id=int(row.product_id)))
        # 보수적으로 시작일부터 첫 내부 결측 전까지 연속 확보된 구간만 인증한다.
        expected=pd.date_range(begin,end);available=observations.get((row.farm_id,row.product_id),set());missing=[d for d in expected if d not in available]
        observed_end=min(end,missing[0]-pd.Timedelta(days=1)) if missing else end
        starts.append(begin);ends.append(observed_end)
        records.append(dict(business_id=int(row.business_id),farm_id=int(row.farm_id),product_id=int(row.product_id),complete_from=str(begin.date()),order_complete_through=str(oe.date()),consumption_declared_complete_through=str(ce.date()),verified_complete_through=str(observed_end.date()),missing_consumption_days=len(missing),first_missing_consumption_date=str(missing[0].date()) if missing else None,incomplete_order_dates=[str(d.date()) for d in oi],incomplete_consumption_dates=[str(d.date()) for d in ci]))
    start=max(starts);latest=min(ends);base=pd.Timestamp(as_of).normalize() if as_of is not None else latest
    require(start<=base<=latest,'REQUESTED_DATE_NOT_COMPLETE','요청 기준일은 공통 완료 구간에 있어야 합니다.',dict(start=str(start.date()),latest_complete=str(latest.date()),requested=str(base.date())))
    require((base-start).days+1>=30,'INSUFFICIENT_HISTORY','최소 30일의 연속 확인 자료가 필요합니다.')
    return base,start,dict(selection='explicit within completed range' if as_of is not None else 'minimum certified continuous completed end over every farm/product and both sources',latest_common_completed_date=str(latest.date()),selected_base_date=str(base.date()),history_from=str(start.date()),evidence=meta.get('evidence',{'kind':'CALLER_PROVIDED_COMPLETENESS_DECLARATION'}),completeness_by_combo=records,limitations='내부 결측 이후의 자료를 자동 연결하지 않음. 수집 완료 증명 없는 무주문일은 0으로 채우지 않음.')


# 확정된 시작~기준일만 배열로 옮겨 주문 없는 날은0, 소비는 NaN으로 시작한 뒤 결측이 없음을 확인한다. 배열·조합·자료지문을 반환한다.
def prepare(normalized,base,start):
    dates=pd.date_range(start,base);combos=normalized['combos'];indices={(r.farm_id,r.product_id):k for k,r in enumerate(combos.itertuples())};di={d:i for i,d in enumerate(dates)}
    demand=np.zeros((len(combos),len(dates)),dtype=float);cons=np.full_like(demand,np.nan)
    events=normalized['events'];inside=events[events.date.between(start,base)]
    for r in inside.itertuples():demand[indices[r.farm_id,r.product_id],di[r.date]]=r.ordered_qty_kg
    c=normalized['consumption'];c=c[c.date.between(start,base)]
    for r in c[['farm_id','product_id','date','consumed_kg']].itertuples(index=False):cons[indices[r.farm_id,r.product_id],di[r.date]]=r.consumed_kg
    require(np.isfinite(cons).all(),'INPUT_INCOMPLETE','자료 없는 소비 날짜는 0으로 채우지 않습니다.')
    data=dict(dates=dates,combos=combos,demand=demand,consumption=cons,products=normalized['products'],policy=normalized['policy'])
    hasher=hashlib.sha256();hasher.update(demand.tobytes());hasher.update(cons.tobytes());hasher.update(combos.to_csv(index=False).encode());hasher.update(str(base).encode());data['fingerprint']=hasher.hexdigest()
    return data


# 기존 RF-B의 순수 특징 정의를 재사용한다. 특징 이름/순서를 검사하며 원 연구의 학습 main은 호출하지 않는다.
def feature_adapter():
    # 검증된 순수 함수만 재사용하며 기존 학습 main/snapshot은 호출하지 않는다.
    spec=importlib.util.spec_from_file_location('operational39_feature_definition',ROOT/'analysis_v4/16_additional_common.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    require(module.FEATURES==FEATURES,'FEATURE_CONTRACT_MISMATCH','기존 RF-B 특징 계약 변경')
    return module.compute_base


# 날짜 원점마다 과거 특징을 농가 조합별로 쌓아 float32 배열로 반환한다. 특징 순서가 학습 모델 계약과 같아야 한다.
def base_features(data,origins):
    fn=feature_adapter();return np.array([fn(d,c,np.array(origins,dtype=int))[0] for d,c in zip(data['demand'],data['consumption'])],dtype=np.float32)

# 동일 과거 특징을 향후7일에 펼치고 요일·리드일·주기 위상만 바꾼다. 반환 행렬은 농가×원점×7일 순서다.
def expand(bases,origins,history_dates):
    hs=np.arange(1,H+1);out=[]
    for b in bases:
        x=np.repeat(b[:,None,:],H,axis=1)
        targets=history_dates[np.array(origins)]+pd.Timedelta(days=1)
        weekday=np.array([[(d+pd.Timedelta(days=int(h-1))).dayofweek for h in hs] for d in targets])
        x[:,:,10]=weekday;x[:,:,11]=hs
        period=np.maximum(1,np.floor(b[:,12]+.5));phase=(b[:,14,None]+hs)%period[:,None];phase[b[:,12]<0]=-1;x[:,:,16]=phase;out.append(x.reshape(-1,len(FEATURES)))
    result=np.concatenate(out).astype(np.float32);require(np.isfinite(result).all(),'FEATURE_INVALID','특징 NaN/무한대');return result


def scope_pairs(normalized):return {(int(r.business_id),int(r.product_id)) for r in normalized['products'].itertuples()}
# 완료된 모델 버전의 특징명·자료형·임계값 계약을 검사해 메타데이터와 버전 폴더를 반환한다.
def load_metadata(version=None,model_root=MODEL_ROOT):
    model_root=Path(model_root)
    if version is None:
        pointer=model_root/'latest.json';require(pointer.exists(),'MODEL_NOT_FOUND','운영 모델을 먼저 train 명령으로 학습하세요.');version=json.loads(pointer.read_text(encoding='utf-8'))['version']
    path=model_root/version/'metadata.json';require(path.exists(),'MODEL_NOT_FOUND','모델 버전 메타데이터 없음',dict(version=version))
    m=json.loads(path.read_text(encoding='utf-8'));require(m['status']=='COMPLETE','MODEL_INCOMPLETE','미완료 버전은 예측에 사용하지 않습니다.')
    require(m['features']==FEATURES and m['feature_dtype']=='float32' and m['feature_contract']==FEATURE_CONTRACT and m['threshold']==THRESHOLD,'FEATURE_CONTRACT_MISMATCH','운영 모델 특징/자료형/기준값 불일치')
    return m,model_root/version

# 분류기·양수 회귀기 파일을 해시로 확인하고 joblib으로 읽는다. 불일치 모델을 재학습으로 자동 보충하지 않는다.
def load_pair(entry,directory):
    models=[]
    for role in ['classifier','regressor']:
        item=entry[role];path=directory/item['file'];require(path.exists() and digest(path)==item['sha256'],'MODEL_INTEGRITY_FAILED','모델 파일 누락/해시 오류',dict(path=str(path)))
        estimator=joblib.load(path);require(estimator.n_features_in_==len(FEATURES),'FEATURE_CONTRACT_MISMATCH','학습 특징 개수 오류');models.append(estimator)
    return models


# 운영 학습에는 예측 기준일보다 앞선 확정 날짜만 허용해 training_to<forecast_base_date를 유지한다.
# inclusive_research는 별도 연구 비교용이며 운영 예측과 동일한 승인 범위로 취급하지 않는다.
def training_window(normalized,as_of=None,inclusive_research=False):
    """수집 확정 범위에서 실제 학습 가능한 연속 일자를 선택한다. 원본은 삭제하지 않는다."""
    forecast_base,start,selection=choose_origin(normalized,as_of)
    # choose_origin이 주문 마감과 모든 소비 관측의 연속 공통 구간을 먼저 검증한다.
    confirmed_dates=pd.date_range(start,forecast_base)
    allowed=confirmed_dates if inclusive_research else confirmed_dates[confirmed_dates<forecast_base]
    require(len(allowed)>=30+H,'INSUFFICIENT_TRAINING_TARGETS','기준일 이전 확정 이력과 7일 학습 정답이 부족합니다.')
    return forecast_base,allowed[-1],start,selection


# frames/meta에서 학습 구간을 정하고30일 특징 뒤7일 정답을 학습 종료일 안에서만 만든다. 완료 메타데이터를 반환한다.
# 분류는0/양수 전체, 조건부 회귀는 양수 y만 학습한다. 체크포인트는 자료·설정 서명과 모델 해시가 같을 때만 재사용한다.
def train(frames,metadata,model_root=MODEL_ROOT,resume_version=None,as_of=None,_inclusive_research=False):
    started=time.monotonic();normalized=normalize(frames,metadata)
    if _inclusive_research:
        require('validation_models' in Path(model_root).parts,'RESEARCH_ONLY','포함 학습은 별도 검증 모델 경로에서만 허용됩니다.')
    forecast_base,base,start,selection=training_window(normalized,as_of,_inclusive_research)
    data=prepare(normalized,base,start)
    origins=np.arange(29,len(data['dates'])-H);require(len(origins)>0,'INSUFFICIENT_TRAINING_TARGETS','30일 이력 이후 7일 정답 확보 필요')
    require(origins[-1]+H<len(data['dates']),'FUTURE_TRAINING_LABEL','학습 정답이 기준일을 넘습니다.')
    root=Path(model_root);root.mkdir(parents=True,exist_ok=True)
    version=resume_version or token('tsrfh_'+base.strftime('%Y%m%d'));directory=root/version;directory.mkdir(exist_ok=True)
    signature=hashlib.sha256((data['fingerprint']+json.dumps(PARAMS,sort_keys=True)+FEATURE_CONTRACT+str(forecast_base)+str(_inclusive_research)).encode()).hexdigest()
    progress_path=directory/'training_progress.json'
    if progress_path.exists():require(json.loads(progress_path.read_text(encoding='utf-8'))['signature']==signature,'RESUME_INPUT_CHANGED','재개 버전과 자료/설정 불일치')
    atomic_json(progress_path,dict(status='TRAINING',signature=signature,version=version,training_to=str(base.date())))
    origins=origins.astype(int);cache=base_features(data,origins);entries=[];runs=[];reload_checks=[]
    for (business,product),g in data['combos'].groupby(['business_id','product_id']):
        indices=g.index.to_numpy();x=expand(cache[indices],origins,data['dates']);y=np.concatenate([data['demand'][k,origins[:,None]+np.arange(1,H+1)].reshape(-1) for k in indices]);positive=y>0
        require(positive.any() and (~positive).any(),'TRAINING_CLASS_UNSUPPORTED','분류 0/1과 양수 회귀 표본이 모두 필요합니다.',dict(business_id=int(business),product_id=int(product)))
        entry=dict(business_id=int(business),product_id=int(product),farm_count=len(indices))
        for role,estimator,xx,yy in [('classifier',RandomForestClassifier(**PARAMS),x,positive.astype(int)),('regressor',RandomForestRegressor(**PARAMS),x[positive],y[positive])]:
            path=directory/f'b{business}_p{product}_{role}.joblib';info=path.with_suffix('.json');newly_fitted=False
            if path.exists() and info.exists():
                row=json.loads(info.read_text(encoding='utf-8'));require(row['signature']==signature and row['sha256']==digest(path),'RESUME_MODEL_MISMATCH','모델 체크포인트 불일치');estimator=joblib.load(path)
            else:
                t=time.monotonic();estimator.fit(xx,yy);before=estimator.predict(x[:min(70,len(x))])
                if role=='classifier':prob_before=estimator.predict_proba(x[:min(70,len(x))])
                tmp=path.with_suffix('.tmp');joblib.dump(estimator,tmp,compress=3);tmp.replace(path)
                loaded=joblib.load(path);after=loaded.predict(x[:min(70,len(x))]);require(np.allclose(before,after,atol=1e-8,rtol=0),'RELOAD_MISMATCH','모델 저장/재로딩 예측 차이')
                if role=='classifier':require(np.allclose(prob_before,loaded.predict_proba(x[:min(70,len(x))]),atol=1e-12,rtol=0),'RELOAD_MISMATCH','분류 확률 재로딩 차이')
                row=dict(signature=signature,business_id=int(business),product_id=int(product),role=role,rows=len(yy),features=len(FEATURES),elapsed_seconds=round(time.monotonic()-t,3),sha256=digest(path),file=path.name,**PARAMS);atomic_json(info,row);newly_fitted=True
            reload_checks.append(dict(business_id=int(business),product_id=int(product),role=role,status='PASS'))
            entry[role]=dict(file=path.name,sha256=digest(path),training_rows=len(yy));runs.append(row)
        entries.append(entry);atomic_json(progress_path,dict(status='TRAINING',signature=signature,version=version,completed_products=len(entries),runs=runs));print(json.dumps(dict(version=version,completed_products=len(entries),product_id=int(product))),flush=True)
    m=dict(status='COMPLETE',model_name=MODEL_NAME,version=version,created_at=now().isoformat(),training_from=str(start.date()),training_to=str(base.date()),first_training_target_date=str(data['dates'][origins[0]+1].date()),last_training_target_date=str(data['dates'][origins[-1]+H].date()),source_available_range=dict(from_date=str(start.date()),through_date=str(base.date())),training_origins=len(origins),training_data_policy=normalized['policy'],is_simulated=normalized['policy']==dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']),data_fingerprint=data['fingerprint'],source_metadata=metadata,completion_selection=selection,features=FEATURES,feature_dtype='float32',feature_contract=FEATURE_CONTRACT,threshold=THRESHOLD,trained_horizon=H,hyperparameters=PARAMS,missing_policy='완료 범위 미확인/소비 내부 결측을 0으로 대체하지 않음. 원 특징 정의의 주기 이력 미확보는 -1. 예측에는 최소30일 연속 자료 필요.',python=sys.version,versions=dict(numpy=np.__version__,pandas=pd.__version__,scikit_learn=sklearn.__version__,joblib=joblib.__version__),model_mapping=entries,model_count=len(runs),runs=runs,reload_checks=reload_checks,elapsed_seconds=round(time.monotonic()-started,3),evaluation_note='전체 확보 자료 재학습 운영 버전. 과거 연구 지표는 이 버전의 독립 평가 지표가 아님.')
    m.update(stage='39-1',forecast_base_at_training=str(forecast_base.date()),training_date_rule='training_to <= forecast_base_date (RESEARCH A ONLY)' if _inclusive_research else 'training_from <= training_to < forecast_base_date',research_only=bool(_inclusive_research),training_feature_max_date=str(data['dates'][origins[-1]].date()),training_array_last_date=str(data['dates'][-1].date()),actual_training_target_max_date=str(data['dates'][origins[-1]+H].date()),difference_from_stage39='기준일 자료는 운영 학습 입력/목표에서 제외. 예측 특징에는 유지.',code_sha256=digest(Path(__file__)))
    require(pd.Timestamp(m['training_from'])<=pd.Timestamp(m['training_to']) and (pd.Timestamp(m['training_to'])<=forecast_base if _inclusive_research else pd.Timestamp(m['training_to'])<forecast_base),'TRAINING_DATE_RULE_INVALID','실제 학습 날짜 조건 위반')
    atomic_json(directory/'metadata.json',m);atomic_json(progress_path,dict(status='COMPLETE',signature=signature,version=version,model_count=len(runs)));atomic_json(root/'latest.json',dict(version=version,status='COMPLETE'))
    return m


# 저장 모델을 읽어 현재까지의 특징으로만 향후 주문을 추론하고 농가/상품/주간 표와 증빙을 반환한다. fit을 호출하지 않는다.
# 출처 정책·지원 상품·학습 종료<기준일을 확인한다. p>=0.5이면 조건부 kg, 아니면0인 HARD 출력은 확정 거래가 아니다.
def predict(frames,metadata,version=None,model_root=MODEL_ROOT,as_of=None,horizon=H,_inclusive_research=False):
    """읽기 전용 예측. fit/train을 호출하지 않으며 모든 미래 actual은 입력에서 잘라낸다."""
    started=time.monotonic();m,directory=load_metadata(version,model_root);n=normalize(frames,metadata)
    mapping={(r['business_id'],r['product_id']):r for r in m['model_mapping']};missing=sorted(scope_pairs(n)-set(mapping))
    require(not missing,'MODEL_RETRAIN_REQUIRED','신규 사업자/상품 모델이 없습니다. 다른 상품 모델을 대용하지 않습니다.',dict(missing_pairs=missing))
    require(n['policy']==m['training_data_policy'],'SOURCE_POLICY_REVIEW_REQUIRED','모델 학습 출처와 입력 출처 정책이 다릅니다.')
    base,start,selection=choose_origin(n,as_of)
    research_allowed=_inclusive_research and m.get('research_only',False) and 'validation_models' in Path(model_root).parts
    require(not _inclusive_research or research_allowed,'RESEARCH_ONLY','포함 학습 검증 모델은 검증 경로에서만 호출 가능합니다.')
    require(pd.Timestamp(m['training_from'])<=pd.Timestamp(m['training_to']),'TRAINING_DATE_RULE_INVALID','학습 시작/종료일 역전')
    date_ok=pd.Timestamp(m['training_to'])<=base if research_allowed else pd.Timestamp(m['training_to'])<base
    require(date_ok,'MODEL_DATE_RULE_VIOLATION','운영 모델은 training_to < forecast_base_date를 만족해야 합니다.',dict(training_to=m['training_to'],forecast_base_date=str(base.date())))
    require(not m.get('research_only',False) or research_allowed,'RESEARCH_ONLY','검증용 모델은 운영 예측에 사용하지 않습니다.')
    require(1<=int(horizon)<=m['trained_horizon'],'HORIZON_UNSUPPORTED','저장 모델은 1~7일 직접 예측 계약입니다.')
    data=prepare(n,base,start);origin=len(data['dates'])-1;bases=base_features(data,[origin]);rows=[]
    for (business,product),g in data['combos'].groupby(['business_id','product_id']):
        indices=g.index.to_numpy();x=expand(bases[indices],np.array([origin]),data['dates']);clf,reg=load_pair(mapping[int(business),int(product)],directory)
        require(set(clf.classes_)=={0,1},'MODEL_CLASS_INVALID','분류 모델 클래스 계약 오류')
        prob=clf.predict_proba(x)[:,list(clf.classes_).index(1)].reshape(len(indices),H);quantity=np.maximum(reg.predict(x),0).reshape(len(indices),H)
        for j,k in enumerate(indices):
            combo=data['combos'].iloc[k];history=data['demand'][k];days=np.flatnonzero(history>0);raw=bases[k,0]
            for h in range(1,int(horizon)+1):
                rows.append(dict(business_id=int(business),farm_id=int(combo.farm_id),product_id=int(product),product_code=combo.product_code,product_name=combo.product_name,feeding_stage=combo.feeding_stage,forecast_base_date=base,forecast_date=base+pd.Timedelta(days=h),horizon_day=h,last_order_date=data['dates'][days[-1]] if len(days) else pd.NaT,mean_order_interval_days=float(raw[12]) if raw[12]>=0 else np.nan,recent_5_mean_order_kg=float(raw[15]),recent_7_mean_consumption_kg=float(raw[17]),recent_30_mean_consumption_kg=float(raw[18]),order_probability=float(prob[j,h-1]),predicted_order_occurs=bool(prob[j,h-1]>=THRESHOLD),conditional_quantity_kg=float(quantity[j,h-1]),predicted_kg=float(quantity[j,h-1]) if prob[j,h-1]>=THRESHOLD else 0.,model=MODEL_NAME,model_version=m['version'],model_training_to=m['training_to'],is_confirmed_order=False))
    farm=pd.DataFrame(rows);keys=['business_id','product_id','product_code','product_name','feeding_stage','forecast_base_date','forecast_date','horizon_day','model','model_version','model_training_to','is_confirmed_order']
    product=farm.groupby(keys,as_index=False).predicted_kg.sum();product['base_feed_code']=product.product_code.str.split('-').str[0];product['feed_type']=product.base_feed_code.map({'P001':'볏짚','P002':'배합사료','P003':'옥수수 사일리지'})
    require(product.feed_type.notna().all(),'FEED_TYPE_MAPPING_REQUIRED','알 수 없는 사료 코드: 입력 분류 계약을 제공/확장해야 합니다.')
    # 농가→사업자상품→주간 kg를 합산하고 세 수준 합계·키 유일성·유한 비음수 출력을 대조한다.
    weekly=product.groupby(['business_id','product_id','product_code','product_name','feed_type','feeding_stage','model','model_version','model_training_to','forecast_base_date'],as_index=False).predicted_kg.sum().rename(columns={'predicted_kg':'predicted_weekly_kg'});weekly['forecast_from']=base+pd.Timedelta(days=1);weekly['forecast_to']=base+pd.Timedelta(days=int(horizon))
    require(len(farm)==len(data['combos'])*int(horizon) and len(product)==len(data['products'])*int(horizon),'OUTPUT_SCOPE_INVALID','예측 행 수/범위 오류')
    require(np.isfinite(farm[['predicted_kg','conditional_quantity_kg','order_probability']]).all().all() and farm.predicted_kg.ge(0).all(),'PREDICTION_INVALID','예측 NaN/음수')
    require(not farm.duplicated(['farm_id','product_id','forecast_date']).any() and not product.duplicated(['business_id','product_id','forecast_date']).any(),'OUTPUT_DUPLICATE','예측 중복')
    require(abs(farm.predicted_kg.sum()-product.predicted_kg.sum())<1e-7 and abs(weekly.predicted_weekly_kg.sum()-product.predicted_kg.sum())<1e-7,'AGGREGATION_MISMATCH','합계 차이')
    oracle_ok=pd.Timestamp(m['training_to'])<base
    result=dict(status='PASS',farm=farm,product=product,weekly=weekly,model_metadata=m,selection=selection,forecast_base_date=str(base.date()),forecast_from=str((base+pd.Timedelta(days=1)).date()),forecast_to=str((base+pd.Timedelta(days=int(horizon))).date()),horizon=int(horizon),total_predicted_kg=float(product.predicted_kg.sum()),prediction_seconds=round(time.monotonic()-started,3),trained_during_prediction=False,Oracle_mapping_status='DATE_RULE_COMPATIBLE_NOT_INSERTED' if oracle_ok else 'BLOCKED_TRAINING_TO_EQUALS_FORECAST_BASE_DATE',Oracle_mapping_note='HWP는 training_to < forecast_base_date. equality를 허위 날짜로 바꾸지 않음.',new_future_accuracy_metrics=None)
    return result
