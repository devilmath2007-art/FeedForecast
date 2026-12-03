"""Dependency와 수명 관리: 공유 모델/읽기 전용 입력, 요청별 복사, 계산 직렬화."""
import hashlib,json,threading,time
from pathlib import Path
from fastapi import Request
from feedforecast import AnalysisService,Settings,AnalysisResult,Status
from feedforecast.data_loader import load_csv,load_saved_forecast,schema
from feedforecast.exceptions import AnalysisError
from feedforecast.model_manager import ModelManager
from .error_handlers import result_http

class TimedModelManager(ModelManager):
    """부모의 모델 로딩을 그대로 사용하며 리소스 확인/로딩 시간만 측정한다."""
    def __init__(self,settings):super().__init__(settings);self.resource_seconds=0.
    def load_pair(self,entry,directory):
        t=time.perf_counter()
        try:return super().load_pair(entry,directory)
        finally:self.resource_seconds+=time.perf_counter()-t

class Resources:
    def __init__(self,settings=None):
        self.settings=settings or Settings();self.service=AnalysisService(self.settings,TimedModelManager(self.settings))
        self.lock=threading.RLock();self._bundle=None;self._signature=None;self.metrics={}
    def bundle(self):
        # 요청별 byte hash 확인: mtime만 믿지 않으며 바뀐 파일에 오래된 표를 쓰지 않는다.
        # 현재 V4 인증이 바뀌면 load_csv가 마감 증빙을 거부한다. 자동 동기화는 없다.
        settings=self.settings
        from feedforecast.data_versions import input_files
        paths=list(input_files(settings).values())
        paths += [settings.schema_path,settings.project_root/'data/oracle_v4/reports/reproducibility.json',settings.project_root/'data/oracle_v3/reports/date_checks.csv']
        paths += list((settings.project_root/'data/oracle_v4/reports/reference').glob('*.csv'))
        signature=tuple((str(p),hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths)
        if signature!=self._signature:
            t=time.perf_counter();bundle=load_csv(settings);self._bundle=bundle;self._signature=signature;self.metrics['last_data_preparation_seconds']=time.perf_counter()-t
        return self._bundle
    def close(self):
        self._bundle=None;self._signature=None;self.service.models._pairs.clear()
    def require(self,result):
        if not result.succeeded:
            raise AnalysisError((result.error or {})['code'],(result.error or {}).get('message','분석 실패'),result.status)
        return result
    def selected(self,bundle,q):
        p=bundle.frames['products'];b=bundle.frames['businesses']
        if q.business_id is not None and q.business_id not in set(b.business_id):raise AnalysisError('BUSINESS_NOT_FOUND','사업자 없음')
        if q.product_id is not None:
            row=p[p.product_id==q.product_id]
            if row.empty:raise AnalysisError('PRODUCT_NOT_FOUND','상품 없음')
            if q.business_id is not None and int(row.business_id.iloc[0])!=q.business_id:raise AnalysisError('BUSINESS_PRODUCT_MISMATCH','상품 소속 불일치')
    def saved(self,bundle,q):
        if not q.reuse_saved_forecast:return None
        f=load_saved_forecast(bundle,self.settings)
        model,_=self.service.models.info()
        if f.model_version!=model['version'] or (q.forecast_base_date and str(q.forecast_base_date)!=f.forecast_base_date):raise AnalysisError('INPUT_VERSION_MISMATCH','기존 예측과 요청 기준일/운영모델이 다릅니다.')
        return f
    def execute(self,operation,q):
        # 동기 endpoint는 FastAPI threadpool에서 실행된다. event loop에서 계산하지 않는다.
        waiting=time.perf_counter()
        with self.lock:
            queue=time.perf_counter()-waiting;start=time.perf_counter();b=self.bundle();self.selected(b,q);s=self.service
            saved=self.saved(b,q)
            before=s.models.loads;load_start=s.models.resource_seconds
            if operation=='forecast':r=saved if saved is not None else s.forecast_demand(b,as_of=q.forecast_base_date)
            elif operation=='full':r=s.run_full_analysis(b,forecast=saved,as_of=q.forecast_base_date)
            else:
                r=s.project_inventory(b,forecast=saved,as_of=q.forecast_base_date)
                if r.succeeded and operation in ['risk','purchase']:r=s.analyze_inventory_risk(r)
                if r.succeeded and operation=='purchase':r=s.recommend_purchase(r)
            err=result_http(r)
            if err is not None:return err
            payload=render(r,q)
            payload['api_timing']={'queue_seconds':queue,'analysis_and_input_seconds':time.perf_counter()-start,'new_model_objects_loaded':s.models.loads-before,'model_resource_seconds':s.models.resource_seconds-load_start,'prediction_source':'verified_saved_39_1' if saved else 'computed','result_cache_used':False,**self.metrics}
            return payload

def resources(request:Request):return request.app.state.resources

def filtered(value,q):
    import pandas as pd
    if isinstance(value,pd.DataFrame):
        x=value.copy(deep=True)
        if q.business_id is not None and 'business_id' in x:x=x[x.business_id==q.business_id]
        elif q.business_id is not None and 'business_id_before' in x:x=x[x.business_id_before==q.business_id]
        if q.product_id is not None and 'product_id' in x:x=x[x.product_id==q.product_id]
        if 'scenario' in x:x=x[x.scenario.isin(q.scenarios)]
        return x
    if isinstance(value,dict):return {k:filtered(v,q) for k,v in value.items()}
    return value

def forecast_view(data,q):
    import pandas as pd
    d=filtered(data,q);p=d['product'];weekly=d['weekly']
    result=dict(total_predicted_kg=float(p.predicted_kg.sum()),farm_rows=len(d['farm']),product_daily_rows=len(p),weekly_rows=len(weekly),business=p.groupby('business_id',as_index=False).predicted_kg.sum())
    if q.detail!='summary':result.update(product=p,weekly=weekly)
    if q.detail=='farm':result['farm']=d['farm']
    return result

def projection_view(data,q):
    d=filtered(data,q);available=d['available'];receipts=d['expected_receipts'];pending=d['pending_shipments'];daily=d['daily']
    # 만료 감사표는 사업자 컬럼이 없으므로 선택 상품 집합으로도 범위를 제한한다.
    allowed=set(available.product_id)
    for key,value in d.items():
        if hasattr(value,'columns') and 'product_id' in value:d[key]=value[value.product_id.isin(allowed)].copy(deep=True)
    # 집계는 계산된 표의 표시 요약뿐이다. 재고 알고리즘을 API에 구현하지 않는다.
    result={'available':available,'expected_receipts':receipts,'pending_shipments':pending,'expiry':d['expiry']}
    result['summary']={'book_stock_kg':float(available.book_stock_kg.sum()),'available_stock_kg':float(available.available_stock_kg.sum())}
    result['summary'].update(normal_scheduled_receipts_kg=float(receipts.loc[~receipts.overdue,'remaining_kg'].sum()),overdue_receipts_excluded_kg=float(receipts.loc[receipts.overdue,'remaining_kg'].sum()),pending_confirmed_orders_kg=float(pending.remaining_kg.sum()))
    if q.detail!='summary':result['daily']=d['daily']
    if q.detail=='farm':result['lot_balance']=d['lot_balance'];result['shipping_conversion']=d['shipping_conversion']
    return result

def risk_view(data,q):
    d=filtered(data,q);p=d['product']
    # 사업자/상품 필터 뒤에 다시 집계하여 다른 사업자 총계가 섞이지 않게 한다.
    summary=p.groupby('scenario',as_index=False).agg(shortage_products=('inventory_risk',lambda x:int(x.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda x:int(x.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'))
    business=p.groupby(['scenario','business_id'],as_index=False).agg(shortage_products=('inventory_risk',lambda x:int(x.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda x:int(x.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum'),min_net_sum_of_product_min_kg=('min_net_stock_kg','sum'))
    return {'scenarios':summary,'business':business,'product':p if q.detail!='summary' else p[['scenario','business_id','product_id','inventory_risk','supply_restricted','data_status']]}

def purchase_view(data,q):
    d=filtered(data,q);rec=d['recommendations']
    result={'recommendations':rec,'candidates':d['candidates'],'summary':rec.groupby('scenario',as_index=False).agg(review_products=('pure_required_7d_kg',lambda x:int(x.gt(1e-8).sum())),partial_review_kg=('recommended_7d_kg','sum'))}
    if q.detail=='farm':result.update(projection_with_recommendation=d['projection_with_recommendation'],comparison=d['comparison'])
    return result

def render(result,q):
    t=time.perf_counter();op=result.operation
    if op=='run_full_analysis':
        d=dict(forecast=forecast_view(result.data['forecast'],q),inventory=projection_view(result.data['inventory'],q),risk=risk_view(result.data['risk'],q),purchase=purchase_view(result.data['purchase'],q),stages=result.data['stages'])
    elif op in ['forecast_demand','saved_forecast']:d=forecast_view(result.data,q)
    elif op=='project_inventory':d=projection_view(result.data,q)
    elif op=='analyze_inventory_risk':d=risk_view(result.data,q)
    else:d=purchase_view(result.data,q)
    out=result.child(result.operation,data=d).to_dict();out.update(api_version='v1',data_version='V4',data_type='SIMULATED',response_scope={'business_id':q.business_id,'product_id':q.product_id,'scenarios':q.scenarios,'detail':q.detail})
    out['json_conversion_seconds']=time.perf_counter()-t
    return out
