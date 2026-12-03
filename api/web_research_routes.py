from datetime import date
import json
from fastapi import APIRouter,Query
from fastapi.responses import JSONResponse
from feedforecast.web_result_store import WebDataError

def install(app,store):
    router=APIRouter(include_in_schema=False)
    def response(fn):
        try:return JSONResponse(json.loads(json.dumps(fn(),ensure_ascii=False,default=str)))
        except WebDataError as e:return JSONResponse({'error':str(e),**({'code':e.code,'state':'EMPTY'} if e.code else {})},status_code=e.status)
    @router.get('/web-api/research/page/{menu_id}')
    def page(menu_id:str):
        from feedforecast.web_research import page
        return response(lambda:page(store,menu_id))
    @router.get('/web-api/research/plot/{dataset_id}')
    def plot(dataset_id:str,metric:str='MAE',business_id:str|None=None,product_id:str|None=None,farm_id:str|None=None,model:str|None=None,origin_date:date|None=None,scope:str|None=None):
        from feedforecast.web_research import plot
        return response(lambda:plot(store,dataset_id,metric,business_id=business_id,product_id=product_id,farm_id=farm_id,model=model,origin_date=origin_date,scope=scope))
    @router.get('/web-api/gallery')
    def gallery(q:str=Query('',max_length=100),kind:str|None=None,menu_id:str|None=None,page:int=Query(1,ge=1),page_size:int=Query(12,ge=1,le=24)):
        def call():
            data=[g for g in store.json('web/catalog/graph_gallery.json') if (not q or q.casefold() in (g['title']+' '+g['path']).casefold()) and (not kind or g['kind']==kind) and (not menu_id or g['menu_id']==menu_id)]
            return dict(total=len(data),rows=data[(page-1)*page_size:page*page_size],page=page,page_size=page_size)
        return response(call)
    @router.get('/web-api/history')
    def history():
        from feedforecast.web_history import runs
        return response(lambda:{'runs':runs(store,app.state.get_web_jobs())})
    @router.get('/web-api/history/detail/{identifier}')
    def detail(identifier:str):
        from feedforecast.web_history import detail
        return response(lambda:detail(store,app.state.get_web_jobs(),identifier))
    @router.get('/web-api/history/compare')
    def compare(left:str,right:str,left_table:str|None=None,right_table:str|None=None,page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100)):
        from feedforecast.web_history import compare
        return response(lambda:compare(store,app.state.get_web_jobs(),left,right,left_table,right_table,page,page_size))
    @router.get('/web-api/history/plot/{identifier}')
    def history_plot(identifier:str,table_id:str,scenario:str='BASE'):
        from feedforecast.web_history import plot
        return response(lambda:plot(store,app.state.get_web_jobs(),identifier,table_id,scenario))
    @router.get('/web-api/research/evaluation/options')
    def options():return response(lambda:store.json('web/catalog/research_evaluation.json'))
    app.include_router(router)
