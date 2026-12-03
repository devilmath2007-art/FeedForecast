"""Pydantic Schema: HTTP JSON의 형식만 검증하고 계산은 서비스에 위임한다."""
from datetime import date
from typing import Literal,Any
from pydantic import BaseModel,ConfigDict,Field,StrictInt,field_validator

Scenario=Literal['BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']

class StrictSchema(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class AnalysisRequest(StrictSchema):
    forecast_base_date:date|None=Field(None,description='생략 시 공통 최신 완료일. 학습 종료일보다 뒤여야 합니다.')
    horizon_days:Literal[7]=Field(7,description='기존 검증 범위인 7일만 지원합니다.')
    business_id:StrictInt|None=Field(None,gt=0,description='출력 사업자 필터이며 접근 권한 검증이 아닙니다.')
    product_id:StrictInt|None=Field(None,gt=0,description='기존 상품 ID. 사업자 소속을 확인합니다.')
    detail:Literal['summary','product','farm']=Field('product',description='기본 상품 단위, 농가 상세는 farm으로 명시합니다.')
    scenarios:list[Scenario]=Field(default_factory=lambda:['BASE'],min_length=1,max_length=7,description='기존 공급 시나리오. 발생 확률이 아닙니다.')
    reuse_saved_forecast:bool=Field(False,strict=True,description='인증된 동일 입력/날짜/운영모델의 39-1 결과만 재사용합니다.')
    @field_validator('forecast_base_date',mode='before')
    @classmethod
    def iso_date(cls,value):
        if value is not None and not isinstance(value,date):
            if not isinstance(value,str) or len(value)!=10:raise ValueError('YYYY-MM-DD 날짜 문자열이 필요합니다.')
            date.fromisoformat(value)
        return value
    @field_validator('horizon_days',mode='before')
    @classmethod
    def integer_horizon(cls,value):
        if type(value) is not int:raise ValueError('예측 기간은 정수 7입니다.')
        return value
    @field_validator('scenarios')
    @classmethod
    def unique_scenarios(cls,value):
        if len(set(value))!=len(value):raise ValueError('시나리오 중복은 허용하지 않습니다.')
        return value
    model_config=ConfigDict(extra='forbid',json_schema_extra={'example':{'horizon_days':7,'detail':'product','scenarios':['BASE']}})

class EvaluationKey(StrictSchema):
    business_id:StrictInt=Field(gt=0)
    product_id:StrictInt=Field(gt=0)
    farm_id:StrictInt|None=Field(None,gt=0)
    origin_date:date
    forecast_date:date
    horizon_day:StrictInt=Field(ge=1,le=7)
    @field_validator('origin_date','forecast_date',mode='before')
    @classmethod
    def date_strings(cls,value):return AnalysisRequest.iso_date(value)
class PredictionRow(EvaluationKey):
    predicted_kg:float=Field(ge=0)
    model:str='MODEL'
    order_probability:float|None=Field(None,ge=0,le=1)
class ActualRow(EvaluationKey):
    actual_kg:float=Field(ge=0)
class EvaluationRequest(StrictSchema):
    predictions:list[PredictionRow]=Field(min_length=1,max_length=100000)
    actuals:list[ActualRow]=Field(min_length=1,max_length=100000)
    actual_complete_through:date=Field(description='실제값 수집이 확정된 마지막 날짜')
    actual_confirmed:bool=Field(strict=True,description='미확정이면 평가를 거부합니다.')
    model_config=ConfigDict(extra='forbid',json_schema_extra={'example':{'predictions':[dict(business_id=1,product_id=1,origin_date='2020-01-01',forecast_date=f'2020-01-{h+1:02}',horizon_day=h,predicted_kg=float(h+1)) for h in range(1,8)],'actuals':[dict(business_id=1,product_id=1,origin_date='2020-01-01',forecast_date=f'2020-01-{h+1:02}',horizon_day=h,actual_kg=float(h)) for h in range(1,8)],'actual_complete_through':'2020-01-08','actual_confirmed':True}})

class APIResponse(BaseModel):
    """AnalysisResult 필드를 보존하고 HTTP 전달 정보만 추가한다."""
    model_config=ConfigDict(extra='allow',json_schema_extra={'example':{'status':'PARTIAL','operation':'run_full_analysis','run_id':'요청별 실행 식별자','data':{'설명':'실제 요청의 계산 결과를 반환합니다. 단위 kg, 미확정 최종량 null.'},'warnings':['검토주기·발주단위·MOQ 미확정'],'error':None,'api_version':'v1','data_version':'V4','data_type':'SIMULATED'}})
    status:str
    operation:str
    run_id:str
    data:dict[str,Any]
    warnings:list[str]=Field(default_factory=list)
    error:dict[str,Any]|None=None
    api_version:str='v1'
    data_version:str='V4'
    data_type:str='SIMULATED'
