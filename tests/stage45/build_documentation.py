"""45단계 문서 전용 생성/대조. 분석·모델 로딩·학습을 차단하고 기존 응답을 재사용한다."""
import ast,csv,hashlib,inspect,json,re,sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/api_documentation_stage_45';sys.path.insert(0,str(ROOT))
CHECKS=[]
def save(name,value):(OUT/name).write_text(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
def rows(name,values):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(name,ok,details=''):
    CHECKS.append(dict(name=name,status='PASS' if ok else 'FAIL',details=details))
    if not ok:raise AssertionError(name+': '+str(details))
def ref(path):return str(Path(path).relative_to(ROOT)).replace('\\','/')

def excerpt(value,path='',counts=None):
    """테이블 배열만 앞2행 발췌. 스칼라·경고·선택시나리오·단계목록은 바꾸지 않는다."""
    if counts is None:counts={}
    if isinstance(value,dict):return {k:excerpt(v,(path+'.' if path else '')+k,counts) for k,v in value.items()}
    if isinstance(value,list):
        table=path.startswith('data.') and all(isinstance(x,dict) for x in value) and not path.endswith('.stages') and path!='data.stages'
        if table:counts[path]=len(value)
        shown=value[:2] if table else value
        return [excerpt(x,path+'[]',counts) for x in shown]
    return value
def matches_excerpt(short,original):
    if isinstance(original,dict):return isinstance(short,dict) and short.keys()==original.keys() and all(matches_excerpt(short[k],v) for k,v in original.items())
    if isinstance(original,list):return isinstance(short,list) and len(short)<=len(original) and all(matches_excerpt(a,b) for a,b in zip(short,original))
    return short==original
def field_types(value,path='',catalog=None):
    if catalog is None:catalog={}
    if path:
        typ='null' if value is None else 'boolean' if isinstance(value,bool) else 'integer' if isinstance(value,int) else 'number' if isinstance(value,float) else 'string' if isinstance(value,str) else 'object' if isinstance(value,dict) else 'array'
        catalog.setdefault(path,set()).add(typ)
    if isinstance(value,dict):
        for k,v in value.items():field_types(v,(path+'.' if path else '')+k,catalog)
    elif isinstance(value,list):
        for x in value:field_types(x,path+'[]',catalog)
    return catalog

DETAIL={
 '/health':('서버 상태','서버 생존 정보만 반환하며 데이터·모델·분석을 읽지 않음','status/application/api_version','OK','특별한 데이터 전제 없음'),
 '/api/v1/status':('분석 준비 상태','내부 자료 마감과 현재 모델 정보의 준비 여부','data.ready/data_available/model_available/latest_completed_date/active_model_version/missing','OK 또는 오류','인증된 CSV 및 마감 증빙·모델 metadata/해시 필요'),
 '/api/v1/data/status':('데이터 상태','현재 V4 모의 자료의 확보 기간·공통 완료일·사업자/상품 수','data.coverage/history_from/latest_completed_date/base_date_selectable/business_count/product_count/confirmed','OK 또는 오류','CSV22표·스키마·인증/범위/정책 참고 자료 필요'),
 '/api/v1/models/current':('운영 모델 조회','현재 활성 모델 metadata와 파일 해시 조회; 요청으로 버전 선택 불가','data.model_name/version/model_count/training_from/training_to/threshold/trained_horizon/is_simulated/features/feature_dtype/model_available','OK 또는 오류','활성 포인터와 COMPLETE metadata 및 매핑 파일 해시 필요'),
 '/api/v1/forecast/demand':('수요 예측','기존 HARD 모델로 농가 예측 후 사업자·상품 단위 집계','data.total_predicted_kg/business/product/weekly/farm_rows/product_daily_rows/weekly_rows/farm','OK','공통 완료 이력≥30일, 출처정책/모델 매핑/학습일 규칙 일치'),
 '/api/v1/inventory/projection':('예상 재고','동일 기준일의 LOT/가용/입고예정/미출고와 일별 예상 재고','data.available/expected_receipts/pending_shipments/expiry/summary/daily/lot_balance/shipping_conversion','WARNING','22표 정식 헤더·재고 마감·원장/상세 연결·같은 기준일 예측 필요'),
 '/api/v1/inventory/risk':('재고 부족 위험','안전재고 미달과 수요 미충족을 구분해 상품/사업자/시나리오별 반환','data.scenarios/business/product','WARNING','예상 재고 및 공급 가능 업체/상품 관계 검증 필요'),
 '/api/v1/purchase/recommendation':('부분 발주 검토','공급업체 후보·7일 부분 필요량·목표/가능 발주일·효과 반환','data.recommendations/candidates/summary/projection_with_recommendation/comparison','PARTIAL','재고/위험 체인. MOQ·발주단위·운영 검토주기 미확정은 유지'),
 '/api/v1/analysis/run':('통합 분석','동일 자료·기준일·모델로 예측1회→재고→위험→부분 발주','data.forecast/inventory/risk/purchase/stages','PARTIAL','수요와 재고/발주 전제조건 모두 필요'),
 '/api/v1/evaluation/forecast':('성능 평가','요청으로 제공한 확정 실제값과 예측값을 동일 키로 평가','data.overall/product/business/classification','OK; WAPE 미정의는 null+경고','동일 모델별 7일 전체 키/확정 실제값/완료 범위 필요')}

# 44단계 식별자별 분류. 43단계 이슈는 기존 TIME/PATH 행으로 연결해 중복 집계하지 않는다.
CLASSIFICATION={
 'SCHEMA_NN_forecast_runs.error_message':('데이터베이스 설계 담당자 협의 필요','Python 운영 코드 수정 필요;기존 명세서 보완 필요','추출 JSON NN이 설계 원문의 선택 컬럼과 불일치','현재 forecast_runs 0행으로 일상 계산에는 미발현','성공 실행의 NULL을 입력하거나 실제 저장할 때 충돌 가능','DB 설계 담당 + Python 검증 담당','P1: Oracle 연동 전','조건부 가능: 실제 DDL/NULL 정책 합의 후 스키마·검증 정리','필요: 원문/실제 DDL 확인','없음'),
 'HTTP_INPUT':('외부 연동 구현 필요','기존 명세서 보완 필요','현재 HTTP는 옵션 DTO와 내부 CSV만 사용','현 API의 CSV 분석은 가능; Oracle 거래 직접 전송은 불가','별도 수신 adapter/입력 DTO/마감 계약 없이는 실제 자료 연동 불가','Spring 연동 담당 + Python API 담당','P1: Oracle 연동 전','새 기능 범위이므로 별도 협의; 47단계 자동 포함 아님','필요: 전송·용량·타입·오류 계약','없음'),
 'SOURCE_POLICY':('향후 실제 운영 정책 결정 필요','외부 연동 구현 필요;기존 명세서 보완 필요','현재 모델 학습 출처가 SIMULATED로 고정','현재 모의 CSV 결과에 영향 없음','실자료 ACTUAL/REPORTED는 정책 검토 오류; 출처를 속여 통과시키면 안 됨','AI 담당 + 업무 데이터 담당','P1: 실자료 사용 전','단순 우회 수정 불가; 실제 자료/모델 정책과 평가 계획 승인 필요','필요: 출처·모델 정책','없음'),
 'COLLECTION_CLOSURE':('향후 실제 운영 정책 결정 필요','데이터베이스 설계 담당자 협의 필요;외부 연동 구현 필요','수집 마감/전체 상태 이력이 기존 컬럼만으로 표현되지 않음','인증된 모의 snapshot 조건에서만 해석 가능','지연 확정·과거 시점 복원·미래 누출 방지 보증이 필요','업무 담당 + DB 조회 담당 + AI 담당','P1: 실자료 사용 전','metadata 검증 보완은 후보; 없는 과거 이력은 코드로 복원 불가','필요: snapshot·마감·변경 정책','없음'),
 'VIEW_SQL':('데이터베이스 설계 담당자 협의 필요','기존 명세서 보완 필요','설계서가 View 목적만 정의하고 SQL/alias/일부 시점 의미를 미정의','현재 원장 기반 Python 계산에는 영향 없음','View 자료만 전달하면 컬럼·집계단위·주문 확정일 의미가 다를 수 있음','DB 설계 담당 + 조회 담당','P1: View 기반 연동 전','우선 정의 확인; Python 코드만으로 확정 불가','필요: 실제 View/DDL와 날짜 의미','없음'),
 'UNUSED_22_HEADERS':('Python 운영 코드 수정 필요','외부 연동 구현 필요;기존 명세서 보완 필요','정식 스키마 전체 헤더와 논리 분석 테이블을 분리하지 않은 입력 경계','현재 CSV22표/빈 계정 표에서는 동작','16개 업무 표만 보내면 누락 오류; 계정 내용을 보내서는 안 됨','Python 입력 담당 + Spring 연동 담당','P1: 외부 자료 입력 전','가능 후보: 입력계약·빈 헤더/이전22표 호환성 회귀 필수','필요: 허용 입력 범위 합의','없음'),
 'IDENTIFIER_WIDTH':('Python 운영 코드 수정 필요','외부 연동 구현 필요;현재 기능에 영향 없는 참고 사항','NUMBER(19)/Java Long/JS number/pandas 수치 범위가 다름','현재 V4 ID는 안전 범위로 검증됨','큰 ID 정밀도 손실/오버플로가 발생할 수 있음','Python 타입 담당 + Java DTO 담당 + DB 담당','P1: 운영 ID 범위 확정 전','가능 후보: 허용 범위/전송형식 확정 후 정수 보존·범위 검증','필요: Long 범위 또는 BigInteger/전송 규약','없음'),
 'VARCHAR_CSV_INFERENCE':('Python 운영 코드 수정 필요','기존 명세서 보완 필요','CSV 자동 타입 추론과 VARCHAR 원문 보존 정책 부재','사업자번호 앞자리0 손실; 예측은 business_id를 써서 수량 영향 없음','번호·코드·연락처 등 문자열을 손실 상태로 연동할 수 있음','Python 입력 담당','P1: 문자열 정보 사용 전','가능 후보: 명시 dtype와 문자열 보존; 기존 예측 회귀 필요','실무 검토 필요; 원문 보존은 DB 구조 변경 없음','없음'),
 'PK_MODEL_ALIGNMENT':('외부 연동 구현 필요','향후 실제 운영 정책 결정 필요','모델 파일의 business/product 키와 Oracle PK가 독립적으로 생성될 수 있음','현 CSV PK와 모델 매핑에서는 동작','같은 상품이어도 다른 PK면 모델 매핑 불가','DB 시드/조회 담당 + AI 담당','P1: 실자료 모델 연결 전','대응 규칙 합의 후 검토; 묵시적 재학습으로 해결하지 않음','필요: 동일 PK 또는 명시 양방향 대응','없음'),
 'ROUNDING_SUM':('향후 실제 운영 정책 결정 필요','기존 명세서 보완 필요;현재 기능에 영향 없는 참고 사항','원 실수 합계 표시와 일별 NUMBER(12,2) 저장 반올림 경계가 다름','원 예측은 유지; 표시는282379.09, 행별 저장합282379.14','화면/저장 집계의0.05kg 차이를 오류로 오해할 수 있음','업무 담당 + DB 저장 담당 + AI 담당','P2: 저장/화면 합계 정의 시','합의 후 표시·저장 규칙 보완 후보; 임의 잔차 재배분 금지','필요: 합계 기준·반올림 경계','없음'),
 'STORAGE_SCOPE':('데이터베이스 설계 담당자 협의 필요','향후 실제 운영 정책 결정 필요','현재22표에는 재고 위험·부분 발주 권장 전용 저장 구조 없음','JSON 반환 기능은 정상','실제 발주/원장에 분석값을 저장하면 업무 의미가 훼손됨','DB 설계 담당 + 업무 담당','P2: 분석 이력 영속화 전','신규 저장 설계/승인 영역; Python 오류 수정만으로 해결 불가','필요: 저장 필요성과 범위 결정','없음'),
 'MOQ_REVIEW':('향후 실제 운영 정책 결정 필요','데이터베이스 설계 담당자 협의 필요','MOQ·운영 발주배수·검토주기 규칙 미확정','최종 발주량 null/PARTIAL은 의도된 제한','보호기간 전체량/실제 발주량을 확정할 수 없음','구매 업무 담당 + DB 담당 + AI 담당','P1: 실제 발주 판단 전','정책 승인 후만 반영 가능; 포장중량으로 대체 금지','필요: 수치·기간·승인 절차','없음'),
 'HISTORY_RANGE':('기존 명세서 보완 필요','외부 연동 구현 필요;향후 실제 운영 정책 결정 필요','실행 최소30일과 전체 주문 이력이 필요한 특징을 혼동할 수 있음','현재 전체 V4 이력에서는 동작','30일만 추출하면 기존 주기/최근5회/누적소비와 다른 예측 가능','AI 담당 + 데이터 조회 담당','P1: 입력 조회 범위 확정 전','명세·추출 계약 보완 가능; 요약 상태 입력 기능은 별도 범위','필요: 이력 범위와 증분 정책','없음'),
 'SECURITY_BOUNDARY':('외부 연동 구현 필요','향후 실제 운영 정책 결정 필요;기존 명세서 보완 필요','현재 로컬 분석 서비스에 인증/권한 기능 없음','사업자 필터는 조회 권한 보증이 아님','서비스가 외부에 노출되면 사업자 자료 접근 위험','Spring 보안 담당 + 서비스 운영 담당','P1: 다른 시스템/사용자 접근 전','새 보안 기능은 별도 합의; 필터를 인증으로 문구 변경만 해서는 안 됨','필요: 인증 주체·사업자 범위·서비스 간 보호','없음'),
 'TIME_DISPLAY_47':('Python 운영 코드 수정 필요','기존 명세서 보완 필요','render에서 AnalysisResult.child를 만들 때 elapsed_seconds를 전달하지 않음','실제 계산이 있어도 헤더가0일 수 있음; 수량 영향 없음','모니터링/timeout 판단을 잘못할 수 있음','Python 서비스/API 담당','P1: 관측 정보 신뢰성','47단계 수정 후보로 명시 유지; 현재는 기존 실측/api_timing 사용','동작 영향/회귀 범위 검토 필요','43-시간표시'),
 'PATH_47':('Python 운영 코드 수정 필요','기존 명세서 보완 필요;외부 연동 구현 필요','과거 생성기의 절대경로 저장과 소비 규약이 일치하지 않았음','43단계 저장예측 로더는 수정; 과거 writer/연구·검증 경로는 잔존','신규 결과 이동/이전 형식 재사용/다른 OS 범위에서 재발 가능','Python 저장·로딩 담당 + 실행 도구 담당','P1: 이동/전달 범위 확정 전','47단계 후보: 식별자/상대참조·신구호환·선택기능 이동 검증; 전체 범위 승인 필요','필요: 지원할 실행 범위/호환 규칙','43-신규절대경로;43-신구호환;43-운영범위이동성')}

def issue_table():
    source=ROOT/'data/processed_v4/oracle_mapping_stage_44/oracle_mapping_gaps_44.csv';original=list(csv.DictReader(source.open(encoding='utf-8-sig')))
    check('44_gap_count_16',len(original)==16);check('44_gap_ids_unique',len({r['code'] for r in original})==16);check('all_gap_classifications',set(CLASSIFICATION)=={r['code'] for r in original})
    output=[]
    for item in original:
        primary,secondary,cause,current,future,owner,priority,stage47,approval,related=CLASSIFICATION[item['code']]
        output.append(dict(issue_id=item['code'],source_stage=44,source_fact=item['confirmed_fact'],classification_primary=primary,classification_secondary=secondary,cause=cause,current_impact=current,future_impact=future,responsible_area=owner,priority=priority,stage47_eligibility=stage47,team_approval_or_discussion=approval,related_stage43_items=related,counting_rule='동일44행에43관련항목연결;43문제별도가산없음',status='미수정/문서분류만'))
    rows('api_integration_issues_45.csv',output)
    return output

def generate():
    from api.main import create_app
    from api.schemas import AnalysisRequest,EvaluationRequest,APIResponse
    from feedforecast import AnalysisService
    from feedforecast.model_manager import ModelManager
    from fastapi.testclient import TestClient
    app=create_app();schema=app.openapi();save('openapi_45.json',schema)
    actual={(method.upper(),path) for path,ops in schema['paths'].items() for method in ops if method in ['get','post']};check('10_actual_endpoints',len(actual)==10);check('detail_paths_match_implementation',set(DETAIL)=={path for _,path in actual});check('no_app_start_from_OpenAPI',not hasattr(app.state,'resources'))
    check('no_trade_train_or_Oracle_endpoints',not any(x in p.lower() for _,p in actual for x in ['train','oracle','login','create-order']))
    issues=issue_table();EXAMPLES=[];raw_payloads={};metadata_gets={};failed_calls=[]
    def blocked(*args,**kwargs):raise AssertionError('45단계 문서 작성에서 분석/모델 로딩/학습 호출 금지')
    # 자료 상태 응답의 기존 파일이42단계 status 응답에 덮여 있어 이 두 GET만 최소 추가 확인.
    with ExitStack() as guards:
        mocks=[]
        for name in ['forecast_demand','run_full_analysis','project_inventory','analyze_inventory_risk','recommend_purchase','evaluate_forecast','train_candidate']:mocks.append(guards.enter_context(patch.object(AnalysisService,name,side_effect=blocked)))
        model_load=guards.enter_context(patch.object(ModelManager,'load_pair',side_effect=blocked))
        with TestClient(app,raise_server_exceptions=False) as client:
            for path in ['/health','/api/v1/data/status']:
                response=client.get(path);check('metadata_GET_'+path,response.status_code==200);metadata_gets[path]=response.json()
            for label,path,body,expected in [('missing_body','/api/v1/forecast/demand',None,422),('horizon_unsupported','/api/v1/forecast/demand',{'horizon_days':8},422),('bad_date','/api/v1/forecast/demand',{'forecast_base_date':'invalid'},422),('model_version_not_request_field','/api/v1/forecast/demand',{'model_version':'UNSUPPORTED_REQUEST_FIELD'},422),('transaction_input_unsupported','/api/v1/forecast/demand',{'tables':{}},422),('unknown_business','/api/v1/forecast/demand',{'business_id':999999},404),('wrong_business_product','/api/v1/forecast/demand',{'business_id':2,'product_id':1},400)]:
                response=client.post(path,json=body) if body is not None else client.post(path);check('minimal_negative_'+label,response.status_code==expected);failed_calls.append(dict(label=label,request={'method':'POST','path':path,'headers':{'Content-Type':'application/json'},'body':body},http_status=response.status_code,response=response.json(),provenance={'kind':'stage45_TestClient_minimal_input_check','analysis_executed':False}))
            response=client.get('/api/v1/forecast/demand');check('method_405',response.status_code==405)
        check('no_analysis_method_calls',all(m.call_count==0 for m in mocks));check('no_model_load_pair_calls',model_load.call_count==0)
    save('minimal_metadata_checks_45.json',dict(kind='TestClient ASGI; Uvicorn 재실행 아님',responses=metadata_gets,analysis_calls=0,model_weight_loads=0))
    all_scenarios=list(schema['components']['schemas']['AnalysisRequest']['properties']['scenarios']['items']['enum']);body={'detail':'farm','scenarios':all_scenarios}
    reference=ROOT/'data/processed_v4/fastapi_stage_42'
    files={'/api/v1/status':'status_response_42.json','/api/v1/models/current':'current_response_42.json','/api/v1/forecast/demand':'forecast_response_42.json','/api/v1/inventory/projection':'inventory_projection_response_42.json','/api/v1/inventory/risk':'inventory_risk_response_42.json','/api/v1/purchase/recommendation':'purchase_recommendation_response_42.json','/api/v1/analysis/run':'full_response_42.json','/api/v1/evaluation/forecast':'evaluation_response_42.json'}
    evaluation_body=schema['components']['schemas']['EvaluationRequest']['example']
    for method,path in sorted(actual):
        if path in metadata_gets:
            response=metadata_gets[path];provenance=dict(kind='stage45_minimal_TestClient_GET',reference='minimal_metadata_checks_45.json',analysis_executed=False)
        else:
            file=reference/files[path];response=json.loads(file.read_text(encoding='utf-8'));provenance=dict(kind='historical_actual_Uvicorn_HTTP_stage42',reference=ref(file),sha256=sha(file),audit_only_not_runtime_input=True,not_rerun_stage45=True)
        request_body=None if method=='GET' else evaluation_body if '/evaluation/' in path else {**body,**({'reuse_saved_forecast':True} if path in ['/api/v1/inventory/projection','/api/v1/inventory/risk','/api/v1/purchase/recommendation'] else {})}
        if method=='POST':
            cls=EvaluationRequest if '/evaluation/' in path else AnalysisRequest;cls.model_validate(request_body);check('example_request_schema_'+path,True)
        if path!='/health':APIResponse.model_validate(response);check('example_response_base_schema_'+path,True)
        else:check('health_is_not_AnalysisResult',set(response)=={'status','application','api_version'})
        counts={};short=excerpt(response,counts=counts);check('example_original_values_not_changed_'+path,matches_excerpt(short,response))
        fields=field_types(response)
        EXAMPLES.append(dict(endpoint=path,request={'method':method,'path':path,'headers':{'Content-Type':'application/json'} if method=='POST' else {},'body':request_body},http_status=200,response=short,response_is_excerpt=any(n>2 for k,n in counts.items() if not k.endswith('.stages')),full_table_row_counts=counts,excerpt_rule='테이블 배열 앞2행만 표시. 스칼라·메타데이터·경고·stages는 원값 유지. 행수는 밖의full_table_row_counts 참조',provenance=provenance,response_field_catalog=[dict(path=k,observed_JSON_types=sorted(v),observed_null='null' in v,required_by_OpenAPI='schema 참조; 추가 data 필드는 자유 object이므로 관측 필수와 혼동 금지') for k,v in sorted(fields.items())]))
        raw_payloads[path]=response
    # 문서와 실제 DTO의 차이를 숨기지 않는다. 허용되지 않는 옵션은 스키마검증으로만 확인.
    for label,payload in [('ID_string',{'business_id':'1'}),('horizon_float',{'horizon_days':7.0}),('horizon_bool',{'horizon_days':True}),('unknown_option',{'unsupported':True}),('duplicate_scenario',{'scenarios':['BASE','BASE']})]:
        try:AnalysisRequest.model_validate(payload)
        except ValueError:check('custom_request_constraint_'+label,True)
        else:check('custom_request_constraint_'+label,False)
    AnalysisRequest.model_validate({});check('empty_object_body_is_valid',True)
    current_model=json.loads((ROOT/'data/operational_models_v4_39_1/latest.json').read_text(encoding='utf-8'))['version'];check('historical_model_version_still_current',raw_payloads['/api/v1/models/current']['data']['version']==current_model)
    # 검증에 사용한 정보만 보관한다. 미래 제안 DTO를 현 요청 예제로 사용하지 않는다.
    save('api_request_response_examples_45.json',dict(api_base_url_example='http://127.0.0.1:8000',base_url_is_configurable=True,current_supported_endpoints=EXAMPLES,negative_examples=failed_calls,illustrative_only_requests=[dict(label='기본 통합 요청',request={'method':'POST','path':'/api/v1/analysis/run','body':{}},execution_status='유효한현재스키마 예시;45단계분석미실행'),dict(label='사업자·상품 선택',request={'method':'POST','path':'/api/v1/forecast/demand','body':{'business_id':1,'product_id':1,'horizon_days':7,'detail':'product'}},execution_status='스키마/현재ID관계 확인;45단계분석미실행')],Oracle_transaction_envelope_is_not_supported_by_current_HTTP=True,source_notes='원 JSON 파일은 미변경. 발췌 JSON은 그대로 실행한 새 응답이 아니며 기록 시점을 따름. 평가 응답은 소규모2020 테스트수치 평가이지 운영 모델 실측성능이 아님.'))
    endpoint_rows=[]
    for method,path in sorted(actual):
        name,purpose,fields,success,prereq=DETAIL[path];op=schema['paths'][path][method.lower()]
        request_ref=op.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','')
        endpoint_rows.append(dict(name=name,method=method,path=path,url_example='http://127.0.0.1:8000'+path,description=purpose,request_schema=request_ref,body_required=op.get('requestBody',{}).get('required',False),request_fields='없음' if method=='GET' else 'predictions/actuals/actual_complete_through/actual_confirmed' if '/evaluation/' in path else '/'.join(AnalysisRequest.model_fields),response_fields=fields,normal_status=success,http_status='200;400/404/409/422/503/500(실제 경로별 조건은 guide),405메서드오류',unit='kg(수량/MAE/RMSE/Bias); WAPE %; 날짜/일수/boolean은 각필드 의미' if method=='POST' else 'metadata',prerequisites=prereq,limitations='외부거래수신/Oracle/인증/자동학습/실제발주 없음; detail별필드/시점제약은 guide'))
    rows('api_endpoint_summary_45.csv',endpoint_rows)
    # 현재 라우터 정의, OpenAPI, 문서 요약의 경로/Method 및 DTO 연결을 교차 대조한다.
    router_tree=ast.parse((ROOT/'api/routes.py').read_text(encoding='utf-8'));decorated=set()
    for node in router_tree.body:
        if isinstance(node,ast.FunctionDef):
            for decorator in node.decorator_list:
                if isinstance(decorator,ast.Call) and isinstance(decorator.func,ast.Attribute) and decorator.func.attr in ['get','post']:decorated.add((decorator.func.attr.upper(),ast.literal_eval(decorator.args[0])))
    check('source_route_decorators_equal_OpenAPI',decorated==actual)
    check('CSV_endpoint_summary_equal_OpenAPI',{(x['method'],x['path']) for x in endpoint_rows}==actual)
    check('five_analysis_routes_same_request_schema',all(schema['paths'][p]['post']['requestBody']['content']['application/json']['schema']['$ref'].endswith('/AnalysisRequest') for p in DETAIL if p in ['/api/v1/forecast/demand','/api/v1/inventory/projection','/api/v1/inventory/risk','/api/v1/purchase/recommendation','/api/v1/analysis/run']))
    for cls in [AnalysisRequest,EvaluationRequest]:
        target=schema['components']['schemas'][cls.__name__];check('OpenAPI_fields_'+cls.__name__,set(target['properties'])==set(cls.model_fields));check('unknown_fields_forbidden_'+cls.__name__,target.get('additionalProperties') is False)
    check('response_payloads_json_standard',json.loads((OUT/'api_request_response_examples_45.json').read_text(encoding='utf-8')) is not None)
    return schema,endpoint_rows,EXAMPLES,issues

def documentation(schema,endpoints,examples,issues):
    table='\n'.join(f"| {r['method']} | `{r['path']}` | {r['name']} | {r['normal_status']} |" for r in endpoints)
    params=schema['components']['schemas']['AnalysisRequest']['properties'];parameter_rows=[]
    for k,v in params.items():
        typ='date string 또는 null' if k=='forecast_base_date' else '양의 integer 또는 null' if k in ['business_id','product_id'] else 'integer' if k=='horizon_days' else 'string' if k=='detail' else 'array[string]' if k=='scenarios' else 'boolean'
        default='["BASE"] (default_factory)' if k=='scenarios' else json.dumps(v.get('default'),ensure_ascii=False)
        allowed='ISO YYYY-MM-DD, 학습 종료일보다 뒤/확보완료 범위 안' if k=='forecast_base_date' else '>0, 실재ID/소속 검증; null=필터 없음' if k in ['business_id','product_id'] else '정수7만(7.0/true 거부)' if k=='horizon_days' else 'summary/product/farm' if k=='detail' else ', '.join(v['items']['enum'])+';1~7개,중복금지' if k=='scenarios' else 'true/false만(문자열거부)'
        parameter_rows.append(f'| `{k}` | {typ} | 선택 | `{default}` | {allowed} |')
    param_table='\n'.join(parameter_rows)
    details=[]
    extra={
      '/health':'공통 AnalysisResult 객체가 아니다. run_id/data/error는 없고 status/application/api_version의 간단한 응답이다. 빠른 생존 확인에 사용한다.',
      '/api/v1/status':'ready는 현재 자료 마감과 모델 metadata/해시 준비 확인이다. 모든 명시 날짜/상품 요청이 성공한다는 보장은 아니다. 실패 시503/409/500과 error를 확인한다.',
      '/api/v1/data/status':'coverage.orders/consumption은 확보 시작/종료와 incomplete_dates를 포함한다. confirmed는 인증된 자료 snapshot 의미이며 모든 헤더의 상태가CONFIRMED라는 뜻이 아니다. 전체 거래 행은 보내지 않는다.',
      '/api/v1/models/current':'data.training_from도 여기서 얻을 수 있다. 모델54개는 현재 metadata 기준이며 앱이 항상54개를 하드코딩한 것은 아니다. 파일을 deserialize하거나 학습하는 API가 아니다. GET query/body의 model_version 선택 기능도 없다.',
      '/api/v1/forecast/demand':'기본 detail=product는 product/weekly를 제공하고 farm은 제외한다. summary는 합계/행수/business만 반환한다. farm은 농가별 상세도 반환한다. product.predicted_kg, weekly.predicted_weekly_kg, business.predicted_kg가 수량이다. 표의 business_id/product_id/farm_id는 식별자다. 저장결과 재사용이면 operation은 saved_forecast가 될 수 있다.',
      '/api/v1/inventory/projection':'available의 book_stock_kg/available_stock_kg/unavailable_stock_kg를 구분한다. daily의 physical_stock_kg는 물리 잔고, net_stock_kg는 미충족 이월을 반영한 순재고이며 음수 부족 표시가 가능하다. 상세 원 컬럼은 예제 field_catalog에 있다. summary는 book_stock_kg/available_stock_kg/normal_scheduled_receipts_kg/overdue_receipts_excluded_kg/pending_confirmed_orders_kg를 포함한다. daily는summary에서 제외, lot_balance/shipping_conversion은farm에서만 제공한다.',
      '/api/v1/inventory/risk':'안전재고 미달(first_safety_breach)과 실제 수요 미충족(first_shortage_date/unmet_at_due_kg)은 다르다. product의 inventory_risk는 정상/주의/부족, supply_restricted는공급제한, data_status는자료 가정 설명이다. summary 상세에서는 product가scenario/business_id/product_id/inventory_risk/supply_restricted/data_status로 축약된다. 사업자/상품 필터 뒤 집계한다.',
      '/api/v1/purchase/recommendation':'recommendations의 pure_required_7d_kg/recommended_7d_kg는 부분 검토량이다. final_recommended_qty_kg는미확정 null, full_protection_calculable은false다. selected_supplier_id/lead_time_days/earliest_receipt_date/target_receipt_date/safety_order_date/shortage_last_order_date/feasible_order_date/past_order_deadline/normal_lead_can_prevent_first_shortage를 참고한다. 상태는 PARTIAL_7DAY_ONLY 등 행별 업무 설명이고 DB run_status가 아니다. comparison/projection_with_recommendation은farm에서만 제공한다. 과거 기준일의 모의 검토를 오늘 발주 지시로 사용하지 않는다.',
      '/api/v1/analysis/run':'data에 forecast/inventory/risk/purchase/stages를 묶는다. 수요 계산은한 번이다. stages에는각 단계 operation/status/elapsed_seconds/error가 있지만 실행시간 표시 결함은별도 주의한다. PARTIAL은 현재 발주 정책 제약이며 전 단계 실패를 의미하지 않는다. HTTP 오류 응답에서는 data가비워지므로 실패한 단계의 일부 계산값을 정상 결과로 소비하지 않는다.',
      '/api/v1/evaluation/forecast':'서버가 새 예측을 만들거나 모델을 선택/학습하는 API가 아니다. caller가예측/확정 실제값을 제공한다. data.overall은product_macro_mean과all_product_cases_micro, data.business는상품합산후지표, data.product는상품별지표다. MAE/RMSE/MAE_7days/Bias 단위kg, Bias=예측-실제, WAPE는%다. 실제합0이면WAPE=null+warning. 확률입력이있을때Accuracy/Precision/Recall/F1/Brier/FP/FN/actual_order_rate가classification에 나온다. source data_type 기본라벨은입력 수치의진위·출처를증명하지 않는다.'}
    for row in endpoints:
        path=row['path'];entry=next(x for x in examples if x['endpoint']==path)
        request='GET: body/query/path parameter 없음.' if row['method']=='GET' else 'POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.' if '/evaluation/' not in path else 'POST: 아래 EvaluationRequest 4필드 모두 필수.'
        details.append(f'''### {row['method']} {path} — {row['name']}
{row['description']}. {request}

반환 필드: `{row['response_fields']}`. 정상 업무 상태: **{row['normal_status']}**. 전제조건: {row['prerequisites']}.

{extra[path]}

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`{path}` 항목이다. 기록 출처: `{entry['provenance']['kind']}`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.
''')
    issues_table='\n'.join(f"| `{r['issue_id']}` | {r['classification_primary']} | {r['priority']} | {r['stage47_eligibility']} |" for r in issues)
    guide=f'''# FeedForecast AI Analysis API — 팀원 연동 명세 (45단계)

## 적용 범위와 읽는 순서
실제 api/routes.py, schemas.py, dependencies.py, error_handlers.py와 현재 app.openapi()를 기준으로 작성했다. 42단계의 실제 HTTP 응답,43단계 이동/성능 증빙,44단계 Oracle 매핑을 재사용했다. 이 문서는 현재 구현의 명세이며 미구현 기능의 완료 선언이 아니다. 기본 서비스는같은 PC의 로컬 내부 분석이며 인증·실제 사용자권한·Oracle연결·외부 공개 운영은 미구현이다.

기계 규격은 [openapi_45.json](openapi_45.json),10개 요약은 [api_endpoint_summary_45.csv](api_endpoint_summary_45.csv),실제/설명 예시는 [api_request_response_examples_45.json](api_request_response_examples_45.json),담당·우선순위는 [api_integration_issues_45.csv](api_integration_issues_45.csv)를 사용한다. OpenAPI의data는자유 object이며 모든 내부 행 스키마를 강제하지 않는다. 아래 명세와 예시의관측 field_catalog가 이를 보완한다. OpenAPI 자동 생성 설명예시의한국어 placeholder를 실제상태코드/실행값으로해석하지 않는다.

## 서버 주소와 실행
기본 Base URL은 `http://127.0.0.1:8000`, Content-Type은 `application/json`이다. Spring과Python이같은컴퓨터일때의주소다. 다른 호스트·컨테이너에서 localhost는각자자신이므로 별도 주소/네트워크/서비스간보호 합의가 필요하다. 이번명세는외부공개설정을만들지 않는다.

다음은각자환경에맞춰자리표시자를바꾸는일반예시다. 특정사용자명/가상환경명/원프로젝트경로가필수조건이아니다.
```powershell
Set-Location -LiteralPath '<본인 프로젝트 폴더>'
& '<본인 Python 인터프리터 전체 경로>' -B -X utf8 run_api.py
# 외부 작업 디렉터리/다른 포트에서는 아래 대안을 사용한다.
& '<본인 Python 인터프리터 전체 경로>' -I -B -X utf8 -m uvicorn api.main:app --app-dir '<본인 프로젝트 폴더>' --host 127.0.0.1 --port 8001
```
IntelliJ Script path는본인복사본의run_api.py, Python interpreter는호환환경, Working directory는프로젝트root로설정한다. `run_api.py`는기본8000에서앱을실행한다. 중복실행하지않고 포트충돌시다른프로그램을종료하지말고빈포트를선택한다. 종료는자신이시작한콘솔의Ctrl+C다. reload/다중worker/0.0.0.0을기본명령에추가하지않는다.

Swagger `/docs`, ReDoc `/redoc`, 원 OpenAPI `/openapi.json`. Swagger에서Try it out→body입력→Execute로호출한다. 표준UI의외부JS자원때문에완전오프라인브라우저화면까지검증한것은아니며JSON명세자체와API는구분한다.

검증환경은Python3.12.16, FastAPI0.163.1/Uvicorn0.54.0/Pydantic2.14.3/NumPy2.5.5/pandas3.1.1/scikit-learn1.9.1/joblib1.6.0이다. 직접·간접/선택프로토콜 버전후보는 [43단계requirements](../standalone_stage_43/standalone_requirements_43.txt), 파일구성은 [43단계실행안내](../standalone_stage_43/standalone_execution_guide_43.md)를참조한다. 필요한자료는기본110파일163.50MiB, 선택기능포함117파일164.04MiB였다. api/feedforecast/analysis순수정의4파일/스키마/OracleCSV22표와증빙/현재모델metadata·54가중치가필요하다. 저장예측재사용옵션은pointer/실행JSON/3CSV도필요하다. 같은PC·다른공백경로·외부cwd는검증했고,새가상환경설치/다른PC/다른OS는미검증이다.

## API 목록
| Method | 경로 | 이름 | 정상 업무 상태 |
|---|---|---|---|
{table}

문서UI3주소는업무API10개개수에포함하지않는다. 현재모델명은TWO_STAGE_RF_HARD, 활성버전은`tsrfh_20261120_20261127T150105_ffd792f4`다. 이값은현재snapshot 정보이며 모델버전요청필드는없다. 새환경에서는models/current 응답을확인한다. 모델학습/교체/거래등록/Oracle연결endpoint는없다.

## 분석 POST 공통 요청 — 5개 경로
forecast/demand, inventory/projection, inventory/risk, purchase/recommendation, analysis/run은모두AnalysisRequest를사용한다. **body 자체는필수이고 `{{}}`는유효**하다. 지원하지않는필드를보내면422다. 선택필드가null일때base/ID는생략과같지만 horizon/detail/scenarios/reuse에는임의null을넣지않는다.

| 필드 | JSON 자료형 | 필수 | 기본값 | 허용 범위/의미 |
|---|---|---|---|---|
{param_table}

필터는business/product 소속을검사하고출력범위를제한한다. 상품만지정할수있고알수없는ID는404, 서로다른사업자/상품조합은400이다. 없는상품을정상0kg로처리하지않는다. 필터가인증을보장하지않고현재분석입력자체를테넌트별로조회하는기능도아니다. `model_version`, `model_path`, `tables`는요청필드가아니다.

`detail=summary/product/farm`은반환상세범위이며새로운알고리즘을고르지않는다. scenarios는기존7시나리오중반환범위를선택하고발생확률을뜻하지않는다. 계산코어는기존시나리오를유지한다. `reuse_saved_forecast=true`는인증된같은입력/기준일/현재모델의저장39-1결과를읽는다. 다른날짜/버전충돌은409이며자동재학습/모델자동선택/과거원본경로우회로맞추지않는다. false는기본새계산이며결과캐시를조회하는것이아니다.

예시(실제지원스키마이나45단계분석은실행하지않음):
```json
{{"business_id":1,"product_id":1,"horizon_days":7,"detail":"product","scenarios":["BASE"],"reuse_saved_forecast":false}}
```
예측기준일을생략하면필요한자료가모든농가·상품에연속확보된최신공통완료일을선택한다. 최소30일은실행하한이며전체주기이력의충분조건이아니다. training_from<=training_to<base, 예측은base+1..7이다. 현재snapshot은학습종료2026-11-20,base2026-11-21,대상11-22~11-28이다. 오늘날짜를무조건base로보내지않는다. 현재모델학습종료일과같거나그이전base,완료범위밖base는409이며다른검증모델을자동으로찾지않는다.

## 평가 POST 요청
`predictions`, `actuals`, `actual_complete_through`, `actual_confirmed`4필드는필수다. predictions/actuals는각1~100000행의배열이고추가필드는거부한다. 날짜는ISO,사업자/상품/farm/horizon식별은JSON정수다. 요청은예시JSON의해당endpoint에실제로평가했던7일전체형식으로제공했다.

| 행 필드 | 자료형 | 필수/기본 | 의미 |
|---|---|---|---|
| business_id/product_id | 양의 integer | 필수 | 평가 식별 키;DB존재/권한을이API가증명하지는않음 |
| origin_date/forecast_date | ISO date string | 필수 | 기준일과예측일 |
| horizon_day | integer1..7 | 필수 | forecast-origin의일수와정확일치 |
| farm_id | 양의 integer 또는null | 선택/null | 농가단위는양쪽모든행에제공, 아니면모두생략 |
| predicted_kg | 유한 number ≥0 | predictions 필수 | 제공된예측수량 |
| model | string | predictions 선택/MODEL | 평가그룹라벨;모델선택/버전지정아님 |
| order_probability | number0..1 또는null | predictions 선택/null | 제공할때모든관련행에유한확률필요 |
| actual_kg | 유한 number ≥0 | actuals 필수 | 확정실제량 |

actual_confirmed는엄격boolean 필수이고false는503 자료미확정이다. 문자열true는422다. actual_complete_through는확정자료마감날짜이고예측대상실제값이이를넘으면평가거부다. 현재코드는마감이서울기준오늘보다미래이면409를반환한다. 각모델/사업자/상품/기준일(+농가)에7일전체가필요하며키불일치는400,7일미완성은503이다. 모델별중복은거부하고여러모델이같은실제값을공유할수있다. 빈/없는배열은HTTP스키마단계에서422이며Python직접호출의자료없음상태와구분한다. 외부행의출처·확정진위는caller의책임이다.

## 공통 응답과 Java 자료형
/health를제외하면AnalysisResult 필드를재사용한다. APIResponse가필수로요구하는것은status/operation/run_id/data이고warnings/error/api_version/data_version/data_type에는기본값이있다. 나머지는추가필드허용이므로서버정보/평가에서null이거나없을수있다. 조건부필드는아래와예시field_catalog를참조한다.

| 필드/유형 | 권장 Java 처리 | 의미/단위 |
|---|---|---|
| status/operation/run_id | String | run_id는불투명문자열UUID,숫자PK아님 |
| data_id/model_name/model_version | nullable String | 데이터식별자와모델버전은별도;모든응답에값이있는것아님 |
| forecast_base_date/start/end, training_to | nullable LocalDate 또는ISO String | 업무날짜; training_from은모델조회/metadata에서확인 |
| business_id/product_id/farm_id 등 | Long/필요범위BigInteger | 현재HTTP요청은integer. Oracle전체NUMBER19/문자열제안과구분 |
| *_kg, MAE/RMSE/MAE_7days/Bias | nullable BigDecimal/용도확인Double | kg;DB경계정밀도와모델실수를구분 |
| WAPE | nullable BigDecimal/Double | %,실제합0이면null |
| probability/importance/Accuracy 등 | nullable Double | 발생확률/지표;정의에따름 |
| 일수/행수/horizon | Integer 또는Long | 일/개수,기간7 |
| supply_restricted/urgent 등 | nullable Boolean | JSON boolean, DB Y/N문자와다름 |
| data | DTO/Map/JsonNode 등 선택 | 객체/배열,라이브러리를강제하지않음 |
| warnings/missing | List<String> | 가정/부분산정/자료부족설명 |
| error | nullable object | code/message/details;스택·내부경로없음 |

JSON null을숫자0/빈문자열로치환하지않고Java primitive 대신nullable wrapper를고려한다. quantity를float로불필요축소하지않는다. 현재모의자료의문자열사업자번호추론손실과NUMBER19범위문제는44문제목록에있으며API필드의미를임의확대해숨기지않는다. 응답의data_type=SIMULATED는현재서비스범위라벨이며평가요청수치의진위를검증했다는증거가아니다.

## Endpoint별 상세
{chr(10).join(details)}

## HTTP 오류와 업무 상태
HTTP200을전체업무정책확정으로해석하지않는다. OK는정상,WARNING은가정을포함한완료,PARTIAL은유효한일부산정이다. 현재권장발주PARTIAL/최종량null은구매발주가아니다. DATA_INSUFFICIENT/MODEL_UNAVAILABLE/INVALID_INPUT/FAILED는HTTP오류와함께확인한다. health만예외적으로간단한OK객체다. ERROR내용에없는정상수량을0으로추정하지않는다.

| HTTP | 대표 code/조건 | 클라이언트 조치 |
|---|---|---|
| 400 | BUSINESS_PRODUCT_MISMATCH / 평가키·수량·기간업무오류 | 소속·키·자료수정 |
| 404 | BUSINESS_NOT_FOUND / PRODUCT_NOT_FOUND / HTTP_ERROR(경로) | 대상·URL확인 |
| 405 | HTTP_ERROR(메서드) | 정확한GET/POST사용 |
| 409 | MODEL_DATE_RULE_VIOLATION / REQUESTED_DATE_NOT_COMPLETE / INPUT_VERSION_MISMATCH / MODEL_VERSION_MISMATCH | 날짜·현재모델·저장결과버전확인 |
| 422 | REQUEST_SCHEMA_INVALID | 필드·자료형·body·허용범위확인;불필요필드제거 |
| 503 | DATA_INSUFFICIENT/MODEL_UNAVAILABLE에매핑되는오류 | 자료/마감/파일/모델준비·정책확인 |
| 500 | INTERNAL_ERROR 또는 실행실패 | run_id와개발로그로조사 |

SOURCE_POLICY_REVIEW_REQUIRED는현재Python정책오류코드이고HTTP로매핑되면503이다. error_handlers에명시된SOURCE_POLICY_MISMATCH(409)와이름만보고혼동하지않는다. 현재HTTP는외부거래입력이없어새ACTUAL자료를직접전달하는사용법자체가미구현이다. 공통예외처리가JSONResponse를직접반환하므로오류본문에정상응답의추가메타데이터가항상있다고가정하지않는다. OpenAPI에선언한HTTP오류placeholder와예시파일의실제응답을구분한다.

## Spring Boot 호출 책임과 timeout
클라이언트종류는강제하지않는다. Base URL을설정으로분리하고JSON body를직렬화해POST, HTTP코드와업무status를차례로확인한뒤DTO/Map등으로소비한다. Content-Type/Accept application/json을사용할수있다. 오류본문과warnings/missing을로그·화면정책에따라다루며실제권한은인증된Spring주체로검사한다. request business_id만신뢰하거나Python의필터를권한검사로간주하지않는다. 현재로그인/서비스간인증/CORS전체허용은구현돼있지않다.

43단계실측은새프로세스첫통합HTTP22.816초,두번째15.070초,후속수요6.511초였다. 상세farm/7시나리오/같은PC조건이며서버startup/OS캐시/파일IO/응답량/동시대기에따라달라진다.41단계11.781초와42단계warm22.865/22.321초는측정범위가달라속도비율로비교하지않는다. 현재계산은동기threadpool과프로세스내잠금으로직렬화돼queue대기가가능하고다중워커/분산큐/부하시험은없다.

연결timeout과전체/read timeout을구분하고cold모델준비·계산·queue·JSON변환/전송까지여유를둔다. 예를들어개발환경에서전체120초부터검토할수있지만이는예시설정이지보장SLA가아니다. 자동retry는동일계산을다시실행하고queue를늘릴수있다. 요청중단/timeout이서버계산취소를보장하지않으며현재idempotency키/작업취소API도없다. 향후DB저장중복방지는별도규약이필요하다.

elapsed_seconds가0으로초기화되는표시결함은47단계대상이다. 0초계산으로해석하지말고외부HTTP실측과api_timing의측정범위를확인한다. api_timing.analysis_and_input_seconds는입력/계산/render까지이며최종인코딩/전송전체가아니다. json_conversion_seconds도필터/to_dict범위다. 문서에인용한43단계실측은기존증빙이며45단계에서재측정하지않았다.

## Oracle 연결 요약과 현재 사용할 수 없는 기능
현재바로사용가능한것은내부V4 CSV+현재모델의조회/수요/재고/위험/부분발주/JSON반환,프로세스내DF/records,제공된과거예측/실제값의평가다. Oracle실제접속·저장,외부거래JSON수신,실제수집마감의자동확인,실자료모델출처정책,사용자/서비스권한은미구현이다. [44단계입력예시](../oracle_mapping_stage_44/oracle_input_example_44.json)는미래제안이며현재요청body에복사하면안된다. Spring조회→명시입력adapter/DTO→Python과마감/ID/출처계약이추가로필요하다.

기존RANDOM_FOREST config와`TWO_STAGE_RF_HARD@버전`을applied_model_version에연결한다. 한상품당DB실행1건/7일결과,전체27상품이면27실행/189결과다. API UUID는NUMBER19 OraclePK가아니며각부모PK발급값을자식run_id에바인딩해야한다. API PARTIAL을DBFAILED로직접매핑하지않는다. 현재미래예측실제값은입력에없으므로evaluation기간/MAE/RMSE는NULL이고과거38/40-4점수를복사하지않는다. 현재달력상대상날짜가과거여도실제값확보를가정하지않는다.

DB MAE/RMSE는해당실행평가후NUMBER(12,4),수요는농가합산후NUMBER(12,2)HALF_UP이다. 원합표시282379.09kg과189일별저장행합282379.14kg의차이는서로다른반올림경계이며임의재배분하지않는다. 원예측은그대로다. 재고/위험/부분발주전용저장표는없고구매발주/원장에자동등록하면안된다. 실제DB제약·DDL/SQL·저장은미검증이다. 컬럼160개를복제하지않고 [44상세보고서](../oracle_mapping_stage_44/oracle_mapping_report_44.md),[컬럼매핑](../oracle_mapping_stage_44/oracle_python_input_mapping_44.csv),[저장예시](../oracle_mapping_stage_44/oracle_forecast_storage_example_44.json)를참조한다.

## 이슈 분류·47단계 검토 후보
44단계16개항목을정확히16행으로보존해원인/현재영향/미래영향/담당영역/우선순위/협의/47가능성을분류했다. 주분류와보조분류는중복될수있지만이슈개수는늘리지않았다. 우선순위P1/P2는이번검토제안이며팀업무할당이아니다.

| 이슈 | 주분류 | 우선순위 | 47단계 가능성/제한 |
|---|---|---|---|
{issues_table}

43단계관련항목의별도대응목록은아래와같다. 기존16건에추가합산하지않는다.

| 43단계 항목 | 현재 상태 | 44/45의 연결 ID |
|---|---|---|
| 저장예측 로더의 원PC절대경로 직접읽기 | 43에서현재root기준으로부분수정. 원문포인터는불변 | PATH_47의역사/부분완료 |
| elapsed_seconds 표시 | 미수정 | TIME_DISPLAY_47 |
| 신규결과writer의절대경로 저장 | 미수정 | PATH_47 |
| 기존/신규저장형식호환 | 추가정의·검증필요 | PATH_47 |
| 운영필요범위의이동독립성/과거도구 | API시험범위밖잔존 | PATH_47 |

47후보는시간헤더보존,문자열원문보존,정수정밀도/입력경계,저장참조·신구호환·선택기능검증등이다. DB NULL정책/View/PK/마감/실자료정책/MOQ/보안/저장범위는팀협의가우선이며코드만으로누락정책을만들수없다. 새adapter/Oracle/보안/저장설계는별도승인범위이고47에자동포함시키지않는다. 이번45단계는어느항목도실제로수정하지않았다.

## 검증과 다음 단계 경계
현재OpenAPI/라우터/DTO/요약표/예시의일치를검사했다. 과거전체응답은수치·상태·날짜를변경하지않고테이블앞2행을발췌했으며전체행수를별도로기록했다. 실제HTTP과거응답과45단계최소TestClient조회/스키마오류확인,설명용유효요청을구분했다.45단계에서Uvicorn/전체분석/15표재계산/44단계1051검사/학습을다시실행하지않았다.

46단계통합검증에사용할현재명세/OpenAPI/예시/이슈근거는준비됐다. 미구현Oracle연동이나다른PC배포까지준비완료라는뜻은아니다.46단계이후작업은진행하지않았다. 전체신규파일절대경로·용량·SHA256은 [manifest](api_documentation_output_manifest_45.csv)에있고자기파일은해시순환때문에제외한다.
'''
    save('api_integration_guide_45.md',guide)
    check('guide_has_all_endpoint_paths',all('`'+r['path']+'`' in guide or r['path'] in guide for r in endpoints))
    check('guide_analysis_fields_match',all('`'+k+'`' in guide for k in params))
    check('guide_all_16_issue_ids',all('`'+x['issue_id']+'`' in guide for x in issues))

def main():
    schema,endpoints,examples,issues=generate();documentation(schema,endpoints,examples,issues)
    before=json.loads((OUT/'preservation_before_45.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for name,h in before['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif sha(p)!=h:changed.append(name)
    check('existing_files_preserved',not changed and not missing)
    preservation=dict(files=before['files'],changed=changed,missing=missing,status='PASS' if not changed and not missing else 'FAIL');save('preservation_after_45.json',preservation)
    summary=dict(checks=len(CHECKS),passed=sum(x['status']=='PASS' for x in CHECKS),API_count=len(endpoints),issue_count=len(issues),stage43_items_double_counted=False,analyses_executed=0,models_loaded=0,model_training=False,Oracle_access=False,existing_code_modified=False,preservation=preservation,details=CHECKS)
    save('documentation_checks_45.json',summary)
    save('api_documentation_validation_45.md',f'''# API 명세 검증 — 45단계

검사 **{summary['passed']}/{summary['checks']}개 통과**, 실제 업무 API **10개**와 문서/CSV/OpenAPI의 Method·경로·요청 DTO가 일치한다. 현재 app.openapi()를 생성했으며 생성만으로 lifespan/분석을 실행하지 않았다. APIResponse의 자유 object 한계와 코드 수준의 strict/custom validator는 종합명세에 별도로 기록했다.

42단계의 실제 Uvicorn HTTP 응답8개를 재사용했다. 기존자료에 health와 독립 data/status 응답이 없어 이2개만 TestClient로 확인했다. 누락body/지원기간/날짜/모델버전옵션/거래payload/없는사업자/잘못된소속/메서드 오류도 분석 전 단계에서 최소 확인했다. 이는 실제 Uvicorn 서버 재실행이 아니며 전체 분석 재검증도 아니다. 분석7개 메서드와 ModelManager.load_pair에 실행 차단 대역을 설치했고 호출0을 확인했다. 모델 가중치 deserialize/예측/학습/Oracle접속은 없다.

예시는원응답 스칼라·메타데이터를 그대로 보존하며테이블배열만앞2행으로발췌했다. 원파일SHA256과프로젝트상대참조는감사용이지API실행입력이아니다. 발췌수치가원응답과일치하고기본응답스키마검증을통과했다. 전체행수와발췌상태는response객체밖에있다. 분석POST5개는같은AnalysisRequest이고모든필드선택이지만body자체필수다. 평가예시는7일자료와별도DTO로검증했다. 모델버전선택/외부거래입력/인증/Oracle저장을지원한다고표현하지않았다.

44단계CSV16개ID와분류CSV16개ID가정확히일치한다.43단계시간항목은TIME_DISPLAY_47,경로관련항목은PATH_47로연결해중복합산하지않았다.47단계가능성은후보/조건부/별도승인범위를구분했다. 문제는하나도수정하지않았다.

기존파일 **{before['files']}개 SHA256 변경0/누락0**. 현재운영코드·모델·데이터·이전보고서·ZIP을보존했다.44단계1051검사를반복하지않았고15표전체재계산도하지않았다.45단계문서작성까지만완료했으며46단계이후는진행하지않았다. 상세검사 documentation_checks_45.json, 보존 preservation_after_45.json.
''')
    print(json.dumps({k:v for k,v in summary.items() if k!='details'},ensure_ascii=False),flush=True)
    files=sorted([p for p in OUT.rglob('*') if p.is_file() and p.name!='api_documentation_output_manifest_45.csv']+[Path(__file__).resolve()]);rows('api_documentation_output_manifest_45.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p)) for p in files])

if __name__=='__main__':main()
