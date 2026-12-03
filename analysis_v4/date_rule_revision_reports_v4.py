"""39-1 전용 검증·비교 그래프·한국어 보고서. 기존 결과는 읽기만 한다."""
from pathlib import Path
from unittest.mock import patch
import copy,json,time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import operational_forecast_v4 as e
import date_rule_revision_v4 as r

OUT=r.OUT

def md(df):
    cols=df.columns
    lines=['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']
    for row in df.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{x:,.6f}' if isinstance(x,float) else str(x) for x in row)+' |')
    return '\n'.join(lines)

def validate():
    started=time.monotonic();checks=[]
    def ok(name,condition,detail=''):
        assert bool(condition),(name,detail);checks.append(dict(check=name,status='PASS',detail=str(detail)))
    def error(name,fn,code):
        try:fn()
        except e.ForecastError as exc:ok(name,exc.code==code,exc.result())
        else:raise AssertionError(name+' 거부되지 않음')
    from test_operational_forecast_v4 import fixture
    for end in ['2026-11-21','2026-12-01','2026-04-30','2026-12-31','2028-02-28','2028-02-29']:
        frames,meta=fixture(end);n=e.normalize(frames,meta);base,cut,start,_=e.training_window(n)
        ok('동적 기준일/엄격 학습/7일 '+end,base==pd.Timestamp(end) and cut<base and pd.date_range(base+pd.Timedelta(days=1),periods=7)[-1]==base+pd.Timedelta(days=7))
    frames,meta=fixture('2026-12-01');n=e.normalize(frames,meta)
    ok('수집 마감과 마지막 주문 사건 구분',e.choose_origin(n)[0]>pd.to_datetime(frames['orders'].ordered_at).max())
    incomplete=copy.deepcopy(meta);incomplete['coverage']['orders']['incomplete_dates']=['2026-12-01']
    bn=e.normalize(frames,incomplete);base,cut,_,_=e.training_window(bn)
    ok('기준일 미확정은 마지막 확정일로 이동',base==pd.Timestamp('2026-11-30') and cut<pd.Timestamp('2026-11-30'))
    incomplete=copy.deepcopy(meta);incomplete['coverage']['consumption']['incomplete_dates']=['2026-11-30']
    bn=e.normalize(frames,incomplete);base,cut,_,_=e.training_window(bn)
    ok('전날 미확정은 학습에서 제외/연속 완료일 축소',base==pd.Timestamp('2026-11-29') and cut<pd.Timestamp('2026-11-30'))
    error('미확정 뒤 기준일 강제 지정 거부',lambda:e.training_window(bn,'2026-12-01'),'REQUESTED_DATE_NOT_COMPLETE')
    unknown=copy.deepcopy(meta);unknown.pop('coverage');error('확정 근거 없는 입력 거부',lambda:e.training_window(e.normalize(frames,unknown)),'COMPLETENESS_UNKNOWN')
    missing={k:v.copy() for k,v in frames.items()};missing['farm_daily_consumptions']=missing['farm_daily_consumptions'].iloc[:-1]
    ok('소비 누락을 0으로 간주하지 않음',e.choose_origin(e.normalize(missing,meta))[0]==pd.Timestamp('2026-11-30'))
    ok('확정 무주문일은 실제 0인 조밀 주문 입력',(e.prepare(n,pd.Timestamp('2026-12-01'),pd.Timestamp(meta['coverage']['orders']['complete_from']))['demand']==0).any())
    short,sm=fixture('2026-12-01',days=30);error('학습 30일 이력+7일 정답 부족',lambda:e.training_window(e.normalize(short,sm)),'INSUFFICIENT_TRAINING_TARGETS')
    duplicate={k:v.copy() for k,v in frames.items()};duplicate['orders']=pd.concat([duplicate['orders'],duplicate['orders'].iloc[[0]]]);error('중복 주문 PK 거부',lambda:e.normalize(duplicate,meta),'DUPLICATE_OR_NULL_ID')
    frames,meta=e.read_csv_input();n=e.normalize(frames,meta);base,cut,start,_=e.training_window(n);model,directory=e.load_metadata()
    old_version=json.loads((r.OLD_ROOT/'latest.json').read_text(encoding='utf-8'))['version'];old,_=e.load_metadata(old_version,r.OLD_ROOT)
    ok('기준일/예측기간 유지',str(base.date())=='2026-11-21' and str((base+pd.Timedelta(days=1)).date())=='2026-11-22' and str((base+pd.Timedelta(days=7)).date())=='2026-11-28')
    ok('실제 학습 범위/목표/메타데이터 일치',pd.Timestamp(model['training_to'])==cut and pd.Timestamp(model['actual_training_target_max_date'])==cut and pd.Timestamp(model['training_array_last_date'])==cut and pd.Timestamp(model['training_feature_max_date'])<cut<base)
    ok('새 54개 모델과 버전 분리',model['model_count']==2*len(n['products']) and directory.parent!=r.OLD_ROOT and model['version']!=old_version)
    ok('특징/자료형/설정/임계값 유지',model['features']==old['features'] and model['feature_dtype']==old['feature_dtype'] and model['hyperparameters']==old['hyperparameters'] and model['threshold']==old['threshold']==.5)
    ok('모든 모델 저장 재로딩 일치',len(model['reload_checks'])==model['model_count'] and all(x['status']=='PASS' for x in model['reload_checks']))
    train=e.prepare(n,cut,start);forecast=e.prepare(n,base,start)
    ok('학습 데이터만 제한/원본 보존',train['dates'][-1]<forecast['dates'][-1] and len(frames['farm_daily_consumptions'])==len(n['consumption']))
    mutated={k:v.copy(deep=True) for k,v in frames.items()};mask=pd.to_datetime(mutated['farm_daily_consumptions'].usage_date).dt.normalize().eq(base)
    mutated['farm_daily_consumptions'].loc[mask,'consumed_kg']+=100
    nm=e.normalize(mutated,meta);tm=e.prepare(nm,cut,start);fm=e.prepare(nm,base,start)
    ok('기준일 자료 변조는 학습 입력에 미반영',tm['fingerprint']==train['fingerprint'])
    fn=e.feature_adapter();features=fn(forecast['demand'][0],forecast['consumption'][0],np.array([len(forecast['dates'])-1]))[0];changed=fn(fm['demand'][0],fm['consumption'][0],np.array([len(fm['dates'])-1]))[0]
    ok('기준일 확정 소비는 예측 특징에 실제 반영',not np.allclose(features[:,17:21],changed[:,17:21]) and np.isclose(features[0,17],forecast['consumption'][0,-7:].mean(),atol=1e-3))
    ok('기준일 주문량은 lag_1에 유지',np.isclose(features[0,0],forecast['demand'][0,-1],atol=1e-3))
    hashes={str(p):e.digest(p) for p in directory.rglob('*') if p.is_file()};hashes[str(directory.parent/'latest.json')]=e.digest(directory.parent/'latest.json')
    with patch.object(e.RandomForestClassifier,'fit',side_effect=AssertionError('predict fit 금지')),patch.object(e.RandomForestRegressor,'fit',side_effect=AssertionError('predict fit 금지')):
        first=e.predict(frames,meta);second=e.predict(frames,meta)
        ok('재학습 없는 반복 예측 일치',np.allclose(first['farm'].predicted_kg,second['farm'].predicted_kg,atol=1e-8,rtol=0))
        error('기존 동일일 학습 모델 사용 차단',lambda:e.predict(frames,meta,old_version,r.OLD_ROOT),'MODEL_DATE_RULE_VIOLATION')
        error('신규 모델도 학습 종료일과 같은 기준일 거부',lambda:e.predict(frames,meta,as_of=str(cut.date())),'MODEL_DATE_RULE_VIOLATION')
        future={k:v.copy(deep=True) for k,v in frames.items()};order=future['orders'].iloc[[0]].copy();item=future['order_items'].iloc[[0]].copy();oid=int(future['orders'].order_id.max())+1
        order['order_id']=oid;order['ordered_at']=base+pd.Timedelta(days=2);item['order_id']=oid;item['order_item_id']=int(future['order_items'].order_item_id.max())+1;item['ordered_qty_kg']=1e9
        future['orders']=pd.concat([future['orders'],order],ignore_index=True);future['order_items']=pd.concat([future['order_items'],item],ignore_index=True)
        consumer=future['farm_daily_consumptions'].iloc[[0]].copy();consumer['usage_date']=base+pd.Timedelta(days=3);consumer['consumed_kg']=1e9
        if 'consumption_id' in consumer:consumer['consumption_id']=int(future['farm_daily_consumptions'].consumption_id.max())+1
        future['farm_daily_consumptions']=pd.concat([future['farm_daily_consumptions'],consumer],ignore_index=True)
        changed=e.predict(future,meta)
        ok('미래 자료 변조/삭제 전후 예측 불변',np.allclose(first['farm'][['order_probability','conditional_quantity_kg','predicted_kg']],changed['farm'][['order_probability','conditional_quantity_kg','predicted_kg']],atol=1e-8,rtol=0))
        shifted={k:v.copy(deep=True) for k,v in frames.items()};shift=(pd.Timestamp('2026-12-01')-base).days
        for col in ['ordered_at','expected_delivery_date']:
            if col in shifted['orders']:shifted['orders'][col]=pd.to_datetime(shifted['orders'][col])+pd.Timedelta(days=shift)
        shifted['farm_daily_consumptions']['usage_date']=pd.to_datetime(shifted['farm_daily_consumptions'].usage_date)+pd.Timedelta(days=shift)
        sm=copy.deepcopy(meta)
        for source in ['orders','consumption']:
            for col in ['complete_from','complete_through']:sm['coverage'][source][col]=str((pd.Timestamp(sm['coverage'][source][col])+pd.Timedelta(days=shift)).date())
        sm['evidence']={'kind':'IN_MEMORY_DATE_TEST_NOT_OPERATIONAL_DATA'};advanced=e.predict(shifted,sm)
        ok('12월1일 새 완료일 저장 모델 재사용/12월2~8일 예측',advanced['forecast_base_date']=='2026-12-01' and advanced['forecast_from']=='2026-12-02' and advanced['forecast_to']=='2026-12-08' and advanced['model_metadata']['version']==model['version'])
    ok('예측 중 저장 모델/포인터 불변',all(e.digest(Path(p))==h for p,h in hashes.items()))
    farm=first['farm'];product=first['product'];weekly=first['weekly']
    ok('농가/상품 행 수 동적 검증',len(farm)==len(n['combos'])*7 and len(product)==len(n['products'])*7)
    ok('예측일은 기준일 다음 날부터 연속7일',pd.DatetimeIndex(sorted(product.forecast_date.unique())).equals(pd.date_range(base+pd.Timedelta(days=1),periods=7)))
    ok('미래 실제량 없는 신규 정확도 미계산',first['new_future_accuracy_metrics'] is None)
    ok('예측 NaN/음수 없음',np.isfinite(farm[['predicted_kg','conditional_quantity_kg','order_probability']]).all().all() and farm.predicted_kg.ge(0).all())
    ok('중복/연속7일 검증',not farm.duplicated(['farm_id','product_id','forecast_date']).any() and farm.groupby(['farm_id','product_id']).forecast_date.nunique().eq(7).all())
    ok('Hard 임계값 0.5 실제 적용',np.allclose(farm.predicted_kg,np.where(farm.order_probability>=.5,farm.conditional_quantity_kg,0),atol=1e-8,rtol=0))
    grouped=farm.groupby(['business_id','product_id','forecast_date']).predicted_kg.sum();pg=product.set_index(['business_id','product_id','forecast_date']).predicted_kg
    ok('농가→상품/일별→주간 합계',np.allclose(grouped.sort_index(),pg.sort_index(),atol=1e-8,rtol=0) and abs(product.predicted_kg.sum()-weekly.predicted_weekly_kg.sum())<1e-7)
    ok('실제 날짜 호환성/실제 적재와 구분',first['Oracle_mapping_status']=='DATE_RULE_COMPATIBLE_NOT_INSERTED' and pd.Timestamp(model['training_from'])<=cut<base)
    study=pd.read_csv(OUT/'historical_paired_predictions_39_1.csv',parse_dates=['origin_date','forecast_date']);plan=json.loads((OUT/'historical_comparison_plan_39_1.json').read_text(encoding='utf-8'))
    ok('사전 선정 시점/전체 상품/동일 대상 대응 검증',set(study.origin_date.dt.strftime('%Y-%m-%d'))==set(plan['origins']) and len(study)==len(plan['origins'])*len(n['products'])*7*2 and not study.duplicated(['arm','origin_date','product_id','forecast_date']).any())
    a=study[study.arm=='A'].set_index(['origin_date','product_id','forecast_date']);b=study[study.arm=='B'].set_index(['origin_date','product_id','forecast_date'])
    ok('A/B 동일 실제값 및 대상일',a.index.equals(b.index) and np.allclose(a.actual_kg,b.actual_kg,rtol=0,atol=0))
    daily=pd.read_csv(e.DATA/'daily_demand_v4.csv',parse_dates=['date'])
    truth=study[study.arm=='A'].merge(daily[['business_id','product_id','date','demand_kg']],left_on=['business_id','product_id','forecast_date'],right_on=['business_id','product_id','date'],how='left',validate='many_to_one')
    ok('과거 비교 실제량과 기존 V4 일별 수요 일치',truth.demand_kg.notna().all() and np.allclose(truth.actual_kg,truth.demand_kg,rtol=0,atol=1e-7))
    roots=list((OUT/'validation_models').glob('*/*/*/metadata.json'))
    ok('대응 검증 모델 수/범위',len(roots)==len(plan['origins'])*2 and sum(json.loads(p.read_text(encoding='utf-8'))['model_count'] for p in roots)==len(plan['origins'])*len(n['products'])*4)
    for path in roots:
        m=json.loads(path.read_text(encoding='utf-8'));o=pd.Timestamp(m['forecast_base_at_training']);t=pd.Timestamp(m['training_to']);arm=path.parents[1].name
        ok('과거 '+str(o.date())+' '+arm+' 실제 학습 상한',pd.Timestamp(m['actual_training_target_max_date'])==t and (t==o if arm=='A' else t<o))
    apath=next(p for p in roots if p.parents[1].name=='A');am=json.loads(apath.read_text(encoding='utf-8'))
    error('연구용 A 모델의 운영 경로 사용 차단',lambda:e.predict(frames,meta,am['version'],apath.parents[1],str((pd.Timestamp(am['forecast_base_at_training'])+pd.Timedelta(days=1)).date())),'RESEARCH_ONLY')
    protected=r.preserved();ok('기존 데이터/39모델/결과/보고서/ZIP 해시 보존',protected==len(json.loads((OUT/'preservation_before.json').read_text(encoding='utf-8'))['sha256'])-2,str(protected))
    figs=list((OUT/'figures').glob('39_1_*.png'));ok('비교 그래프8개 생성',len(figs)==8)
    from PIL import Image
    for path in figs:
        with Image.open(path) as img:img.verify()
    ok('그래프 PNG 무결성',True)
    r.save(pd.DataFrame(checks),OUT/'validation_checks_39_1.csv')
    result=dict(status='PASS',checks=len(checks),failed=0,protected_files=protected,allowed_modified_files=2,model_version=model['version'],training_to=model['training_to'],forecast_base_date=str(base.date()),prediction_seconds=first['prediction_seconds'],validation_seconds=round(time.monotonic()-started,3),actual_oracle_validation=False,operational_fixtures_written=False)
    e.atomic_json(OUT/'validation_summary_39_1.json',result)
    (OUT/'validation_report_39_1.md').write_text('# 39-1 실행 검증\n\n'+md(pd.DataFrame(checks))+'\n\n실제 Oracle 접속·적재·최종 DDL 검증은 미실시. 모든 날짜 fixture는 메모리 전용. 기존 39단계 결과를 수정하지 않았다.\n',encoding='utf-8')
    manifest();return result

def graphs():
    plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white'})
    folder=OUT/'figures';folder.mkdir(exist_ok=True);paths=[]
    def finish(fig,name):
        fig.tight_layout();p=folder/name;fig.savefig(p,dpi=140,bbox_inches='tight');plt.close(fig);paths.append(p)
    comparison=pd.read_csv(OUT/'future_demand_before_after_39_1.csv');summary=json.loads((OUT/'future_comparison_summary_39_1.json').read_text(encoding='utf-8'))
    compared_dates=comparison.loc[comparison.level=='date','forecast_date'];period=f'{compared_dates.min()} ~ {compared_dates.max()}'
    for i,level,key,title in [(1,'total','all','전체 7일 예상 주문량'),(2,'business','business_id','사업자별 7일 예상 주문량'),(3,'date','forecast_date','날짜별 예상 주문량')]:
        d=comparison[comparison.level==level];x=np.arange(len(d));fig,ax=plt.subplots(figsize=(12,6));ax.bar(x-.2,d.before_kg,width=.4,label='39단계 수정 전');ax.bar(x+.2,d.after_kg,width=.4,label='39-1 수정 후');labels=['전체'] if level=='total' else d[key].astype(str).str.replace('.0','',regex=False)
        ax.set(xticks=x,xticklabels=labels,xlabel={'total':'전체','business':'사업자','date':'예측 날짜'}[level],ylabel='예상 kg',title=title+' 수정 전후 ('+period+', 실제값 아님)');ax.legend();finish(fig,f'39_1_{i:02d}_{level}.png')
    d=comparison[comparison.level=='product'].copy();d['label']='B'+d.business_id.astype(int).astype(str)+':'+d.product_code;d=d.sort_values('change_kg');fig,ax=plt.subplots(figsize=(12,10));ax.barh(d.label,d.change_kg,label='수정 후 - 수정 전');ax.axvline(0,color='gray');ax.set(xlabel='7일 예상량 변화 kg',ylabel='사업자:상품',title='상품별 미래 예측 변화 (정확도 차이 아님)');ax.legend();finish(fig,'39_1_04_product_change.png')
    d=pd.read_csv(OUT/'farm_prediction_changes_39_1.csv');fig,axes=plt.subplots(1,2,figsize=(13,6));count=d.groupby(['predicted_order_occurs_before','predicted_order_occurs_after']).size();axes[0].bar([str(a)+' → '+str(b) for a,b in count.index],count,label='농가·상품·일 사례');axes[0].tick_params(axis='x',rotation=20);axes[0].set(xlabel='주문 발생 예측 수정 전 → 후',ylabel='건',title='분류 변화');axes[0].legend();axes[1].scatter(d.predicted_kg_before,d.predicted_kg_after,s=8,alpha=.4,label='동일 농가·상품·날짜');mx=max(d.predicted_kg_before.max(),d.predicted_kg_after.max());axes[1].plot([0,mx],[0,mx],color='gray',label='동일 수량');axes[1].set(xlabel='수정 전 예상 kg',ylabel='수정 후 예상 kg',title='미래 수량 변화');axes[1].legend();finish(fig,'39_1_05_occurrence_quantity.png')
    m=pd.read_csv(OUT/'historical_paired_metrics_39_1.csv');m=m[m.scope=='product_macro_mean'].set_index('arm')
    fig,ax=plt.subplots(figsize=(11,6));x=np.arange(3)
    for shift,arm in [(-.2,'A'),(.2,'B')]:ax.bar(x+shift,m.loc[arm,['MAE','RMSE','MAE_7days']].astype(float),width=.4,label=arm+(' 기준일까지 학습' if arm=='A' else ' 기준일 이전 학습'))
    ax.set(xticks=x,xticklabels=['일별 MAE','일별 RMSE','7일 누적 MAE'],ylabel='kg (상품별 지표 평균)',xlabel='평가 지표',title='과거 실제값으로 비교한 대응 검증');ax.legend();finish(fig,'39_1_06_historical_errors.png')
    for i,metric,unit in [(7,'Bias','kg'),(8,'WAPE','%')]:
        fig,ax=plt.subplots(figsize=(10,6));ax.bar(['A 기준일까지','B 기준일 이전'],m.loc[['A','B'],metric].astype(float),label='27상품 지표 평균');ax.axhline(0,color='gray');ax.set(xlabel='과거 검증 학습 정책',ylabel=unit,title='과거 대응 검증 '+metric+' (미래 예측 차이와 구분)');ax.legend();finish(fig,f'39_1_{i:02d}_{metric}.png')
    return paths

def manifest():
    files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='output_manifest_39_1.csv']
    files+=[p for p in e.MODEL_ROOT.rglob('*') if p.is_file()]
    files+=[e.ROOT/'analysis_v4'/name for name in ['operational_forecast_v4.py','18_future_demand_forecast.py','date_rule_revision_v4.py','date_rule_revision_reports_v4.py']]
    r.save(pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=e.digest(p)) for p in sorted(set(files))]),OUT/'output_manifest_39_1.csv')
    return len(set(files))+1

def report():
    r.record_changes();protected=r.preserved()
    graph_sources=['future_demand_before_after_39_1.csv','future_comparison_summary_39_1.json','farm_prediction_changes_39_1.csv','historical_paired_metrics_39_1.csv']
    fingerprint={name:e.digest(OUT/name) for name in graph_sources};stamp=OUT/'graph_inputs_39_1.json';paths=sorted((OUT/'figures').glob('39_1_*.png'))
    if len(paths)!=8 or not stamp.exists() or json.loads(stamp.read_text(encoding='utf-8'))!=fingerprint:
        paths=graphs();e.atomic_json(stamp,fingerprint)
    info=json.loads((OUT/'latest_forecast_39_1.json').read_text(encoding='utf-8'));m,_=e.load_metadata(info['version']);comparison=json.loads((OUT/'future_comparison_summary_39_1.json').read_text(encoding='utf-8'))
    paired=pd.read_csv(OUT/'historical_paired_metrics_39_1.csv');macro=paired[paired.scope=='product_macro_mean'][['arm']+r.METRICS];micro=paired[paired.scope=='all_product_cases_micro'][['arm']+r.METRICS]
    old_all=pd.read_csv(OUT/'existing_evaluation_date_rule_metrics_39_1.csv');old=old_all[old_all.scope=='product_macro_mean'][['arm']+r.METRICS];old_micro=old_all[old_all.scope=='all_product_cases_micro'][['arm']+r.METRICS];audit=json.loads((OUT/'existing_evaluation_date_audit_39_1.json').read_text(encoding='utf-8'));plan=json.loads((OUT/'historical_comparison_plan_39_1.json').read_text(encoding='utf-8'));delta=pd.read_csv(OUT/'historical_metric_changes_39_1.csv')
    c=pd.read_csv(OUT/'future_demand_before_after_39_1.csv');business=c[c.level=='business'][['business_id','before_kg','after_kg','change_kg','change_pct']]
    validation=json.loads((OUT/'validation_summary_39_1.json').read_text(encoding='utf-8')) if (OUT/'validation_summary_39_1.json').exists() else {'status':'PENDING'}
    text=f'''# FeedForecast V4 39-1 날짜 규칙 수정 상세 보고서

## 결정 근거와 변경 범위

원본 {e.ROOT/'data/기말 프로젝트 1차 데이터베이스 설계.hwp'}의 4-8 TABLE21 forecast_runs, 추출문 {e.ROOT/'etl/design_extracted.txt'} 258행: “학습 시작일은 종료일 이하여야 하고 학습 종료일은 기준일 이전이어야 한다.” 6-2(310행)는 단일 행 날짜 순서를 DB 제약으로 적용하도록 설계한다. 실제 DDL/Oracle 적용 여부는 확인되지 않았고 이전 Oracle 오류도 없었다. 사용자 최종 결정으로 이 설계를 유지한다. 이전 방식의 기준일까지 학습 후 다음 날 예측은 통계적 오류로 판명된 것이 아니며 이번 수정은 운영 날짜 계약 일치다.

수정 파일은 analysis_v4/operational_forecast_v4.py와 18_future_demand_forecast.py다. 전자는 training_window 추가, 실제 학습 배열 상한 제한, 목표 상한 검사, 엄격 모델 사용 조건과 메타데이터를 반영했다. 후자는 기존 진입점을 신규 39-1 실행/저장 경로로 연결했다. 기존 future_forecast_reporting_v4.py와 39단계 테스트/보고서는 변경하지 않았다. 변경 전 코드 4개는 {OUT/'backup'}에 복사했다. modified_files_39_1.csv 및 두 diff에 변경 전후 SHA와 이유가 있다. 학습 알고리즘·21개 RF-B float32 특징·순서·트리100/max_depth12/min_samples_leaf5/seed42/n_jobs=-1·확률0.5·결측 표식은 유지했다.

## 실제 학습 자료와 예측 입력

수정 전 training_to=2026-11-21, 기준일=2026-11-21이었다. 수정 후 실제 이력 시작 {m['training_from']}, 실제 training_to={m['training_to']}, 기준일={info['forecast_base_date']}, 예측={info['forecast_from']}~{info['forecast_to']}다. 기준일/예측 기간을 이동하지 않았다. 원본에서 행을 삭제하지 않고 학습용 배열을 prepare에서 실제 {m['training_array_last_date']}까지 만들었다. 7일 직접 학습의 마지막 설명변수 기준일은 {m['training_feature_max_date']}, 마지막 목표 날짜는 {m['actual_training_target_max_date']}다. 마지막 목표가 training_to와 일치한다. 메타데이터만 변경하거나 기존 모델을 재사용한 것이 아니다.

기존의 완전한 7일 직접 학습 창만 사용하는 구조도 유지했다. 학습 상한을 하루 줄이면 마지막 학습 기준일 창 하나가 제외되어 농가·상품별 7개 horizon 표본이 줄어든다. 마지막 날짜의 고유 정답 행 하나만 제거한 부분 창 학습으로 알고리즘을 바꾸지 않았다. 현재 학습 기준일 수는 {m['training_origins']}개다. 이것도 이번 대응 비교 정책의 일부이며 결과를 단일 정답 행의 효과로 해석하지 않는다.

새 운영 모델 {m['version']}은 {e.MODEL_ROOT/m['version']}에 {m['model_count']}개를 새 학습했다. 기존 39단계 54개 모델과 latest 포인터는 보존했다. 예측용 prepare는 기준일까지 사용한다. 마지막 주문/주기/최근 소비/누적 소비/lag/이동평균에서 기준일 확정 자료를 제거하지 않는다. 예측 대상 기간 실제값은 넣지 않는다. train과 predict는 분리되고 일반 predict는 저장된 모델만 읽는다. equality 또는 미래 학습 모델은 MODEL_DATE_RULE_VIOLATION으로 거부한다.

## 확정 상태 및 자동 날짜

현재 V4는 기존 생성 기록의 범위와 입력 5개 해시가 인증될 때만 전체 범위를 완료로 인정한다. 새 입력은 coverage JSON의 source/사업자/농가상품별 완료 범위가 필요하다. 완료 구간 내 무주문은 0이지만 소비 누락은 관측0으로 간주하지 않는다. incomplete_dates는 미확정/미마감, coverage 부재는 확인 불가, 실제 소비 날짜 결손은 누락으로 구별한다. 미확정 전날이나 내부 결측이 있으면 처음 문제 날짜 이전의 연속 완료 구간으로 보수적으로 기준일을 축소하거나 자료 부족/요청일 미완료 상태를 반환한다. 이후 날짜가 있다는 이유로 결손을 접합하지 않는다. 그 연속 공통 범위에서 기준일 미만의 마지막 실제 확정 일자를 학습 상한으로 선택한다. 마감 메타데이터는 수집기가 사실에 맞게 전달해야 하며 새로운 Oracle 컬럼은 추가하지 않았다.

## 미래 예측 수정 전후 (실제 오차 아님)

주간 총량 {comparison['before_total_kg']:,.6f} → {comparison['after_total_kg']:,.6f}kg, 증감 {comparison['change_kg']:,.6f}kg다. 농가·상품·일 예측값 간 평균절대차이 {comparison['farm_daily_mean_absolute_difference_kg']:.6f}kg, 상품·일 평균절대차이 {comparison['product_daily_mean_absolute_difference_kg']:.6f}kg다. 발생 여부 변경은 {comparison['occurrence_changed_cases']}건이다. 최대 상품/날짜 절대 변화: {comparison['largest_product_date_change']}.

{md(business)}

전체/날짜/사업자/사료/단계/상품/농가/상품날짜별 비교는 future_demand_before_after_39_1.csv, 농가·상품·날짜의 확률/조건부량/최종량/발생 여부는 farm_prediction_changes_39_1.csv다. 기존0 대비 증감률은 NaN으로 두었다. 미래 실제 주문량이 없어 이 차이를 MAE/RMSE/Bias/WAPE 또는 정확도 개선/악화라고 해석하지 않는다. 학습 하루 제외로 모델의 표본과 트리 분기가 바뀌어 예측이 변할 수 있으나 개별 변화의 인과 기여를 분해한 실험은 아니다.

## 기존 평가의 날짜 규칙 조사

37-2 보존 평가 모델의 학습 종료 {audit['training_to']}, 전체 기준일 {audit['all_origins']}개 중 동일일 {audit['equal_origins']}개, 엄격 조건 만족 {audit['strict_origins']}개다. 전체 {audit['all_rows']}행 중 {audit['excluded_rows']}행을 제외한 {audit['strict_rows']}행을 재집계했다. 모델을 다시 학습한 것이 아니므로 운영 학습 마지막 하루 제외 효과가 아니다.

상품별 지표의 동일 비중 평균:

{md(old)}

전체 상품 사례 기준(전체 RMSE 및 물량 WAPE; 기존 약4.55% WAPE와 같은 집계 정의):

{md(old_micro)}

## 사전 선정 과거 대응 검증

선정 기준일: {', '.join(plan['origins'])}. 선정 이유: {plan['reason']} A는 해당 기준일까지, B는 기준일 이전까지 실제 배열을 만들고 각각 새 분류기/양수 회귀기를 학습했다. 두 방식은 같은 기준일까지의 예측용 특징과 같은 향후7일 실제값을 쓴다. A는 엄격 운영 규칙을 위반하는 비교 대조군으로 validation_models 경로와 research_only 표시로 격리했다. 일반 운영 predict에는 사용하지 않는다. 검증 모델은 4기준일×2정책×27상품×2역할=432개이며 운영54개와 별도다. 각 정책 756개 상품·일, 108개 상품·7일 합계, 7,560개 농가·상품·일 사례를 비교한다. 겹치지 않는 4개 7일 구간으로 모든 요일을 포함하나 독립 시점 군집은 4개뿐이다.

상품별 지표 평균:

{md(macro)}

전체 상품 사례 기준(전체 RMSE, 물량 WAPE):

{md(micro)}

B-A 지표 변화(음수는 오차 감소, Bias는 방향 변화이므로 작다고 항상 개선 아님):

{md(delta)}

MAE=절대오차 평균, RMSE=제곱오차 평균의 제곱근, Bias=예측-실제 평균, 7일 누적 MAE=상품·기준일별7일 합계 오차의 절댓값 평균, WAPE=절대오차 합/실제량 절댓값 합×100이다. 상품 평균 WAPE와 전체 물량 WAPE를 구별했다. 분모0은 NaN이다. 기존에 탐색한 모의 평가 기간의 추가 실험이며 독립 최종 검증이 아니다. 고정 주문 주기/단계 분할 구조와 제한된 네 시점 때문에 일반적 성능 우위나 통계적 유의성을 주장하지 않는다. 미래 운영 모델을 과거 학습 구간에 적용한 재대입 성능을 보고하지 않았다.

## Oracle 대응 및 한계

training_from <= training_to < forecast_base_date, forecast_date > forecast_base_date 및 연속7일 조건을 실제 날짜로 충족한다. model_code RANDOM_FOREST, 세부 구현 TWO_STAGE_RF_HARD 및 버전은 applied_model_version, config_id는 상품별 기존 RANDOM_FOREST 설정, run의 학습일/기준일/기간, results의 날짜/합산 예상량에 대응한다. 해당 실행의 oracle_date_compatibility_39_1.json에 기록했다. 기존 설계·CSV·설정은 변경하지 않았다. 날짜 설계 호환 PASS는 실제 DB 제약조건 확인이나 INSERT 성공이 아니다. 실제 접속/적재/Oracle 오류 재현은 전혀 하지 않았다. 새 미래 정확도는 없으므로 이전 연구 점수를 운영 버전의 평가 지표로 입력하지 않는다.

## 시간·보존·실행

운영 학습 {m['elapsed_seconds']:.3f}초, 저장 모델 예측 {info['prediction_seconds']:.3f}초. 과거 모델별 시간은 historical_execution_39_1.csv, 실행 검증은 {validation}이다. 수정 허용 코드2개를 제외한 기존 {protected}개 파일의 작업 전후 SHA256이 같다. 기존 Oracle22CSV/원본/V2/V3/V4/ZIP/연구 모델/39운영모델/39예측/보고서/그래프를 보존했다.

프로젝트에서 다음을 실행한다. 최초/명시적 재학습: `C:\\Users\\User\\.conda\\envs\\condamin\\python.exe analysis_v4/18_future_demand_forecast.py train`. 일반 예측: 동일 명령의 `predict`. 새 자료: `predict --input-dir <CSV폴더> --coverage <완료범위.json> --model-version <저장버전>`. 과거 비교는 별도 `study`, 검증은 `validate`, 보고서는 `report`다. 학습을 자동 수행하지 않으며 새 상품/사업자는 대응 모델이 없으면 재학습 필요 상태다. 새 예측은 runs/버전/기준일/실행ID에 저장하고 latest는 신규39-1 경로 안에서만 갱신한다. 기존39단계 최상위 future_*와 모델 latest는 쓰지 않는다.

주요 신규 파일 전체 경로:
'''
    for name in ['future_demand_before_after_39_1.csv','farm_prediction_changes_39_1.csv','historical_paired_metrics_39_1.csv','historical_paired_predictions_39_1.csv','existing_evaluation_date_rule_metrics_39_1.csv','validation_report_39_1.md','modified_files_39_1.csv','output_manifest_39_1.csv']:text+='\n- '+str(OUT/name)
    text+='\n\n최신 예측 실행 경로: '+info['archive_directory']+'\n\n전체 신규/수정 파일의 절대경로/용량/SHA256은 output_manifest_39_1.csv다. 40단계 재고/부족/발주 계산은 수행하지 않았다.\n\n## 비교 그래프 해설\n'
    notes=[('전체7일','두 막대의 차이는 미래 예상 총량 변화다. 공급 준비 규모를 비교하되 정확도 차이나 권장 발주량이 아니다.',f"{comparison['before_total_kg']:,.2f}→{comparison['after_total_kg']:,.2f}kg"),('사업자','가로축 사업자, 세로축 예상kg다. 업체별 영향 범위를 읽고 공동 총량만으로 가려지는 변화를 확인한다.',md(business)),('날짜','가로축 미래 날짜, 세로축 예상kg다. 예측 기간이 동일한 상태에서 피크 이동을 살피고 작업 일정 검토 입력으로 쓴다. 실제 미래값은 없다.',md(c[c.level=='date'][['forecast_date','before_kg','after_kg','change_kg']])),('상품','가로축 주간 변화kg, 세로축 사업자·상품이다. 0선의 양쪽은 증가/감소다. 영향 큰 상품 검토용이며 실제 오차 원인을 입증하지 않는다.',str(comparison['largest_product_date_change'])),('발생/수량','왼쪽은 발생 여부 전환 건수, 오른쪽은 동일 사례 예상kg의 산점도다. 대각선에서 멀수록 수량 변화가 크다. 분류와 수량 경로의 영향을 함께 설명한다.',f"발생 예측 변경 {comparison['occurrence_changed_cases']}건"),('과거오차','실제값이 있는 네 구간의 상품평균 MAE/RMSE/7일MAE를 비교한다. 업무 모니터링 참고이며 미래 차이 그래프와 혼합하지 않는다.',md(macro[['arm','MAE','RMSE','MAE_7days']])),('과거Bias','예측-실제의 부호 있는 평균kg다. 음수 과소/양수 과대이며 0에 가까운지를 본다. 상쇄 가능성이 있어 단독 채택 기준으로 쓰지 않는다.',md(macro[['arm','Bias']])),('과거WAPE','상품별 절대오차 비율 평균%다. 실제량으로 정규화한 상대 오차를 읽으며 전체 물량 WAPE는 별도 표를 참조한다. 네 시점의 모의자료 한계를 유지한다.',md(macro[['arm','WAPE']]))]
    for i,(title,explanation,fact) in enumerate(notes,1):text+=f'\n### 그래프 {i} {title}\n\n목적·해석·업무 의미: {explanation}\n\n주요 결과: {fact}\n'
    (OUT/'date_rule_revision_report_39_1.md').write_text(text,encoding='utf-8')
    brief=f'''# 39-1 요약

기존 설계를 유지하기로 한 사용자 결정에 따라 실제 학습 배열/목표를 기준일 이전으로 제한하고 새 모델54개를 학습했다. 학습 종료 {m['training_to']}, 기준일 {info['forecast_base_date']}, 예측 {info['forecast_from']}~{info['forecast_to']}로 예측 기간은 유지했다. 예측용 특징에는 기준일 확정 자료를 쓴다. 알고리즘·설정은 같다.

미래 주간 예상량 {comparison['before_total_kg']:,.2f}→{comparison['after_total_kg']:,.2f}kg, 변화 {comparison['change_kg']:,.2f}kg. 발생 예측 변경 {comparison['occurrence_changed_cases']}건. 미래 실제값이 없어 정확도 지표는 아니다.

과거 A/B 상품평균 지표:

{md(macro)}

검증 {validation.get('status')}, 기존 수정허용 코드2개 외 {protected}개 파일 보존. Oracle 날짜 설계 조건은 충족하지만 실제 Oracle 접속·저장은 미실시다. 모델 {m['version']}, 학습 {m['elapsed_seconds']:.3f}초, 예측 {info['prediction_seconds']:.3f}초. 향후 `predict`는 최신 완료일과 저장 모델을 사용하며 자동 재학습하지 않는다. 40단계는 수행하지 않았다.
'''
    (OUT/'date_rule_revision_brief_39_1.md').write_text(brief,encoding='utf-8')
    return dict(status='PASS',report=str(OUT/'date_rule_revision_report_39_1.md'),graphs=len(paths),files=manifest(),validation=validation.get('status'))
