"""44단계 조사/규격 예시/검증 증빙 생성기. 기존 모듈·DB·원자료를 변경하지 않는다."""
import ast,csv,copy,hashlib,importlib.util,inspect,json,re,sys,time
from datetime import datetime
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/oracle_mapping_stage_44';sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
import contract_rules as rules
CHECKS=[];GAPS=[]
LOGICAL=['businesses','products','farms','farm_daily_consumptions','suppliers','supplier_products','purchase_orders','purchase_order_items','receipts','receipt_items','lots','stock_movements','orders','order_items','shipments','shipment_items']
DEMAND=['farms','products','orders','order_items','farm_daily_consumptions']
MINIMUM={'farms':['farm_id','business_id'],'products':['product_id','business_id','product_code','product_name','feeding_stage'],'orders':['order_id','farm_id','ordered_at','order_status','data_source'],'order_items':['order_item_id','order_id','product_id','ordered_qty_kg'],'farm_daily_consumptions':['farm_id','product_id','usage_date','consumed_kg','data_source']}

def save(name,value):
    (OUT/name).write_text(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def rows(name,values):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]) if values else ['status']);w.writeheader();w.writerows(values)
def check(name,ok,details=''):
    CHECKS.append(dict(check=name,status='PASS' if ok else 'FAIL',details=details))
    if not ok:raise AssertionError(name+': '+str(details))
def reject(name,fn):
    try:fn()
    except (ValueError,TypeError,KeyError) as exc:check(name,True,type(exc).__name__+': '+str(exc));return
    check(name,False,'오류가 필요한 입력을 허용함')
def gap(code,area,fact,impact,action,status='팀 협의/후속 구현'):
    GAPS.append(dict(code=code,area=area,confirmed_fact=fact,impact=impact,required_action=action,status=status))
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def reference_directories(forecast_pointer,inventory_pointer,root=ROOT):
    """비교용 원 결과도 현재 프로젝트 아래에서 찾는다. 과거 PC 절대경로는 실행하지 않는다."""
    from pathlib import PureWindowsPath
    root=Path(root).resolve();run_name=PureWindowsPath(forecast_pointer['archive_directory']).name
    f=(root/'data/processed_v4/date_rule_39_1/runs'/forecast_pointer['version']/forecast_pointer['forecast_base_date']/run_name).resolve()
    i=(root/'data/processed_v4/inventory_stage_40/runs'/inventory_pointer['model_version']/inventory_pointer['forecast_base_date']/inventory_pointer['run_id']).resolve()
    if not f.is_relative_to(root) or not i.is_relative_to(root):raise ValueError('비교 자료 경로 이탈')
    return f,i

def compare_reference_tables(forecast,full,regression):
    p=json.loads((ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'));ip=json.loads((ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'));f,i=reference_directories(p,ip)
    for key,name,keys in [('farm','future_farm_demand_forecast_39_1.csv',['farm_id','product_id','forecast_date']),('product','future_product_demand_forecast_39_1.csv',['product_id','forecast_date']),('weekly','future_weekly_demand_forecast_39_1.csv',['product_id'])]:regression.compare('forecast_'+key,forecast.data[key],f/name,keys)
    d=full.data
    for section,key,name,keys in [('inventory','lot_balance','inventory_lot_balance_v4.csv',['lot_id']),('inventory','available','inventory_available_stock_v4.csv',['product_id']),('inventory','expected_receipts','inventory_expected_receipts_v4.csv',['purchase_order_item_id']),('inventory','pending_shipments','inventory_pending_shipments_v4.csv',['order_item_id']),('inventory','daily','inventory_all_scenario_projection_v4.csv',['scenario','product_id','analysis_date']),('risk','product','inventory_risk_by_product_v4.csv',['scenario','product_id']),('risk','business','inventory_risk_by_business_v4.csv',['scenario','business_id']),('risk','scenarios','inventory_scenario_comparison_v4.csv',['scenario']),('purchase','recommendations','purchase_recommendation_v4.csv',['scenario','product_id']),('purchase','candidates','purchase_supplier_candidates_v4.csv',['supplier_product_id']),('purchase','projection_with_recommendation','purchase_recommendation_projection_v4.csv',['scenario','product_id','analysis_date']),('purchase','comparison','purchase_recommendation_effect_v4.csv',['scenario','product_id'])]:regression.compare(section+'_'+key,d[section][key],i/name,keys)

def mapping(spec,design,frames):
    mapping=[];usage=[]
    for table,table_spec in spec.items():
        d=frames[table];logical=table in LOGICAL
        purpose='수요+재고' if table in DEMAND else '재고/입고/미출고/발주 후보' if logical else '결과 저장 설정 조회' if table=='forecast_configs' else '수요 결과 저장 대상' if table in ['forecast_runs','forecast_results'] else '현재 분석 미사용'
        usage.append(dict(table=table,rows=len(d),logical_analysis_input=logical,demand_direct_input=table in DEMAND,inventory_current_interface='22개 헤더 필요(계정은 빈 placeholder; 인증값 제외)',purpose=purpose,send_actual_rows='금지: 인증자료' if table=='accounts' else '불필요' if not logical else '필요',notes='농가 보고 잔량/대체출고/계정은 현재 알고리즘에 사용 안 함' if table in ['accounts','product_substitutes','farm_feed_profiles'] else '빈 결과표를 근거 없이 채우지 않음' if table in ['forecast_runs','forecast_results'] else ''))
        check('CSV_columns_'+table,list(d)==list(table_spec['columns']))
        check('HWP_columns_'+table,list(design[table]['columns'])==list(table_spec['columns']))
        for col,r in table_spec['columns'].items():
            primary=design[table]['columns'][col];typ=r['type'];scale=int(re.search(r',([0-9]+)\)',typ)[1]) if re.search(r',([0-9]+)\)',typ) else 0
            check('HWP_type_'+table+'.'+col,typ==primary['type'])
            check('HWP_PK_FK_'+table+'.'+col,r.get('pk',False)==primary.get('pk',False) and r.get('fk')==primary.get('fk'))
            if r['nn']!=primary['nn']:gap('SCHEMA_NN_'+table+'.'+col,'설계/추출스키마 차이',f'HWP nn={primary["nn"]}, oracle_v3_schema.json nn={r["nn"]}','성공 실행 error_message=NULL이 현재 Python inventory 검증에서 거부됨','원문과 실제 DDL 확인 후 별도 수정 승인. 이번에는 스키마/코드 미수정')
            if typ.startswith('NUMBER'):
                is_id=bool(r.get('pk') or r.get('fk'));py='int' if scale==0 else 'Decimal(전달/저장) → float64(모델 계산)';pandas='Int64/현재 int64·float64(결측 시); 큰ID 주의' if scale==0 else '현재 float64; 입력경계 Decimal 검증'
                java='BigInteger; Long은 범위 검증 후' if typ=='NUMBER(19)' else 'Long 또는 BigDecimal(scale=0); Integer는 범위 검증 후' if scale==0 else 'BigDecimal'
                js='제안: 십진 문자열(정밀도 보존), 현재 API ID는 JSON integer' if is_id else '제안: 십진 문자열' if scale else 'integer'
                conv='식별자 문자열→정수; 소수/오버플로 거부' if is_id else '입력 scale 초과 거부; 저장 예측만 HALF_UP' if scale else '정수·범위 검증'
            elif typ=='DATE':py='date / pandas Timestamp';pandas='datetime64 (버전별 ns/us 해상도 가능)';java='LocalDate';js='string YYYY-MM-DD';conv='Oracle DATE 시각을 확인해 업무 날짜 자정만 허용'
            elif typ.startswith('TIMESTAMP'):py='datetime / pandas Timestamp';pandas='datetime64 (timezone 없는 local convention)';java='LocalDateTime';js='string YYYY-MM-DDTHH:mm:ss.ffffff';conv='시간대 없는 DB값; Asia/Seoul 전달규약은 팀 확정 필요'
            else:py='str';pandas='string/object';java='String';js='string';conv='Oracle 빈 문자열=NULL; Y/N은 명시 변환, bool("N") 사용 금지' if col=='is_active' else '문자 길이 CHAR 의미/NULL 구분'
            validation=['PK 중복/NULL 금지' if r.get('pk') else '',('FK→'+r['fk']) if r.get('fk') else '',('HWP NN' if primary['nn'] else 'NULL 허용'),('DEFAULT '+r['default']) if 'default' in r else '']
            if col in rules.POSITIVE.get(table,[]):validation.append('양수')
            if col in rules.NONNEGATIVE.get(table,[]):validation.append('0 이상')
            if table=='stock_movements' and col=='quantity_delta_kg':validation.append('0 금지/입고+/출고-')
            if (table,col) in rules.ENUMS:validation.append('/'.join(rules.ENUMS[table,col]))
            note='인증/비밀번호는 분석 입력에서 제외' if table=='accounts' else '성공 실행 error_message NULL 원문/추출스키마 불일치' if (table,col)==('forecast_runs','error_message') else 'DEFAULT가 있어도 Oracle SELECT의 NULL을 정상 NN값으로 가정하지 않음' if 'default' in r else ''
            mapping.append(dict(oracle_table=table,oracle_column=col,oracle_type=typ,oracle_nullable=not primary['nn'],runtime_schema_nullable=not r['nn'],primary_key=r.get('pk',False),foreign_table=r.get('fk',''),unique=r.get('unique',False),default=r.get('default',''),python_input_column='' if table=='accounts' else col,python_type=py,pandas_type=pandas,observed_pandas_dtype=str(d[col].dtype),json_type=js,java_type=java,unit='kg' if col.endswith('_kg') else '일' if col.endswith('_days') else '',required_for_demand=col in MINIMUM.get(table,[]),analysis_usage=purpose,validation='; '.join(x for x in validation if x),conversion=conv,current_implementation='Python DF/records 가능; HTTP 거래 입력 없음',design_line=primary['design_line'],notes=note))
            mapping[-1].update(required_for_current_inventory_schema_header=True,input_requirement_summary='분석 내용 제외; 빈 헤더만 기술적으로 필요' if table=='accounts' else '수요 최소 필수; 재고 정식 헤더' if col in MINIMUM.get(table,[]) else '재고 정식 헤더 필수; 값 NULL/DEFAULT는 별도 규칙')
            if (table,col)==('businesses','business_number'):mapping[-1]['notes']='현재 CSV 읽기 추론은 0000000001→int1로 앞자리0 손실. 새예시와검증은원문문자열보존. 운영로더미수정'
    rows('oracle_python_input_mapping_44.csv',mapping);rows('oracle_table_usage_44.csv',usage)
    types=[]
    for typ in sorted({x['oracle_type'] for x in mapping}):
        x=next(x for x in mapping if x['oracle_type']==typ);types.append({k:x[k] for k in ['oracle_type','python_type','pandas_type','json_type','java_type','conversion']})
    types.append(dict(oracle_type='NULL',python_type='None/pd.NA/NaN/NaT',pandas_type='nullable Int64/string/datetime NaT',json_type='null',java_type='null / wrapper',conversion='입력 무자료≠0; NN는 거부. 결과 undefined는 null+설명; Infinity 입력은 거부'))
    rows('oracle_java_python_json_types_44.csv',types)
    return mapping,usage

def examples(bundle,spec,model):
    from feedforecast.contracts import json_safe
    f=bundle.frames;product=f['products'].iloc[0];pid=product.product_id;business=product.business_id;farm=f['farms'][f['farms'].business_id==business].iloc[0].farm_id
    oi=f['order_items'][f['order_items'].product_id==pid].merge(f['orders'][['order_id','farm_id']],on='order_id');oi=oi[oi.farm_id==farm].iloc[:1]
    sh=f['shipment_items'][f['shipment_items'].order_item_id.isin(oi.order_item_id)].iloc[:1];lots=f['lots'][f['lots'].lot_id.isin(sh.lot_id)]
    ri=f['receipt_items'][f['receipt_items'].lot_id.isin(lots.lot_id)].iloc[:1];po=f['purchase_order_items'][f['purchase_order_items'].purchase_order_item_id.isin(ri.purchase_order_item_id)];sp=f['supplier_products'][f['supplier_products'].supplier_product_id.isin(po.supplier_product_id)]
    selection={'businesses':f['businesses'][f['businesses'].business_id==business],'products':f['products'][f['products'].product_id==pid],'farms':f['farms'][f['farms'].farm_id==farm],'orders':f['orders'][f['orders'].order_id.isin(oi.order_id)],'order_items':f['order_items'][f['order_items'].order_item_id.isin(oi.order_item_id)],'farm_daily_consumptions':f['farm_daily_consumptions'][(f['farm_daily_consumptions'].farm_id==farm)&(f['farm_daily_consumptions'].product_id==pid)].iloc[:2],'lots':lots,'stock_movements':f['stock_movements'][f['stock_movements'].movement_id.isin(set(ri.movement_id)|set(sh.movement_id))],'supplier_products':sp,'suppliers':f['suppliers'][f['suppliers'].supplier_id.isin(sp.supplier_id)],'purchase_order_items':po,'purchase_orders':f['purchase_orders'][f['purchase_orders'].purchase_order_id.isin(po.purchase_order_id)],'receipt_items':ri,'receipts':f['receipts'][f['receipts'].receipt_id.isin(ri.receipt_id)],'shipment_items':sh,'shipments':f['shipments'][f['shipments'].shipment_id.isin(sh.shipment_id)]}
    data={}
    for table,frame in selection.items():
        records=json_safe(frame)
        for row in records:
            for col,r in spec[table]['columns'].items():
                if row[col] is None:continue
                if r['type'].startswith('NUMBER'):
                    scale=int(re.search(r',([0-9]+)\)',r['type'])[1]) if re.search(r',([0-9]+)\)',r['type']) else 0
                    row[col]=int(rules.decimal_value(row[col])) if scale==0 and not (r.get('pk') or r.get('fk')) else format(rules.decimal_value(row[col]),'.'+str(scale)+'f')
                elif r['type']=='DATE':row[col]=str(row[col])[:10]
        data[table]=records
    original_metadata=copy.deepcopy(bundle.metadata);original_metadata.get('reference_policy',{}).pop('source',None)
    value=dict(contract_status='PROPOSAL_NOT_ACCEPTED_BY_CURRENT_HTTP_API',contract_version='proposal44-v1',data_version='V4',data_type='SIMULATED',sample_only=True,analysis_ready=False,omitted_history=True,reason='실제 V4 일부 행 발췌. 전체 과거이력/초기원장/연속소비가 빠져 분석 실행용 아님',snapshot_ref='EXAMPLE_REFERENCE_NOT_DB_COLUMN',model_ref={'model_name':model['model_name'],'version':model['version']},scope={'business_ids':[str(int(business))],'authorization_verified':False},metadata=original_metadata,example_coverage_is_full_source_not_this_sample=True,tables=data,numeric_encoding='십진문자열; 향후 수신 adapter 필요',timestamp_convention_proposed='Asia/Seoul local ISO, Oracle TIMESTAMP(6) 무시간대',current_HTTP_request={'method':'POST','endpoint':'/api/v1/analysis/run','body':{'business_id':int(business),'horizon_days':7,'detail':'product'}},full_source_structure={t:{'columns':list(f[t]),'rows':len(f[t])} for t in LOGICAL})
    rules.assert_no_machine_paths(value);save('oracle_input_example_44.json',value)
    return value

def fault_tests(spec,bundle):
    # 기존 소규모 메모리 fixture 재사용. 실제 V4 행을 바꿔 저장하지 않는다.
    sys.path.insert(0,str(ROOT/'tests/stage41'));from test_package import fixture
    b,_=fixture();frames=b.frames
    check('fixture_contract_valid',rules.validate_tables(frames,spec))
    for name,mutate in [('missing_column',lambda x:x.__setitem__('products',x['products'].drop(columns='product_id'))),('bad_numeric_type',lambda x:x['order_items'].__setitem__('ordered_qty_kg',['bad']*len(x['order_items']))),('bad_date',lambda x:x['orders'].__setitem__('ordered_at',['not-date']*len(x['orders']))),('duplicate_PK',lambda x:x.__setitem__('products',__import__('pandas').concat([x['products'],x['products']]))),('unknown_FK',lambda x:x['order_items'].__setitem__('order_id',999999)),('cross_business',lambda x:x['products'].__setitem__('business_id',999999)),('negative_quantity',lambda x:x['order_items'].__setitem__('ordered_qty_kg',-1)),('required_NULL',lambda x:x['products'].__setitem__('product_name',None)),('confirmed_time_NULL',lambda x:x['orders'].__setitem__('ordered_at',None)),('Oracle_DATE_non_midnight',lambda x:x['farm_daily_consumptions'].__setitem__('usage_date',x['farm_daily_consumptions'].usage_date+__import__('pandas').Timedelta(hours=1)))]:
        copied={t:d.copy(deep=True) for t,d in frames.items()};mutate(copied);reject(name,lambda:rules.validate_tables(copied,spec))
    for name,value,p,s in [('input_scale_over','1.001',12,2),('input_infinity','Infinity',12,2),('input_NaN','NaN',12,2),('NUMBER_overflow','10000000000',12,2),('ID_fraction','1.2',19,0)]:reject(name,lambda v=value,p=p,s=s:rules.number(v,p,s))
    check('HALF_UP_boundary',rules.number('1.005',12,2,round_output=True)==Decimal('1.01'))
    reject('rounded_overflow',lambda:rules.number('9999999999.995',12,2,round_output=True))
    check('large_ID_string_exact',rules.identifier('9007199254740993')==9007199254740993)
    check('NUMBER19_can_exceed_Java_Long',rules.identifier('9999999999999999999')>9223372036854775807)
    from feedforecast import AnalysisService
    from feedforecast.data_loader import from_frames
    service=AnalysisService();draft={t:d.copy() for t,d in frames.items()};draft['orders']['order_status']='DRAFT';draft['orders']['ordered_at']=None
    normalized=__import__('feedforecast')._legacy.operational().normalize(draft,b.metadata);check('DRAFT_not_used_as_zero_or_confirmed',len(normalized['events'])==0)
    from fastapi.testclient import TestClient
    from api.main import create_app
    with TestClient(create_app(),raise_server_exceptions=False) as client:
        check('HTTP_transaction_payload_unsupported',client.post('/api/v1/forecast/demand',json={'tables':{}}).status_code==422)
        check('HTTP_current_parameters_schema_valid',client.post('/api/v1/forecast/demand',json={'business_id':999999}).status_code==404)
    real_fixture={t:d.copy(deep=True) for t,d in frames.items()};real_fixture['orders']['data_source']='ACTUAL';real_fixture['farm_daily_consumptions']['data_source']='REPORTED'
    r=service.forecast_demand(real_fixture,{'coverage':b.metadata['coverage'],'data_policy':{'order_sources':['ACTUAL'],'consumption_sources':['REPORTED']}})
    check('REAL_policy_not_silently_SIMULATED',not r.succeeded and r.error['code']=='SOURCE_POLICY_REVIEW_REQUIRED',r.error)

def additional_checks(spec,bundle,model):
    """실제 발견한NULL정책차이와 PK/FK·저장경계의 반례를 작은 메모리 자료로 확인한다."""
    import pandas as pd
    from feedforecast import AnalysisService
    sys.path.insert(0,str(ROOT/'tests/stage41'));from test_package import fixture
    b,_=fixture();frames=b.frames
    cross={t:d.copy(deep=True) for t,d in frames.items()};second=cross['businesses'].iloc[[0]].copy();second['business_id']=2;second['business_number']='SECOND_TEST_ONLY';cross['businesses']=pd.concat([cross['businesses'],second]);cross['products']['business_id']=2
    reject('known_FK_cross_business_rejected',lambda:rules.validate_tables(cross,spec))
    empty={t:d.copy(deep=True) for t,d in frames.items()};empty['products']['product_name']='';reject('Oracle_empty_string_required_is_NULL',lambda:rules.validate_tables(empty,spec))
    reject('CSV_default_blank_not_valid_Oracle_SELECT_NN',lambda:rules.validate_tables(frames,spec,allow_csv_default_blanks=False))
    actual_config=bundle.frames['forecast_configs'];actual_config=actual_config[(actual_config.product_id==1)&(actual_config.model_code=='RANDOM_FOREST')].iloc[[0]]
    probe={t:d.copy(deep=True) for t,d in frames.items()};probe['forecast_configs']=actual_config.copy();parent=dict(run_id=1,config_id=int(actual_config.config_id.iloc[0]),forecast_base_date='2026-11-21',applied_model_version='TEST_ONLY_IN_MEMORY',applied_horizon_days=7,training_from=model['training_from'],training_to=model['training_to'],evaluation_from=None,evaluation_to=None,training_data_source='SIMULATED',run_status='SUCCEEDED',evaluation_mae_kg=None,evaluation_rmse_kg=None,started_at='2026-12-01T00:00:00',completed_at='2026-12-01T00:00:01',error_message=None)
    probe['forecast_runs']=pd.DataFrame([parent],columns=list(spec['forecast_runs']['columns']))
    result=AnalysisService().validate_input_data(probe,b.metadata,inventory=True)
    check('current_validator_reproduces_error_message_NN_gap',not result.succeeded and 'forecast_runs.error_message' in str(result.error),result.error)
    pointer=json.loads((ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json').read_text(encoding='utf-8'));inventory_pointer=json.loads((ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json').read_text(encoding='utf-8'));reference,_=reference_directories(pointer,inventory_pointer)
    alternate=ROOT/'NONEXISTENT_CONCEPT_ONLY_ROOT';check('reference_artifact_paths_follow_current_root_not_stored_old_root',all(p.is_relative_to(alternate) for p in reference_directories(pointer,inventory_pointer,alternate)))
    product=pd.read_csv(reference/'future_product_demand_forecast_39_1.csv',parse_dates=['forecast_date']);pid=product.product_id.iloc[0];p=product[product.product_id==pid].copy();header={'forecast_base_date':pointer['forecast_base_date']};args=(bundle.frames['forecast_configs'],model,header,'2026-12-01T00:00:00','2026-12-01T00:00:01')
    reject('output_missing_day',lambda:rules.storage_groups(p.iloc[:-1],*args))
    duplicate=pd.concat([p,p.iloc[[0]]]);reject('output_duplicate_day',lambda:rules.storage_groups(duplicate,*args))
    negative=p.copy();negative.loc[negative.index[0],'predicted_kg']=-1;reject('output_negative_quantity',lambda:rules.storage_groups(negative,*args))
    equal=copy.deepcopy(model);equal['training_to']=header['forecast_base_date'];reject('output_training_to_equals_base',lambda:rules.storage_groups(p,bundle.frames['forecast_configs'],equal,header,args[-2],args[-1]))
    reject('output_missing_RF_config',lambda:rules.storage_groups(p,bundle.frames['forecast_configs'].iloc[:0],model,header,args[-2],args[-1]))
    reject('API_UUID_is_not_Oracle_numeric_PK',lambda:rules.identifier('7f1f1a07d4d34f2d8a66224016f29c70'))
    unreviewed=copy.deepcopy(model);unreviewed['is_simulated']=False
    reject('storage_example_rejects_unreviewed_non_SIMULATED_model',lambda:rules.storage_groups(p,bundle.frames['forecast_configs'],unreviewed,header,args[-2],args[-1]))
    for table,d in bundle.frames.items():
        for col,r in spec[table]['columns'].items():
            if (r.get('pk') or r.get('fk')) and len(d[col].dropna()):check('current_ID_safe_integer_'+table+'.'+col,d[col].dropna().max()<2**53)

def main():
    import pandas as pd,numpy as np
    from feedforecast import Settings,AnalysisService,_legacy
    from feedforecast.data_loader import load_csv,from_frames
    from feedforecast.contracts import json_safe
    hwp=ROOT/'data/기말 프로젝트 1차 데이터베이스 설계.hwp';extractor=load_module('readonly_extract44',ROOT/'etl/extract_hwp_design.py');text=extractor.extract(hwp);stored=(ROOT/'etl/design_extracted.txt').read_text(encoding='utf-8');check('HWP_matches_existing_extraction',text==stored)
    design=rules.parse_design(text);spec=json.loads((ROOT/'etl/oracle_v3_schema.json').read_text(encoding='utf-8'));check('22_HWP_tables',len(design)==22 and set(design)==set(spec));check('160_HWP_columns',sum(len(x['columns']) for x in design.values())==160)
    b=load_csv();service=AnalysisService();info=service.get_model_info();check('current_model_metadata',info.succeeded);model=info.data['metadata'];mappings,usage=mapping(spec,design,b.frames)
    lexical={t:pd.read_csv(ROOT/'data/oracle_v4'/(t+'.csv'),dtype=str,encoding='utf-8-sig') for t in spec}
    typed=from_frames(lexical,b.metadata);check('VARCHAR_lexical_business_number_preserved',typed.frames['businesses'].business_number.iloc[0]=='0000000001')
    check('current_CSV_loader_business_number_loss_reproduced',str(b.frames['businesses'].business_number.iloc[0])=='1')
    check('full_V4_rows_primary_design_contract',rules.validate_tables(typed.frames,design))
    example=examples(typed,spec,model)
    example_frames=from_frames({t:example['tables'].get(t,[]) for t in design},example['metadata']).frames
    check('proposed_example_matches_declared_scalar_types_and_FKs',rules.validate_tables(example_frames,design))
    save('design_source_evidence_44.json',dict(hwp_name=hwp.name,hwp_sha256=hashlib.sha256(hwp.read_bytes()).hexdigest(),extracted_text_sha256=hashlib.sha256(stored.encode()).hexdigest(),hwp_matches_text=True,table_count=len(design),column_count=160,error_message_design=design['forecast_runs']['columns']['error_message'],error_message_runtime_schema=spec['forecast_runs']['columns']['error_message'],sql_ddl_files=[str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.suffix.lower() in ['.sql','.ddl']],actual_Oracle_connection=False))
    fault_tests(design,b);additional_checks(design,b,model)
    # 십진 문자열을 기존 from_frames로 변환한다. 운영 adapter를 새로 추가하지 않는다.
    records={}
    for table,d in typed.frames.items():
        if table=='accounts':records[table]=[];continue
        x=d.copy(deep=True)
        # 거래 입력 2자리와 정수 ID를 문자열로 전달해 기존 구조화 입력 경계를 검사한다.
        for col,r in spec[table]['columns'].items():
            if r['type'].startswith('NUMBER'):
                scale=int(re.search(r',([0-9]+)\)',r['type'])[1]) if re.search(r',([0-9]+)\)',r['type']) else 0
                x[col]=x[col].map(lambda v,s=scale:None if pd.isna(v) else format(Decimal(str(v)),'.'+str(s)+'f'))
        records[table]=json_safe(x)
    encoded_size=len(json.dumps(records,ensure_ascii=False,allow_nan=False).encode('utf-8'));converted=from_frames(records,b.metadata);check('existing_records_input_22_headers',set(converted.frames)==set(b.frames));check('no_account_rows_in_analysis_payload',not records['accounts']);del records
    e=_legacy.operational();started=datetime.now(ZoneInfo('Asia/Seoul')).replace(tzinfo=None).isoformat(timespec='microseconds');t=time.perf_counter()
    with patch.object(e.RandomForestClassifier,'fit',side_effect=AssertionError('44 fit forbidden')),patch.object(e.RandomForestRegressor,'fit',side_effect=AssertionError('44 fit forbidden')),patch.object(e,'train',side_effect=AssertionError('44 train forbidden')):
        forecast=service.forecast_demand(converted);check('records_forecast_success',forecast.succeeded,str(forecast.error));full=service.run_full_analysis(converted,forecast=forecast);check('records_full_analysis_partial',full.succeeded and full.status.value=='PARTIAL',str(full.error))
    completed=datetime.now(ZoneInfo('Asia/Seoul')).replace(tzinfo=None).isoformat(timespec='microseconds');seconds=time.perf_counter()-t
    # 기존15표 비교기를 재사용하고 새44단계 폴더에만 증빙을 쓴다.
    sys.path.insert(0,str(ROOT/'tests/stage42'));import validate_http as regression
    regression.CHECKS.clear();regression.REG.clear()
    compare_reference_tables(forecast,full,regression)
    CHECKS.extend(regression.CHECKS);rows('records_regression_comparison_44.csv',regression.REG)
    groups,rounding=rules.storage_groups(forecast.data['product'],b.frames['forecast_configs'],model,forecast.to_dict(),started,completed)
    check('27_product_runs',len(groups)==len(b.frames['products']));check('189_results',sum(len(g['forecast_results_fields_without_run_id']) for g in groups)==len(b.frames['products'])*7)
    for g in groups:
        parent=g['forecast_runs_fields'];check('storage_run_fields_'+g['correlation']['product_id'],set(parent).issubset(spec['forecast_runs']['columns']) and 'run_id' not in parent);check('null_evaluation_'+g['correlation']['product_id'],all(parent[k] is None for k in ['evaluation_from','evaluation_to','evaluation_mae_kg','evaluation_rmse_kg','error_message']))
        for child in g['forecast_results_fields_without_run_id']:
            check('storage_result_'+g['correlation']['product_id']+'_'+child['forecast_date'],set(child).issubset(spec['forecast_results']['columns']) and Decimal(child['predicted_demand_kg'])>=0)
    raw=sum(Decimal(x['raw_predicted_kg']) for x in rounding);stored_sum=sum(Decimal(x['storage_predicted_demand_kg']) for x in rounding)
    check('each_row_rounding_at_most_half_cent',all(abs(Decimal(x['difference_kg']))<=Decimal('.005') for x in rounding));rows('forecast_rounding_comparison_44.csv',rounding)
    storage=dict(contract_status='PROPOSAL_ONLY_NOT_INSERT_READY',actual_Oracle_INSERT=False,api_request_run_id=forecast.run_id,api_id_is_not_Oracle_PK=True,data_type='SIMULATED',run_context='44단계 Python 검증실행. 과거 기준일에 대한 모의 예측; 실제 DB 실행 아님',forecast_base_date=forecast.forecast_base_date,requires_before_insert=['실제DDL/error_message NULL정책 확인','실제 Oracle product/config PK 대응 확인','각상품 Oracle 생성 run_id를 결과 FK에 바인딩','Spring가 실행/트랜잭션 사실을 기록'],timestamp_convention_proposed='Asia/Seoul local ISO; TIMESTAMP(6) 시간대 규약 팀 확인',model={'name':model['model_name'],'version':model['version'],'Oracle_model_code':'RANDOM_FOREST'},rounding={'method':'business/product/date 농가합산 후 NUMBER(12,2) HALF_UP','raw_total_kg':str(raw),'display_rounded_raw_total_kg':format(raw.quantize(Decimal('.01'),rounding=ROUND_HALF_UP),'.2f'),'sum_of_stored_daily_rows_kg':str(stored_sum),'sum_difference_kg':str(stored_sum-raw),'no_residual_redistribution':True},product_runs=groups)
    rules.assert_no_machine_paths(storage);rules.assert_no_machine_paths(example);check('new_examples_do_not_contain_machine_execution_paths',True);save('oracle_forecast_storage_example_44.json',storage)
    rows('oracle_forecast_config_mapping_44.csv',[dict(business_id=int(p.business_id),product_id=int(p.product_id),product_code=p.product_code,config_id=int(b.frames['forecast_configs'].query('product_id==@p.product_id and model_code=="RANDOM_FOREST"').config_id.iloc[0]),model_code='RANDOM_FOREST',python_model=model['model_name'],applied_model_version=model['model_name']+'@'+model['version'],horizon_days=7,active='Y',actual_Oracle_lookup=False) for p in b.frames['products'].itertuples()])
    rows('oracle_forecast_run_mapping_44.csv',[dict(oracle_column=c,oracle_type=r['type'],nullable_by_HWP=not design['forecast_runs']['columns'][c]['nn'],source='Oracle 생성 PK' if c=='run_id' else '상품별 RF config 조회' if c=='config_id' else '실제 실행 평가 미실시→NULL' if c.startswith('evaluation_') else '성공 수요 단계→SUCCEEDED(통합 PARTIAL과 별개)' if c=='run_status' else 'model_name@version(100CHAR 이내)' if c=='applied_model_version' else '성공은NULL(추출스키마NN불일치)' if c=='error_message' else '실행 경계에서 기록. 이번예시는검증 clock' if c in ['started_at','completed_at'] else '운영 메타데이터/예측 헤더',existing_API_field='없음: Python result header에 training_from 미포함, trusted model metadata 필요' if c=='training_from' else 'string UUID와 다름' if c=='run_id' else c,notes='DB실제적재 미검증') for c,r in spec['forecast_runs']['columns'].items()])
    rows('oracle_forecast_result_mapping_44.csv',[dict(oracle_column=c,oracle_type=r['type'],source='Oracle IDENTITY' if c=='forecast_id' else '상품별 forecast_runs INSERT 반환 PK' if c=='run_id' else 'product.forecast_date' if c=='forecast_date' else 'product.predicted_kg',conversion='자동생성/반환값 바인딩' if c in ['forecast_id','run_id'] else 'YYYY-MM-DD, base+1..7' if c=='forecast_date' else '농가 합산 후 HALF_UP2자리. 원 예측 유지',validation='UK(run_id,forecast_date), FK/7일연속/비음수; 실제 Oracle 실행 없음') for c,r in spec['forecast_results']['columns'].items()])
    # 실제 발견 사항을 고정 응답 대신 보고서 근거로 남긴다.
    gap('HTTP_INPUT','현재 연결','HTTP AnalysisRequest는 옵션만 받고 tables 필드는422','Spring 조회거래를 현재HTTP에 직접 전달할 수 없음','후속 DTO/transport adapter 필요. 현재 in-process records와 구분')
    gap('SOURCE_POLICY','모델 호환','현재 운영모델 학습정책 SIMULATED/SIMULATED','Python 서비스에서 ACTUAL/REPORTED 입력은 SOURCE_POLICY_REVIEW_REQUIRED','자료출처를 속이지 말고 실제자료 모델정책 별도 협의')
    gap('COLLECTION_CLOSURE','업무확정','DB에 전체 자료마감/confirmed_at/상태변경 전체이력 컬럼 없음','무주문일0/과거 상태/미래누출 증명이 DB컬럼만으로 불가','조회 snapshot·마감 metadata·상태시점 보증 필요')
    gap('VIEW_SQL','View','설계에는6개 View 목적 설명만 있고 SQL/정확한alias 없음','실제View컬럼·시점조건·집계단위 검증불가','실제 DDL/View 결과와 팀 확인')
    gap('UNUSED_22_HEADERS','입력 인터페이스','재고 validator는22개 테이블 헤더를 요구하지만 논리계산16개','계정비밀번호를 전달할 이유 없음','외부입력경계에서 미사용표 빈헤더 대체정책을 별도정의; 현재함수 미수정')
    gap('IDENTIFIER_WIDTH','자료형','NUMBER(19) 전범위는 Java Long 범위보다 큼. pandas validation은float64도 경유','큰ID/JS number정밀도손실 가능','전달 문자열/BigInteger, 현재시스템범위 보장과adapter검증')
    gap('VARCHAR_CSV_INFERENCE','실제 타입 손실','현재 load_csv의 pandas 추론으로 businesses.business_number 원문0000000001→정수1','앞자리0 손실. 예측은business_id를써서수량영향없지만원문문자열연동은부적합','Spring String/원문문자열전달을보존. 새예시/검증만dtype=str로읽고기존운영로더는미수정')
    gap('PK_MODEL_ALIGNMENT','식별자','현재모델은CSV business/product IDs에 매핑','다른OraclePK면 자동대응 안 됨','동일PK 유지 또는 명시양방향ID대응. 묵시재학습 금지')
    gap('ROUNDING_SUM','저장정밀도',f'원합 {raw}; 행별2자리합 {stored_sum}','표시 총합과 일별DB합이0.05kg 차이','반올림경계 합의; 잔차를 임의재배분하지 않음')
    gap('STORAGE_SCOPE','결과저장','재고/위험/시나리오/부분발주 전용테이블 없음','예측결과표나실제발주/원장에 자동저장하면 의미훼손','JSON/별도보고서로반환; 추가DB설계는향후협의')
    gap('MOQ_REVIEW','발주정책','MOQ·운영발주배수·검토주기컬럼 없음','7일범위부분량만 계산가능','포장중량과구분. 최종발주량NULL/PARTIAL 유지')
    gap('HISTORY_RANGE','설명변수','30일은실행최소요건. 주기/최근5회/누적소비는그이전거래도사용','최근30일만조회하면동일예측 보장불가','전체관측기간/마지막주문이전요약상태를보존; 현재요약입력미구현')
    gap('SECURITY_BOUNDARY','사업자','HTTP 필터는인증아님. 전사업자계산후출력필터','필터만으로조회권한확보 안 됨','Spring 인증주체로tenant범위결정;서비스간접근보호는후속')
    gap('TIME_DISPLAY_47','기존문제','elapsed_seconds 헤더초기화0 문제','실측시간과혼동가능','47단계 대상으로 유지; 미수정','47단계 보류')
    gap('PATH_47','기존문제','과거writer절대경로/이전형식/과거도구이동성 잔존','범위밖형식호환은미보장','47단계 대상으로 유지; 예시에는실행절대경로없음','47단계 보류')
    rows('oracle_mapping_gaps_44.csv',GAPS)
    summary=dict(checks=len(CHECKS),passed=sum(x['status']=='PASS' for x in CHECKS),tables=22,columns=len(mappings),logical_analysis_tables=len(LOGICAL),demand_tables=len(DEMAND),current_inventory_frame_headers=22,forecast_config_lookup_additional_table=True,storage_runs=len(groups),storage_result_rows=len(rounding),regression_tables=len(regression.REG),structured_payload_estimated_bytes=encoded_size,records_analysis_seconds=seconds,raw_forecast_total_kg=str(raw),raw_total_display=str(raw.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)),DB_daily_rows_sum_kg=str(stored_sum),sum_rounding_difference_kg=str(stored_sum-raw),actual_Oracle_connection=False,actual_Oracle_DDL_or_constraints_verified=False,actual_Oracle_INSERT=False,model_training=False,existing_code_modified=False,gaps=len(GAPS),test_details=CHECKS)
    # 보존 검사는 모든 생성/분석 후 기존 파일만 대상으로 한다.
    before=json.loads((OUT/'preservation_before_44.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for name,h in before['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif hashlib.sha256(p.read_bytes()).hexdigest()!=h:changed.append(name)
    check('existing_files_preserved',not changed and not missing);summary.update(checks=len(CHECKS),passed=len(CHECKS),preservation={'files':before['files'],'changed':changed,'missing':missing,'status':'PASS' if not changed and not missing else 'FAIL'})
    save('validation_results_44.json',summary);save('preservation_after_44.json',summary['preservation']);sys.path.insert(0,str(Path(__file__).parent));from write_reports import reports
    reports(summary,design,spec,model,usage,full,example,GAPS)
    print(json.dumps({k:v for k,v in summary.items() if k!='test_details'},ensure_ascii=False),flush=True)
    paths=sorted([p for p in OUT.rglob('*') if p.is_file() and p.name!='oracle_mapping_output_manifest_44.csv']+list(Path(__file__).parent.glob('*.py')));rows('oracle_mapping_output_manifest_44.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths])

if __name__=='__main__':main()
