"""업무 상태와 HTTP 오류를 구분하고 내부 경로/스택을 응답에서 숨긴다."""
import logging
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from feedforecast import AnalysisResult,Status
from feedforecast.exceptions import AnalysisError,translate

LOG=logging.getLogger('feedforecast.api')

def failure(code,message,http_status=400,status=Status.INVALID_INPUT):
    result=AnalysisResult(status,'http_request',error={'code':code,'message':message,'details':{}})
    return JSONResponse(result.to_dict(),status_code=http_status)

def result_http(result):
    if result.succeeded:return None
    code=(result.error or {}).get('code','ANALYSIS_FAILED')
    LOG.error('analysis failure run=%s operation=%s error=%r',result.run_id,result.operation,result.error)
    if code in ['BUSINESS_NOT_FOUND','PRODUCT_NOT_FOUND']:http=404
    elif code in ['BUSINESS_PRODUCT_MISMATCH']:http=400
    elif code in ['MODEL_DATE_RULE_VIOLATION','REQUESTED_DATE_NOT_COMPLETE','INPUT_VERSION_MISMATCH','SOURCE_POLICY_MISMATCH','MODEL_VERSION_MISMATCH']:http=409
    elif result.status in [Status.DATA_INSUFFICIENT,Status.MODEL_UNAVAILABLE]:http=503
    elif result.status==Status.FAILED:http=500
    else:http=400
    message={400:'분석 입력 또는 평가 키를 확인하세요.',404:'요청한 사업자 또는 상품이 없습니다.',409:'요청과 현재 데이터·모델의 날짜 또는 버전이 충돌합니다.',503:'필수 데이터 또는 운영 모델을 사용할 수 없습니다.',500:'내부 분석 실행에 실패했습니다. 실행 ID로 로그를 확인하세요.'}[http]
    # 원본 예외 메시지는 로그에만 보관한다. 데이터/절대경로를 클라이언트에 보내지 않는다.
    public=result.child(result.operation,data={},error={'code':code,'message':message,'details':{}})
    return JSONResponse(public.to_dict(),status_code=http)

def install(app):
    @app.exception_handler(RequestValidationError)
    async def validation(request,exc):
        return failure('REQUEST_SCHEMA_INVALID','요청 필드·자료형·날짜·지원 범위를 확인하세요.',422)
    @app.exception_handler(AnalysisError)
    async def analysis(request,exc):
        r=AnalysisResult(exc.status,'http_request',error={'code':exc.code,'message':str(exc),'details':exc.details});return result_http(r)
    @app.exception_handler(HTTPException)
    async def http_error(request,exc):return failure('HTTP_ERROR','요청 경로 또는 HTTP 메서드를 확인하세요.',exc.status_code)
    @app.exception_handler(Exception)
    async def unexpected(request,exc):
        LOG.exception('unhandled request failure')
        if isinstance(exc,FileNotFoundError):return failure('FILE_NOT_FOUND','필수 데이터 또는 운영 모델을 사용할 수 없습니다.',503,Status.DATA_INSUFFICIENT)
        return failure('INTERNAL_ERROR','내부 처리 오류가 발생했습니다.',500,Status.FAILED)
