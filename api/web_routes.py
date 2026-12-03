"""51단계 웹/저장 자료 GET 전용. 기존 분석 API 계약과 분리한다."""
import csv,io,json
from decimal import Decimal
from datetime import date
from typing import Literal
from pathlib import Path
from fastapi import APIRouter,Query
from fastapi.responses import HTMLResponse,JSONResponse,FileResponse,StreamingResponse
from starlette.staticfiles import StaticFiles
from feedforecast.config import Settings
from feedforecast.web_result_store import WebResultStore,WebDataError

class WebStaticFiles(StaticFiles):
    async def get_response(self,path,scope):
        response=await super().get_response(path,scope)
        response.headers['Cache-Control']='no-cache'
        return response

def install_web(app,settings=None):
    settings=settings or Settings();store=WebResultStore(settings.project_root);app.state.web_store=store
    router=APIRouter(include_in_schema=False)
    def response(fn):
        try:return JSONResponse(json.loads(json.dumps(fn(),ensure_ascii=False,default=lambda v:str(v) if isinstance(v,Decimal) else v)))
        except WebDataError as exc:return JSONResponse({'error':str(exc),**({'code':exc.code,'state':'EMPTY'} if exc.code else {'state':'FAILED'})},status_code=exc.status)
        except (OSError,KeyError,ValueError,TypeError):return JSONResponse({'error':'저장 자료를 읽지 못했습니다. 자료 등록·파일·형식을 확인하세요.','state':'FAILED'},status_code=503)
    @router.get('/',response_class=HTMLResponse)
    def home():
        try:return HTMLResponse(store.local('web/templates/layout.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-cache','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"})
        except (OSError,WebDataError):return HTMLResponse('웹 화면 자료가 없습니다.',status_code=503)
    @router.get('/web-api/config')
    def config():return response(store.configuration)
    @router.get('/web-api/dashboard')
    def dashboard(business_id:str|None=Query(None,pattern=r'^\d{1,19}$'),product_id:str|None=Query(None,pattern=r'^\d{1,19}$')):return response(lambda:store.dashboard(business_id,product_id))
    @router.get('/web-api/period/options')
    def period_options(version:Literal['V2','V3','V4']='V4'):
        from feedforecast.web_period import options
        return response(lambda:options(store,version))
    @router.get('/web-api/period/plot/{identifier}')
    def period_plot(identifier:str,version:Literal['V2','V3','V4']='V4',business_id:str|None=None,product_id:str|None=None,farm_id:str|None=None,date_from:date|None=None,date_to:date|None=None,other_product_id:str|None=None,metric:str='mean_kg',farm_plot:str='farm-cycle'):
        from feedforecast.web_period import plot
        return response(lambda:plot(store,identifier,version=version,business_id=business_id,product_id=product_id,farm_id=farm_id,date_from=date_from,date_to=date_to,other_product_id=other_product_id,metric=metric,farm_plot=farm_plot))
    @router.get('/web-api/basic/screen/{menu_id}')
    def basic_screen(menu_id:str):
        from feedforecast.basic_web_analysis import page
        return response(lambda:page(store,menu_id))
    @router.get('/web-api/document/{document_id}')
    def stored_document(document_id:str):
        from feedforecast.basic_web_analysis import document
        return response(lambda:document(store,document_id))
    @router.get('/web-api/basic/plot/{kind}')
    def basic_plot(kind:str,business_id:str|None=None,product_id:str|None=None,other_product_id:str|None=None,farm_id:str|None=None,date_from:date|None=None,date_to:date|None=None,dataset_id:str='basic_daily'):
        from feedforecast.basic_web_analysis import plot
        return response(lambda:plot(store,kind,business_id=business_id,product_id=product_id,other_product_id=other_product_id,farm_id=farm_id,date_from=date_from,date_to=date_to,dataset_id=dataset_id))
    def options(business_id,product_id,farm_id,date_from,date_to,q,sort,direction,scenario=None,model=None,origin_date=None,scope=None,version='V4',other_product_id=None):return dict(business_id=business_id,product_id=product_id,farm_id=farm_id,date_from=date_from,date_to=date_to,q=q,sort=sort,direction=direction,scenario=scenario,model=model,origin_date=origin_date,scope=scope,version=version,other_product_id=other_product_id)
    @router.get('/web-api/table/{dataset_id}')
    def table(dataset_id:str,business_id:str|None=None,product_id:str|None=None,farm_id:str|None=None,date_from:date|None=None,date_to:date|None=None,q:str=Query('',max_length=200),sort:str|None=None,direction:Literal['asc','desc']='asc',page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100),scenario:str|None=None,model:str|None=Query(None,max_length=80),origin_date:date|None=None,scope:str|None=Query(None,max_length=100),version:Literal['V2','V3','V4']='V4',other_product_id:str|None=None):
        return response(lambda:store.table(dataset_id,**options(business_id,product_id,farm_id,date_from,date_to,q,sort,direction,scenario,model,origin_date,scope,version,other_product_id),page=page,page_size=page_size))
    @router.get('/web-api/download/{dataset_id}')
    def download(dataset_id:str,business_id:str|None=None,product_id:str|None=None,farm_id:str|None=None,date_from:date|None=None,date_to:date|None=None,q:str=Query('',max_length=200),sort:str|None=None,direction:Literal['asc','desc']='asc',scenario:str|None=None,model:str|None=Query(None,max_length=80),origin_date:date|None=None,scope:str|None=Query(None,max_length=100),version:Literal['V2','V3','V4']='V4',other_product_id:str|None=None):
        try:data=store.table(dataset_id,**options(business_id,product_id,farm_id,date_from,date_to,q,sort,direction,scenario,model,origin_date,scope,version,other_product_id),all_rows=True)
        except (WebDataError,OSError,KeyError,ValueError) as exc:return response(lambda:(_ for _ in ()).throw(exc))
        def stream():
            yield '\ufeff';buffer=io.StringIO();writer=csv.DictWriter(buffer,fieldnames=data['columns']);writer.writeheader();yield buffer.getvalue();buffer.seek(0);buffer.truncate(0)
            for row in data['rows']:
                writer.writerow({k:'' if v is None else v for k,v in row.items()});yield buffer.getvalue();buffer.seek(0);buffer.truncate(0)
        return StreamingResponse(stream(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="{dataset_id}.csv"','X-Content-Type-Options':'nosniff'})
    @router.get('/web-api/graph/{graph_id}')
    def graph(graph_id:str,download:bool=False):
        try:
            path=store.resolve(store.registered(graph_id,'png'))
            with path.open('rb') as f:signature=f.read(8)
            if signature!=b'\x89PNG\r\n\x1a\n':raise WebDataError('등록된 그림의 형식이 올바르지 않습니다.')
            return FileResponse(path,media_type='image/png',filename=path.name if download else None,headers={'X-Content-Type-Options':'nosniff'})
        except (WebDataError,OSError,KeyError) as exc:return response(lambda:(_ for _ in ()).throw(exc))
    app.include_router(router)
    from .web_execution_routes import install_execution
    install_execution(app,store)
    from .web_research_routes import install
    install(app,store)
    app.mount('/static',WebStaticFiles(directory=settings.project_root/'web/static',check_dir=False),name='web-static')
