# 학습 안내: 37-2~4가 같은 과거 특징·주기 기준예측·평가 구조를 재사용하도록 연결한다.
# 학습 관점: 후행 창 / 표본 간격 분산 / 특징 캐시 해시 / 분류·잔차 공통입력.
"""37-2~37-4 공통 어댑터. 기존 37-1 코드/모델은 수정하거나 재학습하지 않는다."""
from pathlib import Path
import importlib.util,json,hashlib,time,warnings
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import mean_absolute_error,mean_squared_error

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data/processed_v4';WORK=DATA/'additional_models_work_v4';WORK.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('additional_prior371',ROOT/'analysis_v4/16_1_extended_rf_forecast.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
FEATURES=prior.VARIANTS['RF-B'];H=prior.HORIZON;PARAMS=prior.PARAMS.copy()
NAMES={'16_additional_common.py','16_3_two_stage_rf_forecast.py','16_4_hybrid_forecast.py','16_5_farm_stock_depletion_analysis.py'}
PREFIXES=('additional_models_','two_stage_rf_','hybrid_','farm_stock_depletion_')

def save(d,name):prior.save(d,name)
def read(name,folder=DATA,**kw):return prior.read(folder,name,**kw)
def write_json(name,data):
    path=DATA/name;tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def snapshot():
    path=DATA/'additional_models_preservation_v4.json'
    if path.exists():
        state=json.loads(path.read_text(encoding='utf-8'));verify_protection(state['sha256']);return state['sha256']
    files=[]
    for folder in ['data','analysis','analysis_v4','etl']:files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    files.extend(ROOT.glob('*.zip'));hashes={}
    for p in files:
        if '__pycache__' in p.parts or p.name in NAMES:continue
        if p.is_relative_to(DATA) and (p.name.startswith(PREFIXES) or (p.parent.name=='figures' and p.name.startswith(('16_3_','16_4_','16_5_')))):continue
        hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    write_json(path.name,dict(status='RECORDED',files=len(hashes),sha256=hashes));return hashes

def verify_protection(hashes=None):
    if hashes is None:hashes=json.loads((DATA/'additional_models_preservation_v4.json').read_text(encoding='utf-8'))['sha256']
    assert all((ROOT/p).exists() and hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==v for p,v in hashes.items()),'기존 파일 변경 감지'
    return len(hashes)

# 입력과 선행 소스 바이트 해시를 캐시 서명에 포함한다. 주석만 바뀌어도 이 연구 캐시는 예전 서명과 달라질 수 있다.
def source_signature():
    paths=[ROOT/'analysis_v4/16_1_extended_rf_forecast.py',ROOT/'analysis_v4/16_farm_cycle_forecast.py']
    paths += [prior.ORACLE/(n+'.csv') for n in ['farms','products','orders','order_items','farm_daily_consumptions']]
    paths += [DATA/(n+'.csv') for n in ['daily_demand_v4','train_demand_v4','test_demand_v4']]
    return hashlib.sha256(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},sort_keys=True).encode()).hexdigest()

# values에서 길이window의 후행 창을 구성해 결측 제외 평균 또는 기본 ddof=0 표준편차 배열을 반환한다.
def rolling(values,window,stat):
    windows=np.lib.stride_tricks.sliding_window_view(values,window)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        if stat=='mean':return np.nanmean(windows,axis=1)
        return np.nanstd(windows,axis=1)

# 주문 d·소비 c·원점 인덱스로21개 RF-B 특징과7일 주기 예측 배열을 반환한다. 각 특징은 해당 원점 이하에서 구한다.
# 간격 분산은 (제곱합-합²/n)/(n-1)의 누계식으로 계산하며 반올림 오차의 음수 분산은0으로 제한한다.
def compute_base(d,c,origins):
    b=np.zeros((len(origins),len(FEATURES)),dtype=np.float32);cycle=np.zeros((len(origins),H),dtype=np.float64)
    for j,lag in enumerate([1,3,7,14,30]):b[:,j]=d[origins-lag+1]
    for j,w in enumerate([7,14,30],5):b[:,j]=rolling(d,w,'mean')[origins-w+1]
    b[:,8]=rolling(d,7,'std')[origins-6];b[:,9]=rolling(d,30,'std')[origins-29]
    days=np.flatnonzero(d>0);q=d[days];stops=np.searchsorted(days,origins,side='right');has=stops>0
    last=np.full(len(origins),-1,dtype=int);last[has]=days[stops[has]-1]
    intervals=np.diff(days);counts=np.maximum(stops-1,0);cs=np.r_[0,np.cumsum(intervals)];sq=np.r_[0,np.cumsum(intervals.astype(float)**2)]
    mean=np.full(len(origins),-1.);good=counts>0;mean[good]=cs[counts[good]]/counts[good]
    std=np.zeros(len(origins));v=counts>1;std[v]=np.sqrt(np.maximum(0,(sq[counts[v]]-cs[counts[v]]**2/counts[v])/(counts[v]-1)))
    recent=np.array([q[max(0,n-5):n].mean() if n else 0. for n in stops])
    elapsed=np.where(has,origins-last,-1)
    b[:,12]=mean;b[:,13]=std;b[:,14]=elapsed;b[:,15]=recent
    m7=rolling(c,7,'mean')[origins-6];m30=rolling(c,30,'mean')[origins-29]
    n30=np.isfinite(np.lib.stride_tricks.sliding_window_view(c,30)).sum(axis=1)[origins-29]
    s30=rolling(c,30,'std')[origins-29]
    b[:,17]=np.where(np.isfinite(m7),m7,-1);b[:,18]=np.where(np.isfinite(m30),m30,-1);b[:,19]=np.where(np.isfinite(s30),s30,-1)
    # 센트 정수 누계로 같은 정의의 합을 안정적으로 계산한다.
    # 소비를 누계 계산할 때 임시0을 쓰더라도 별도 missing 누계로 구간 결측을 검사해 미확보 누적 특징을-1로 남긴다.
    cumul=np.r_[0,np.cumsum(np.nan_to_num(c)*100).round()];missing=np.r_[0,np.cumsum(~np.isfinite(c))]
    after=np.maximum(0,last+1);acc=(cumul[origins+1]-cumul[after])/100
    acc[missing[origins+1]-missing[after]>0]=-1;b[:,20]=acc
    period=np.maximum(1,np.floor(mean+.5)).astype(int)
    qty=np.where(n30>=7,m30*mean,recent)
    for hi in range(1,H+1):
        due=good&(((elapsed+hi)%period)==0)
        cycle[:,hi-1]=np.where(due,qty,0)
    return b,cycle

# 원본 서명을 확인한 캐시를 읽거나 생성하고 기존 Farm Cycle B 평가 예측과 일치를 대조해 ctx·특징·기준예측·분리 인덱스를 반환한다.
def load_shared():
    snapshot();ctx=prior.load_data();signature=source_signature();meta=WORK/'cache_metadata.json'
    origins=np.concatenate([ctx['train_origins'],ctx['eval_origins']]);split=len(ctx['train_origins'])
    if meta.exists():
        assert json.loads(meta.read_text(encoding='utf-8'))['signature']==signature,'특징 캐시 원본 변경 감지'
    else:
        print('RF-B 공통 특징/과거 Farm Cycle B 기준예측을 1회 구성',flush=True)
        bases=np.zeros((len(ctx['combos']),len(origins),len(FEATURES)),dtype=np.float32)
        cycle=np.zeros((len(ctx['combos']),len(origins),H),dtype=np.float64)
        for k in range(len(ctx['combos'])):
            bases[k],cycle[k]=compute_base(ctx['demand'][k],ctx['consumption'][k],origins)
        assert np.isfinite(bases).all() and np.isfinite(cycle).all() and (cycle>=0).all()
        # 임의 수치를 선택하지 않고 모든 조합의 첫/중간/마지막 기준일을 기존 정의와 대조한다.
        maxdiff=0.
        for oi in [0,split-1,split,split+len(ctx['eval_origins'])//2,len(origins)-1]:
            for k in range(len(ctx['combos'])):
                old=prior.origin_base(ctx,k,int(origins[oi]))[:len(FEATURES)]
                maxdiff=max(maxdiff,float(np.max(np.abs(old-bases[k,oi]))))
                assert np.allclose(old,bases[k,oi],rtol=1e-6,atol=1e-3)
        np.save(WORK/'base_features.npy',bases);np.save(WORK/'cycle_b_predictions.npy',cycle)
        meta.write_text(json.dumps(dict(signature=signature,features=FEATURES,origins=origins.tolist(),split=split,max_reference_difference=maxdiff),ensure_ascii=False,indent=2),encoding='utf-8')
    base=np.load(WORK/'base_features.npy',mmap_mode='r');cycle=np.load(WORK/'cycle_b_predictions.npy',mmap_mode='r')
    # 평가 Farm Cycle B 기준예측은 기존 저장 결과와 같은지 확인한다.
    aggregate=np.zeros((len(ctx['eval_origins']),len(ctx['pids']),H))
    for p,indices in ctx['groups'].items():aggregate[:,ctx['pi'][p],:]=cycle[indices,split:,:].sum(axis=0)
    result,_=prior.result_frame(ctx,aggregate,'Farm Cycle B');old=read('farm_cycle_forecast_results_v4',parse_dates=['origin_date','forecast_date']);old=old[old.model=='Farm Cycle B']
    key=['business_id','product_id','origin_date','forecast_date','horizon_day'];joined=result.merge(old,on=key,suffixes=('_new','_old'),validate='one_to_one')
    assert len(joined)==len(old) and np.allclose(joined.predicted_kg_new,joined.predicted_kg_old,rtol=0,atol=1e-8)
    return ctx,base,cycle,split,signature

# 원점 이력을7일에 복제하고 대상 요일·리드일·주기 위상만 바꿔2차원 특징 행렬을 반환한다.
def expanded(base,origins,ctx):
    x=np.repeat(np.array(base)[:,None,:],H,axis=1);hs=np.arange(1,H+1)
    dates=ctx['dates'].to_numpy()[origins[:,None]+hs]
    x[:,:,10]=pd.DatetimeIndex(dates.ravel()).day_of_week.to_numpy().reshape(dates.shape);x[:,:,11]=hs
    period=np.maximum(1,np.floor(x[:,0,12]+.5));phase=(x[:,0,14,None]+hs)%period[:,None];phase[x[:,0,12]<0]=-1;x[:,:,16]=phase
    return x.reshape(-1,len(FEATURES))

# 선택 농가의 X·향후 실제 y·과거 기준예측 b를 같은 순서로 결합한다. Hybrid에는 기준예측 kg와 발생 신호를 추가한다.
def design(ctx,indices,origins,base,cycle,hybrid=False):
    xs=[];ys=[];bs=[]
    for k in indices:
        x=expanded(base[k],origins,ctx);b=np.array(cycle[k]).reshape(-1)
        if hybrid:x=np.column_stack([x,b,(x[:,16]==0)&(x[:,12]>0)]).astype(np.float32)
        xs.append(x);ys.append(ctx['demand'][k,origins[:,None]+np.arange(1,H+1)].reshape(-1));bs.append(b)
    return np.concatenate(xs),np.concatenate(ys),np.concatenate(bs)

# 미래 주문/소비를 변조해도 원점 특징·주기 기준예측이 같은지 확인하는 검증용 X를 반환한다.
def mutation_design(ctx,indices,origins,hybrid=False):
    xs=[]
    for k in indices:
        rows=[];baselines=[]
        for o in origins:
            d=ctx['demand'][k].copy();c=ctx['consumption'][k].copy()
            d[o+1:]=1e12;c[o+1:]=np.nan
            altered,baseline=compute_base(d,c,np.array([o]))
            original,original_baseline=compute_base(ctx['demand'][k],ctx['consumption'][k],np.array([o]))
            assert np.array_equal(altered,original) and np.array_equal(baseline,original_baseline)
            rows.append(altered[0]);baselines.extend(baseline[0])
        x=expanded(np.array(rows),np.array(origins),ctx)
        if hybrid:
            baseline=np.array(baselines);x=np.column_stack([x,baseline,(x[:,16]==0)&(x[:,12]>0)])
        xs.append(x)
    return np.concatenate(xs)

# 서명이 일치하는 joblib 모델이 있으면 재사용하고 없으면 전달된 estimator를fit·저장한다. 반환은 모델과 학습기록이다.
def fitted(estimator,path,x,y,signature,run,role):
    info=path.with_suffix('.json')
    if path.exists():
        assert json.loads(info.read_text(encoding='utf-8'))['signature']==signature
        return joblib.load(path),json.loads(info.read_text(encoding='utf-8'))
    start=time.monotonic();estimator.fit(x,y);joblib.dump(estimator,path,compress=3)
    data=dict(signature=signature,role=role,rows=len(y),features=x.shape[1],elapsed_seconds=round(time.monotonic()-start,3),**run,**PARAMS)
    info.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');return estimator,data

def probe_indices(ctx):return [0,len(ctx['eval_origins'])//2,len(ctx['eval_origins'])-1]
# 첫/중간/마지막 원점의 변조 특징을 캐시해 여러 모델이 같은 누수 검사를 사용하게 한다.
def probe_x(ctx,indices,base,split,hybrid=False,cycle=None):
    positions=probe_indices(ctx);origins=ctx['eval_origins'][positions]
    # 한 번만 만든 변조 특징을 캐시하고 모든 새 모델에 같은 검사를 적용한다.
    path=WORK/('mutated_hybrid_features.npy' if hybrid else 'mutated_rf_features.npy')
    if not path.exists():
        allx=mutation_design(ctx,np.arange(len(ctx['combos'])),origins,hybrid);np.save(path,allx)
    cached=np.load(path,mmap_mode='r').reshape(len(ctx['combos']),len(positions)*H,-1)
    return np.concatenate([cached[k] for k in indices]),positions

# 상품별 예측 표와 지표를 만들고 sklearn로 별도 재계산한 MAE·RMSE·7일합 MAE·Bias와 대조한다.
def finish_results(ctx,aggregates,filename,metric_filename):
    rs=[];ms=[]
    for model,pred in aggregates.items():
        r,m=prior.result_frame(ctx,pred,model);rs.append(r);ms.append(m)
    result=pd.concat(rs,ignore_index=True);metric=pd.concat(ms,ignore_index=True);prior.validate_result(ctx,result)
    save(result,filename);save(metric,metric_filename)
    # 지표는 저장 전과 별도의 sklearn 함수로 독립 계산한다.
    for key,g in result.groupby(['business_id','product_id','model']):
        row=metric.set_index(['business_id','product_id','model']).loc[key];weekly=g.groupby('origin_date')[['actual_kg','predicted_kg']].sum()
        values=[mean_absolute_error(g.actual_kg,g.predicted_kg),np.sqrt(mean_squared_error(g.actual_kg,g.predicted_kg)),mean_absolute_error(weekly.actual_kg,weekly.predicted_kg),float((g.predicted_kg-g.actual_kg).mean())]
        assert np.allclose(values,row[['MAE','RMSE','MAE_7days','Bias']].astype(float),rtol=0,atol=1e-8)
    return result,metric

# 사업자/단계/사료의 수요를 먼저 합산하고 지표를 계산한다. 상품별 지표 평균과 다른 집계 정의다.
def grouped_metrics(result,ctx):
    info=ctx['products'].set_index('product_id');frames=[]
    for level in ['business','feeding_stage','base_feed']:
        d=result.copy()
        if level=='business':d['group']=d.business_id.astype(str)
        elif level=='feeding_stage':d['group']=d.product_id.map(info.feeding_stage)
        else:d['group']=d.product_id.map(ctx['mapping'].set_index('new_product_id').old_product_code)
        d=d.groupby(['model','group','origin_date','forecast_date','horizon_day'],as_index=False)[['actual_kg','predicted_kg']].sum()
        for (model,group),g in d.groupby(['model','group']):
            weekly=g.groupby('origin_date')[['actual_kg','predicted_kg']].sum()
            frames.append(dict(level=level,group=group,model=model,MAE=mean_absolute_error(g.actual_kg,g.predicted_kg),RMSE=np.sqrt(mean_squared_error(g.actual_kg,g.predicted_kg)),MAE_7days=mean_absolute_error(weekly.actual_kg,weekly.predicted_kg),Bias=float((g.predicted_kg-g.actual_kg).mean())))
    return pd.DataFrame(frames)

def markdown(d):
    lines=['| '+' | '.join(map(str,d.columns))+' |','| '+' | '.join(['---']*len(d.columns))+' |']
    for r in d.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v,float) else str(v) for v in r)+' |')
    return '\n'.join(lines)
