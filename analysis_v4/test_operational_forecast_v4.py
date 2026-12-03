"""39단계 독립 검증. 날짜 fixture는 메모리에만 존재하며 운영 학습/CSV에 쓰지 않는다."""
from pathlib import Path
from unittest.mock import patch
import copy,json,time,tempfile
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
import operational_forecast_v4 as e


def fixture(end,days=60,businesses=1):
    end=pd.Timestamp(end);dates=pd.date_range(end-pd.Timedelta(days=days-1),end)
    farms=[];products=[];orders=[];items=[];cons=[]
    for b in range(businesses):
        business=900001+b;farm=910001+b;product=920001+b
        farms.append(dict(farm_id=farm,business_id=business));products.append(dict(product_id=product,business_id=business,product_code='P002-G',product_name='테스트 전용 상품',feeding_stage='GROWING'))
        for i,d in enumerate(dates):cons.append(dict(farm_id=farm,product_id=product,usage_date=d,consumed_kg=1.,data_source='SIMULATED'))
        for i,d in enumerate(dates[:-4:5]):
            oid=930000+b*1000+i;orders.append(dict(order_id=oid,farm_id=farm,ordered_at=d,order_status='CONFIRMED',data_source='SIMULATED'));items.append(dict(order_item_id=940000+b*1000+i,order_id=oid,product_id=product,ordered_qty_kg=5.))
    frames=dict(farms=pd.DataFrame(farms),products=pd.DataFrame(products),orders=pd.DataFrame(orders),order_items=pd.DataFrame(items),farm_daily_consumptions=pd.DataFrame(cons))
    metadata=dict(coverage={s:dict(complete_from=str(dates[0].date()),complete_through=str(end.date()),incomplete_dates=[]) for s in ['orders','consumption']},data_policy=dict(order_sources=['SIMULATED'],consumption_sources=['SIMULATED']),evidence=dict(kind='IN_MEMORY_UNIT_TEST_ONLY_NOT_OPERATIONAL_DATA'))
    return frames,metadata


def run_validation(version=None,model_root=e.MODEL_ROOT):
    started=time.monotonic();checks=[]
    def ok(name,condition,detail=''):
        assert bool(condition),(name,detail);checks.append(dict(check=name,status='PASS',detail=str(detail)))
    def error(name,fn,code):
        try:fn()
        except e.ForecastError as exc:ok(name,exc.code==code,exc.result())
        else:raise AssertionError(name+' 에러가 발생하지 않음')
    def selected(f,m,as_of=None):return e.choose_origin(e.normalize(f,m),as_of)
    examples=['2026-11-21','2026-11-27','2026-12-01','2027-01-15','2026-04-30','2026-12-31','2028-02-28','2028-02-29']
    for end in examples:
        f,m=fixture(end);base,_,_=selected(f,m);forecast=pd.date_range(base+pd.Timedelta(days=1),periods=7)
        ok('동적 완료일/월말/연말/윤년 '+end,base==pd.Timestamp(end) and forecast[0]==pd.Timestamp(end)+pd.Timedelta(days=1) and forecast[-1]==pd.Timestamp(end)+pd.Timedelta(days=7))
        ok('마지막 주문 사건과 수집 완료일 구분 '+end,pd.to_datetime(f['orders'].ordered_at).max()<base)
    f,m=fixture('2027-01-15');end=pd.Timestamp(m['coverage']['orders']['complete_through'])
    altered=copy.deepcopy(m);altered['coverage']['orders']['complete_through']=str((end-pd.Timedelta(days=2)).date());ok('주문 완료일이 짧으면 공통 종료일 조정',selected(f,altered)[0]==end-pd.Timedelta(days=2))
    altered=copy.deepcopy(m);altered['coverage']['consumption']['complete_through']=str((end-pd.Timedelta(days=1)).date());ok('소비 완료일이 짧으면 공통 종료일 조정',selected(f,altered)[0]==end-pd.Timedelta(days=1))
    altered=copy.deepcopy(m);altered['coverage']['orders']['incomplete_dates']=[str(end.date())];ok('미완료 날짜 제외',selected(f,altered)[0]==end-pd.Timedelta(days=1))
    missing={k:v.copy() for k,v in f.items()};missing['farm_daily_consumptions']=missing['farm_daily_consumptions'][pd.to_datetime(missing['farm_daily_consumptions'].usage_date)<end];ok('소비 마지막 날 누락은 관측0이 아님',selected(missing,m)[0]==end-pd.Timedelta(days=1))
    gap=end-pd.Timedelta(days=10);missing={k:v.copy() for k,v in f.items()};missing['farm_daily_consumptions']=missing['farm_daily_consumptions'][pd.to_datetime(missing['farm_daily_consumptions'].usage_date)!=gap]
    base,_,detail=selected(missing,m);ok('내부 결측 뒤 자료를 조용히 접합하지 않음',base==gap-pd.Timedelta(days=1) and detail['completeness_by_combo'][0]['missing_consumption_days']==1)
    absent=copy.deepcopy(m);absent['coverage'].pop('orders');error('완료 근거 없으면 확정 거부',lambda:selected(f,absent),'COMPLETENESS_UNKNOWN')
    dup={k:v.copy() for k,v in f.items()};dup['farm_daily_consumptions']=pd.concat([dup['farm_daily_consumptions'],dup['farm_daily_consumptions'].iloc[[0]]]);error('소비 중복 거부',lambda:selected(dup,m),'DUPLICATE_CONSUMPTION')
    dup={k:v.copy() for k,v in f.items()};dup['orders']=pd.concat([dup['orders'],dup['orders'].iloc[[0]]]);error('주문 PK 중복 거부',lambda:selected(dup,m),'DUPLICATE_OR_NULL_ID')
    multiple={k:v.copy() for k,v in f.items()};order=multiple['orders'].iloc[0].copy();item=multiple['order_items'].iloc[0].copy();order['order_id']=999001;item['order_id']=999001;item['order_item_id']=999002;multiple['orders']=pd.concat([multiple['orders'],pd.DataFrame([order])]);multiple['order_items']=pd.concat([multiple['order_items'],pd.DataFrame([item])])
    n=e.normalize(multiple,m);ok('동일 날짜 복수 주문은 한 사건으로 합산',n['events'].ordered_qty_kg.max()==10 and not n['events'].duplicated(['farm_id','product_id','date']).any())
    short,sm=fixture('2027-01-15',days=20);error('최소 이력 미확보 거부',lambda:selected(short,sm),'INSUFFICIENT_HISTORY')
    error('미완료 미래 as-of 거부',lambda:selected(f,m,end+pd.Timedelta(days=1)),'REQUESTED_DATE_NOT_COMPLETE')
    two,tm=fixture('2027-01-15',businesses=2);tm['coverage']['orders']['by_business']=[dict(business_id=900002,complete_through=str((end-pd.Timedelta(days=3)).date()))];ok('사업자별 완료일 최소 공통 적용',selected(two,tm)[0]==end-pd.Timedelta(days=3))
    tm['coverage']['consumption']['by_farm_product']=[dict(farm_id=910001,product_id=920001,complete_through=str((end-pd.Timedelta(days=4)).date()))];ok('농가/상품별 완료일 최소 공통 적용',selected(two,tm)[0]==end-pd.Timedelta(days=4))
    # 실제 운영 입력에 대한 검증. 학습은 전혀 허용하지 않는 문맥에서 실행한다.
    frames,metadata=e.read_csv_input();model,directory=e.load_metadata(version,model_root);version=model['version'];normalized=e.normalize(frames,metadata);base,start,selection=e.choose_origin(normalized)
    actual_end=pd.to_datetime(frames['farm_daily_consumptions'].usage_date).max();ok('현재 인증 V4 최신 완료일',base==actual_end and selection['evidence']['kind']=='CERTIFIED_V4_FULL_SIMULATION')
    ok('운영용/평가용 모델 경로 분리',directory.resolve().is_relative_to(Path(model_root).resolve()) and 'additional_models_work_v4' not in str(directory))
    ok('실제 전체 자료 학습 종료',model['training_to']==str(base.date()) and model['last_training_target_date']==str(base.date()) and model['source_available_range']['from_date']==str(start.date()))
    ok('54 고정 아닌 실제 범위 모델 수',model['model_count']==len(frames['products'])*2 and len(model['model_mapping'])==len(frames['products']))
    ok('모든 저장/재로딩 프로브',len(model['reload_checks'])==model['model_count'] and all(r['status']=='PASS' for r in model['reload_checks']))
    before_models={str(p):e.digest(p) for p in directory.rglob('*') if p.is_file()};before_models[str(Path(model_root)/'latest.json')]=e.digest(Path(model_root)/'latest.json')
    with patch.object(RandomForestClassifier,'fit',side_effect=AssertionError('predict에서 classifier fit 금지')),patch.object(RandomForestRegressor,'fit',side_effect=AssertionError('predict에서 regressor fit 금지')):
        first=e.predict(frames,metadata,version,model_root);second=e.predict(frames,metadata,version,model_root)
        ok('재학습 없는 반복 저장 모델 예측',np.allclose(first['farm'].predicted_kg,second['farm'].predicted_kg,rtol=0,atol=1e-8))
        error('학습일보다 과거 기준일 모델 거부',lambda:e.predict(frames,metadata,version,model_root,base-pd.Timedelta(days=1)),'MODEL_TRAINED_AFTER_BASE')
        new={k:v.copy(deep=True) for k,v in frames.items()};new_product=new['products'].iloc[0].copy();new_product['product_id']=int(new['products'].product_id.max())+999;new_product['product_code']='P999-G';new['products']=pd.concat([new['products'],pd.DataFrame([new_product])],ignore_index=True)
        error('신규 상품은 다른 모델 대용 안 함',lambda:e.predict(new,metadata,version,model_root),'MODEL_RETRAIN_REQUIRED')
        future={k:v.copy(deep=True) for k,v in frames.items()};o=future['orders'].iloc[0].copy();o['order_id']=int(future['orders'].order_id.max())+100;o['ordered_at']=str((base+pd.Timedelta(days=2)).date());it=future['order_items'][future['order_items'].order_id==frames['orders'].iloc[0].order_id].iloc[0].copy();it['order_id']=o.order_id;it['order_item_id']=int(future['order_items'].order_item_id.max())+100;it['ordered_qty_kg']=float(it.ordered_qty_kg)*1e6
        future['orders']=pd.concat([future['orders'],pd.DataFrame([o])],ignore_index=True);future['order_items']=pd.concat([future['order_items'],pd.DataFrame([it])],ignore_index=True)
        c=future['farm_daily_consumptions'].iloc[0].copy();c['consumption_id']=int(future['farm_daily_consumptions'].consumption_id.max())+100;c['usage_date']=str((base+pd.Timedelta(days=3)).date());c['consumed_kg']=1e12;future['farm_daily_consumptions']=pd.concat([future['farm_daily_consumptions'],pd.DataFrame([c])],ignore_index=True)
        closed=copy.deepcopy(metadata);closed['evidence']=dict(kind='IN_MEMORY_TEST_CLOSED_BASE_WITH_UNCOMPLETED_FUTURE_ROWS');changed=e.predict(future,closed,version,model_root)
        ok('미래 주문/소비 변조와 삭제 전후 예측 불변',changed['forecast_base_date']==first['forecast_base_date'] and np.allclose(changed['farm'][['order_probability','conditional_quantity_kg','predicted_kg']],first['farm'][['order_probability','conditional_quantity_kg','predicted_kg']],rtol=0,atol=1e-8))
        # 날짜 이동은 독립 메모리 fixture이며 원본 CSV/운영 거래/최신 게시 결과를 바꾸지 않는다.
        shifted={k:v.copy(deep=True) for k,v in frames.items()};days=6
        for col in ['ordered_at','expected_delivery_date']:
            if col in shifted['orders']:shifted['orders'][col]=(pd.to_datetime(shifted['orders'][col])+pd.Timedelta(days=days)).dt.strftime('%Y-%m-%d')
        shifted['farm_daily_consumptions']['usage_date']=(pd.to_datetime(shifted['farm_daily_consumptions'].usage_date)+pd.Timedelta(days=days)).dt.strftime('%Y-%m-%d')
        smeta=copy.deepcopy(metadata)
        for source in ['orders','consumption']:
            for field in ['complete_from','complete_through']:smeta['coverage'][source][field]=str((pd.Timestamp(smeta['coverage'][source][field])+pd.Timedelta(days=days)).date())
        smeta['evidence']=dict(kind='IN_MEMORY_SHIFTED_DATE_FIXTURE_NOT_OPERATIONAL_INPUT')
        advanced=e.predict(shifted,smeta,version,model_root)
        ok('새 완료일에도 코드/재학습 없이 기준일 변경',pd.Timestamp(advanced['forecast_base_date'])==base+pd.Timedelta(days=days) and advanced['model_metadata']['version']==version and not advanced['trained_during_prediction'])
    ok('일반 예측 모델 파일/포인터 불변',all(e.digest(Path(p))==h for p,h in before_models.items()))
    # 잘못된 메타데이터는 실제 모델을 수정하지 않고 임시 테스트 디렉터리에서 거부한다.
    temp_root=Path(tempfile.gettempdir()).resolve()
    with tempfile.TemporaryDirectory(prefix='feedforecast39_contract_',dir=temp_root) as directory_name:
        tmp=Path(directory_name).resolve();assert tmp.parent==temp_root and tmp.name.startswith('feedforecast39_contract_')
        modeldir=tmp/version;modeldir.mkdir();bad=copy.deepcopy(model);bad['features']=list(reversed(bad['features']));e.atomic_json(modeldir/'metadata.json',bad)
        error('설명변수 순서/계약 불일치 거부',lambda:e.load_metadata(version,tmp),'FEATURE_CONTRACT_MISMATCH')
    farm=first['farm'];product=first['product'];weekly=first['weekly']
    ok('Hard 0.5 수식',np.allclose(farm.predicted_kg,np.where(farm.order_probability>=.5,farm.conditional_quantity_kg,0),atol=1e-8,rtol=0))
    ok('예측 NaN/음수/범위/행 수',np.isfinite(farm[['order_probability','conditional_quantity_kg','predicted_kg']]).all().all() and farm.predicted_kg.ge(0).all() and len(farm)==len(normalized['combos'])*7 and len(product)==len(normalized['products'])*7 and pd.to_datetime(product.forecast_date).min()==base+pd.Timedelta(days=1) and pd.to_datetime(product.forecast_date).max()==base+pd.Timedelta(days=7))
    grouped=farm.groupby(['business_id','product_id','forecast_date'],as_index=False).predicted_kg.sum();j=grouped.merge(product,on=['business_id','product_id','forecast_date'],suffixes=('_farms','_product'),validate='one_to_one')
    ok('농가→사업자상품 합계 독립 대조',np.allclose(j.predicted_kg_farms,j.predicted_kg_product,atol=1e-8,rtol=0))
    ok('일별→주간 합계 독립 대조',abs(product.predicted_kg.sum()-weekly.predicted_weekly_kg.sum())<1e-7)
    ok('실제 없는 미래 정확도 미계산',first['new_future_accuracy_metrics'] is None)
    ok('Oracle 날짜 충돌 정직하게 차단',first['Oracle_mapping_status']=='BLOCKED_TRAINING_TO_EQUALS_FORECAST_BASE_DATE' and model['training_to']==first['forecast_base_date'])
    # 재예측 게시가 이전 결과를 보존하는지도 실제 별도 실행ID로 확인한다.
    from future_forecast_reporting_v4 import publish_forecast,manifest,md
    pointer=e.DATA/'future_latest_forecast_v4.json';prior_run=json.loads(pointer.read_text(encoding='utf-8')) if pointer.exists() else publish_forecast(first,model_root)
    prior_archive=Path(prior_run['archive_directory']);archive_hashes={str(p):e.digest(p) for p in prior_archive.rglob('*') if p.is_file()}
    publication=publish_forecast(second,model_root)
    ok('재실행 버전/기준일별 이전 결과 보존',publication['archive_directory']!=str(prior_archive) and all(e.digest(Path(p))==h for p,h in archive_hashes.items()))
    preserved=e.verify_preserved();ok('모든 기존 입력/평가 모델/OracleCSV/ZIP 보존',True,f'{preserved}개 파일')
    final=dict(status='PASS_WITH_ORACLE_MAPPING_BLOCK',checks=len(checks),failed=0,model_version=version,model_count=model['model_count'],forecast_base_date=first['forecast_base_date'],forecast_from=first['forecast_from'],forecast_to=first['forecast_to'],total_predicted_kg=first['total_predicted_kg'],farm_rows=len(farm),product_rows=len(product),trained_during_prediction=False,independent_future_accuracy=None,Oracle_mapping_status=first['Oracle_mapping_status'],validated_archive=publication['archive_directory'],protected_files=preserved,fixture_policy='메모리 전용 테스트. 운영 학습/원본 CSV/실제 거래에 저장하지 않음',elapsed_seconds=round(time.monotonic()-started,3),tests=checks)
    e.atomic_json(e.DATA/'future_demand_validation_results_v4.json',final)
    report='# 39단계 최종 검증 결과\n\n'+md(pd.DataFrame(checks))+f"\n\n{len(checks)}개 실행 검증 통과. 일반 predict에서 fit를 강제로 금지한 채 검증했고 평가 모델/원본은 불변이다. Oracle 저장 상태는 {first['Oracle_mapping_status']}로 별도 차단했으며 날짜를 허위로 수정하지 않았다. 미래 실제값이 없어 새 정확도는 미계산이다. 날짜 fixture는 메모리 전용이며 새로운 운영 모의 거래를 만들지 않았다.\n"
    (e.DATA/'future_demand_validation_v4.md').write_text(report,encoding='utf-8')
    # 현재 뷰에만 최종 검증 링크를 추가하고 이전 실행 archive는 바꾸지 않는다.
    reportpath=e.DATA/'future_demand_forecast_report_v4.md';text=reportpath.read_text(encoding='utf-8')+f"\n## 최종 실행 검증\n\n{len(checks)}개 테스트 통과, 기존 {preserved}개 파일 해시 보존. 검증 실행 {final['elapsed_seconds']:.3f}초. 상세 항목은 future_demand_validation_v4.md 및 validation_results JSON을 참조한다. 모델 재학습 없이 완료일이 바뀌는 경로도 메모리 fixture로 실행 확인했다. Oracle 동일일 날짜 충돌은 미해결 저장 차단으로 분리한다.\n";reportpath.write_text(text,encoding='utf-8')
    registry=e.DATA/'future_validation_runs_v4'/version/e.token('validation');registry.mkdir(parents=True);e.atomic_json(registry/'future_demand_validation_results_v4.json',final);(registry/'future_demand_validation_v4.md').write_text(report,encoding='utf-8')
    manifest();return {k:v for k,v in final.items() if k!='tests'}

if __name__=='__main__':print(json.dumps(run_validation(),ensure_ascii=False))
