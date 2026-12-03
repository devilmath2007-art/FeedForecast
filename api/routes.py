"""Router/Endpoint: GET은 조회, POST는 분석 요청이며 거래 등록을 하지 않는다."""
from fastapi import APIRouter,Depends
from feedforecast import AnalysisResult,Status
from .schemas import AnalysisRequest,EvaluationRequest,APIResponse
from .dependencies import resources
from .error_handlers import result_http
from .config import NAME,VERSION

router=APIRouter()
ERRORS={400:{'description':'업무 입력/평가 키 오류'},404:{'description':'사업자/상품 없음'},409:{'description':'날짜/버전 충돌'},422:{'description':'요청 스키마 오류'},503:{'description':'데이터/모델 사용 불가'},500:{'description':'내부 오류'}}
for code,example in ERRORS.items():
    example['content']={'application/json':{'example':{'status':'INVALID_INPUT' if code<500 else 'MODEL_UNAVAILABLE' if code==503 else 'FAILED','operation':'http_request','run_id':'실행 식별자','data':{},'error':{'code':'REQUEST_SCHEMA_INVALID' if code==422 else '업무별 오류 코드','message':example['description'],'details':{}}}}}

@router.get('/health',tags=['System'],summary='가벼운 서버 생존 확인')
def health():return {'status':'OK','application':NAME,'api_version':VERSION}

def data_status(r):
    b=r.bundle();resolved=r.require(r.service.resolve_forecast_base_date(b));d=resolved.data
    return resolved.child('data_status',data={'data_version':'V4','data_type':'SIMULATED','data_available':True,'confirmed':True,'coverage':b.metadata['coverage'],'history_from':d['history_from'],'latest_completed_date':resolved.forecast_base_date,'base_date_selectable':True,'business_count':int(b.frames['businesses'].business_id.nunique()),'product_count':int(b.frames['products'].product_id.nunique())},warnings=['현재 자료는 모의 데이터이며 인증된 CSV 스냅샷입니다.']).to_dict()

@router.get('/api/v1/data/status',tags=['System'],response_model=APIResponse,responses=ERRORS,summary='데이터 확보·확정 상태 확인')
def get_data_status(r=Depends(resources)):
    with r.lock:return data_status(r)

@router.get('/api/v1/models/current',tags=['Models'],response_model=APIResponse,responses=ERRORS,summary='현재 운영 모델 메타데이터와 파일 해시 조회')
def model_current(r=Depends(resources)):
    with r.lock:
        result=r.service.get_model_info();err=result_http(result)
        if err is not None:return err
        m=result.data['metadata'];public={k:m.get(k) for k in ['model_name','version','model_count','training_from','training_to','threshold','trained_horizon','is_simulated','features','feature_dtype']};public['model_available']=True
        return result.child('model_current',data=public).to_dict()

@router.get('/api/v1/status',tags=['System'],response_model=APIResponse,responses=ERRORS,summary='서버와 별개인 실제 분석 준비 상태')
def status(r=Depends(resources)):
    with r.lock:
        d=data_status(r);info=r.require(r.service.get_model_info());m=info.data['metadata']
        return info.child('service_status',forecast_base_date=d['forecast_base_date'],data={'ready':True,'data_available':True,'model_available':True,'data_type':'SIMULATED','latest_completed_date':d['forecast_base_date'],'active_model_version':m['version'],'missing':[]},warnings=d['warnings']).to_dict()

@router.post('/api/v1/forecast/demand',tags=['Forecast'],response_model=APIResponse,responses=ERRORS,summary='기존 HARD 모델의 7일 예상 주문량(kg)',description='최신 완료일 기준. training_to < forecast_base_date. 농가 상세는 detail=farm. 자동 학습·저장 없음.')
def forecast(q:AnalysisRequest,r=Depends(resources)):return r.execute('forecast',q)

@router.post('/api/v1/inventory/projection',tags=['Inventory'],response_model=APIResponse,responses=ERRORS,summary='LOT·MAX 정책의 예상 재고(kg)')
def projection(q:AnalysisRequest,r=Depends(resources)):return r.execute('projection',q)

@router.post('/api/v1/inventory/risk',tags=['Inventory'],response_model=APIResponse,responses=ERRORS,summary='안전재고 미달과 실제 수요 미충족 구분')
def risk(q:AnalysisRequest,r=Depends(resources)):return r.execute('risk',q)

@router.post('/api/v1/purchase/recommendation',tags=['Purchase'],response_model=APIResponse,responses=ERRORS,summary='부분 발주 검토량과 공급업체 후보',description='검토주기·발주단위·MOQ 미확정: PARTIAL, 최종 발주량 null. 실제 거래를 생성하지 않습니다.')
def purchase(q:AnalysisRequest,r=Depends(resources)):return r.execute('purchase',q)

@router.post('/api/v1/analysis/run',tags=['Analysis'],response_model=APIResponse,responses=ERRORS,summary='한 번의 예측으로 재고·위험·발주 통합 분석')
def full(q:AnalysisRequest,r=Depends(resources)):return r.execute('full',q)

@router.post('/api/v1/evaluation/forecast',tags=['Evaluation'],response_model=APIResponse,responses=ERRORS,summary='확정 실제값을 이용한 과거 예측 성능 평가',description='동일 키의 7일 전체 자료 필요. WAPE 분모 0은 null. 모델 학습은 호출하지 않습니다.')
def evaluate(q:EvaluationRequest,r=Depends(resources)):
    import pandas as pd
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from feedforecast.exceptions import AnalysisError
    if q.actual_complete_through>datetime.now(ZoneInfo('Asia/Seoul')).date():raise AnalysisError('REQUESTED_DATE_NOT_COMPLETE','미래 실제값은 확정 평가할 수 없습니다.')
    with r.lock:
        p=pd.DataFrame([x.model_dump(exclude_none=True) for x in q.predictions]);a=pd.DataFrame([x.model_dump(exclude_none=True) for x in q.actuals])
        result=r.service.evaluate_forecast(p,a,actual_complete_through=q.actual_complete_through,actual_confirmed=q.actual_confirmed);err=result_http(result)
        if err is not None:return err
        result.data.pop('matched',None)
        if not result.data['overall'].WAPE.notna().all():result.warnings.append('실제값 합계가 0인 WAPE는 정의 불가(null)입니다.')
        return result.to_dict()
