"""웹 명시 실행/불변 이력. 기존 v1 API/OpenAPI 계약은 유지한다."""
import csv,io,json,threading
from datetime import date,datetime,timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter,Request,Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from feedforecast.web_result_store import WebDataError
from feedforecast.web_jobs import WebJobs,OPERATIONS

class RunRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    operations:list[Literal['forecast','data_check','daily_statistics','statistics','correlation_moving','farm_summary','inventory','inventory_risk','purchase','inventory_scenarios','research_evaluation']]=Field(min_length=1,max_length=11)
    research_dataset_id:str|None=Field(None,pattern=r'^research55_\d{3}$')
    research_model:str|None=Field(None,max_length=80)
    research_origin_date:date|None=None
    forecast_source:str=Field('legacy',pattern=r'^(legacy|compute|[a-f0-9]{32})$')
    scenarios:list[Literal['BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']]|None=Field(None,min_length=1,max_length=7)
    forecast_base_date:date|None=None
    business_id:str|None=Field(None,pattern=r'^[1-9]\d{0,18}$')
    product_id:str|None=Field(None,pattern=r'^[1-9]\d{0,18}$')
    farm_id:str|None=Field(None,pattern=r'^[1-9]\d{0,18}$')
    date_from:date|None=None
    date_to:date|None=None
    @model_validator(mode='after')
    def ranges(self):
        if 'research_evaluation' in self.operations:
            if self.operations!=['research_evaluation'] or not all([self.research_dataset_id,self.research_model,self.research_origin_date]):raise ValueError('과거 평가 재집계는 자료·모델·원점을 지정하여 별도로 실행하세요.')
            if self.farm_id or self.date_from or self.date_to or self.forecast_base_date:raise ValueError('과거 상품 평가에는 연구 원점을 사용합니다. 운영 기준일/농가/기간 필터와 혼합하지 마세요.')
        if len(set(self.operations))!=len(self.operations):raise ValueError('중복 분석 항목')
        if self.date_from and self.date_to and self.date_from>self.date_to:raise ValueError('기간 역전')
        if 'forecast' in self.operations and (self.date_from or self.date_to):raise ValueError('예측의 조회기간 필터는 실행 후 적용하세요. 실행 기준일만 선택합니다.')
        if set(self.operations)&{'inventory','inventory_risk','purchase','inventory_scenarios'}:
            if self.farm_id or self.date_from or self.date_to:raise ValueError('사업자 재고는 농가/관측기간 입력을 지원하지 않습니다.')
            if self.scenarios and len(set(self.scenarios))!=len(self.scenarios):raise ValueError('시나리오 중복')
        return self

def install_execution(app,store):
    router=APIRouter(include_in_schema=False);guard=threading.Lock()
    def manager():
        with guard:
            if not hasattr(app.state,'web_jobs'):
                app.state.web_jobs=WebJobs(app.state.resources,store);store.job_lookup=app.state.web_jobs.registered
            return app.state.web_jobs
    def respond(fn,status=200):
        try:return JSONResponse(json.loads(json.dumps(fn(),ensure_ascii=False,default=str)),status_code=status)
        except WebDataError as e:return JSONResponse({'error':str(e),'state':'FAILED'},status_code=e.status)
    store.job_lookup=lambda identifier:manager().registered(identifier)
    app.state.get_web_jobs=manager
    @router.get('/web-api/freshness')
    def freshness(kind:Literal['forecast','inventory','history'],run_id:str='legacy',view_partial:bool=False):
        from feedforecast.web_freshness import selected_metadata,current_evidence,compare
        def read():
            jobs=None if run_id=='legacy' or (kind=='history' and run_id.startswith('archive_')) else manager()
            selected=selected_metadata(store,jobs,kind,run_id)
            from pathlib import PureWindowsPath
            selected_run=selected.get('run_id') or PureWindowsPath(selected.get('archive_directory','')).name or run_id
            return dict(source_kind=kind,selected_id=run_id,selected_run_id=selected_run,**compare(selected,current_evidence(app.state.resources,store),view_partial))
        return respond(read)
    @router.get('/web-api/execution/options')
    def options():return {'operations':OPERATIONS,'automatic_training':False,'regression_refit':'별도 학습 승인 필요; 일반 실행에서 제외','storage':'실행ID별 불변 결과. 기존 운영 포인터·전체 참조를 변경하지 않음.'}
    @router.get('/web-api/execution/check')
    def check(forecast_base_date:date|None=None):return respond(lambda:manager().check(forecast_base_date))
    @router.post('/web-api/execution/runs',status_code=202)
    def run(q:RunRequest,request:Request):
        # 로컬 웹 전용. 타 사이트의 폼/스크립트에서 실행을 요청하지 못하게 한다.
        origin=request.headers.get('origin')
        if origin and origin.rstrip('/')!=str(request.base_url).rstrip('/'):return JSONResponse({'error':'동일 출처 요청만 허용합니다.'},status_code=403)
        return respond(lambda:manager().submit(q.model_dump(mode='json')),202)
    @router.get('/web-api/execution/runs')
    def history():return respond(lambda:{'runs':manager().history()})
    @router.get('/web-api/execution/runs/{run_id}')
    def state(run_id:str):return respond(lambda:manager().info(run_id))
    @router.get('/web-api/inventory/view')
    def inventory_view(menu_id:Literal['M15','M16','M17','M18']='M15',run_id:str='legacy',business_id:str|None=None,product_id:str|None=None,scenario:str='BASE'):
        from feedforecast.web_inventory import view
        return respond(lambda:view(store,None if run_id=='legacy' else manager(),menu_id,run_id,business_id,product_id,scenario))
    @router.get('/web-api/inventory/scenarios')
    def inventory_scenarios():
        from feedforecast.web_inventory import SCENARIOS
        return {'scenarios':SCENARIOS}
    @router.get('/web-api/forecast/view')
    def forecast(run_id:str='legacy',business_id:str|None=None,product_id:str|None=None,farm_id:str|None=None,horizon:Literal['1','7']='7'):
        def view():
            if run_id=='legacy':
                pointer=store.json('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json');identifier='forecast_farm'
                meta=dict(run_id=pointer.get('run_id') or pointer.get('archive_directory','').replace('\\','/').split('/')[-1],model_version=pointer['version'],forecast_base_date=pointer['forecast_base_date'],training_to=pointer['training_to'],data_version='V4',scope={'is_partial':False},state='COMPLETED',elapsed_seconds=None)
            else:
                meta=manager().info(run_id)
                if meta['state']!='COMPLETED' or 'forecast' not in meta['operations']:raise WebDataError('완료된 예측 실행을 선택하세요.',409)
                identifier='job_'+run_id+'_farm'
            item,_,rows=store.csv(identifier);base=meta['forecast_base_date'];days=[str(date.fromisoformat(base)+timedelta(days=i)) for i in range(1,int(horizon)+1)]
            for key,value in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)]:
                if value and not any(r.get(key)==value for r in rows):raise WebDataError('선택 실행에 해당 범위가 없습니다: '+key,404)
            selected=[r for r in rows if r['forecast_date'][:10] in days and all(not v or r.get(k)==v for k,v in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)])]
            if not selected:raise WebDataError('선택한 사업자·상품·농가 조합은 이 실행 범위에 없습니다.',404)
            sums={d:Decimal(0) for d in days}
            for r in selected:sums[r['forecast_date'][:10]]+=Decimal(r['predicted_kg'])
            scope={'business_id':business_id,'product_id':product_id,'farm_id':farm_id,'is_partial':meta['scope']['is_partial'] or any([business_id,product_id,farm_id]),'products':len({r['product_id'] for r in selected}),'farms':len({r['farm_id'] for r in selected}),'businesses':len({r['business_id'] for r in selected})}
            return dict(metadata=meta,query_scope=scope,table_id=identifier,total_kg=str(sum(sums.values())),next_day_kg=str(sums[days[0]]),daily=[{'date':d,'predicted_kg':str(v)} for d,v in sums.items()],calendar_tomorrow=str(datetime.now(ZoneInfo('Asia/Seoul')).date()+timedelta(days=1)),forecast_from=days[0],forecast_to=days[-1],source=store.resolve(item).relative_to(store.root).as_posix())
        return respond(view)
    app.include_router(router)
