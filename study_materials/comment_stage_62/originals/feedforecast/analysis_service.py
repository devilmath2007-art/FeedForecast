"""42단계에서 호출할 서비스 경계. HTTP/DB/자동 저장·재학습은 구현하지 않는다."""
import time,copy
from .config import Settings
from .contracts import AnalysisResult,InputData,Status
from .exceptions import translate,AnalysisError
from .model_manager import ModelManager

class AnalysisService:
    def __init__(self,settings=None,model_manager=None):self.settings=settings or Settings();self.models=model_manager or ModelManager(self.settings)
    def _request(self,data=None,metadata=None):
        from .data_loader import load_csv,from_frames,fingerprint
        if data is None:return load_csv(self.settings,metadata=metadata)
        if isinstance(data,InputData):
            request=data.clone();request.data_id=fingerprint(request.frames,request.metadata);return request
        if isinstance(data,dict):return from_frames(data,metadata,self.settings)
        raise AnalysisError('INPUT_TYPE_UNSUPPORTED','InputData/테이블별 DataFrame 또는 레코드 사전이 필요합니다.')
    def _safe(self,operation,function):
        started=time.monotonic()
        try:
            result=function();result.elapsed_seconds=time.monotonic()-started;return result
        except Exception as exc:
            err=translate(exc);return AnalysisResult(err.status,operation,error=dict(code=err.code,message=str(err),details=err.details),missing=[err.code] if err.status==Status.DATA_INSUFFICIENT else [],elapsed_seconds=time.monotonic()-started)
    def get_model_info(self,*,version=None,verify_files=True,load=False):
        def call():
            m=self.models.verify(version,load=load) if verify_files else self.models.info(version)[0]
            return AnalysisResult(Status.OK,'get_model_info',model_name=m['model_name'],model_version=m['version'],training_to=m['training_to'],data={'metadata':m,'model_file_count':m['model_count'],'cached_model_loads':self.models.loads},unit='metadata')
        return self._safe('get_model_info',call)
    def validate_input_data(self,data=None,metadata=None,*,inventory=False):
        def call():
            from .data_validation import validate
            b=self._request(data,metadata);n=validate(b,self.settings,inventory=inventory)
            return AnalysisResult(Status.OK,'validate_input_data',data_id=b.data_id,data={'tables':list(b.frames),'farm_product_combinations':len(n['combos'])},unit='metadata')
        return self._safe('validate_input_data',call)
    def resolve_forecast_base_date(self,data=None,metadata=None,*,as_of=None):
        def call():
            from .data_validation import validate
            from .date_manager import resolve,forecast_period
            b=self._request(data,metadata);n=validate(b,self.settings);base,start,selection=resolve(n,as_of=as_of);days=forecast_period(base,self.settings.horizon)
            return AnalysisResult(Status.OK,'resolve_forecast_base_date',data_id=b.data_id,forecast_base_date=str(base.date()),forecast_start=str(days[0].date()),forecast_end=str(days[-1].date()),data={'completion_selection':selection,'history_from':str(start.date())},unit='date')
        return self._safe('resolve_forecast_base_date',call)
    def forecast_demand(self,data=None,metadata=None,*,as_of=None):
        from .demand_forecast import compute
        return self._safe('forecast_demand',lambda:compute(self._request(data,metadata),self.settings,self.models,as_of=as_of))
    def project_inventory(self,data=None,metadata=None,*,forecast=None,as_of=None):
        def call():
            from .demand_forecast import compute as predict
            from .inventory_projection import compute
            b=self._request(data,metadata);f=forecast if forecast is not None else predict(b,self.settings,self.models,as_of=as_of)
            return compute(b,f,self.settings)
        return self._safe('project_inventory',call)
    def analyze_inventory_risk(self,projection):
        from .inventory_risk import compute
        return self._safe('analyze_inventory_risk',lambda:compute(projection,self.settings))
    def recommend_purchase(self,risk):
        from .purchase_recommendation import compute
        return self._safe('recommend_purchase',lambda:compute(risk,self.settings))
    def evaluate_forecast(self,predictions,actuals,*,actual_complete_through,actual_confirmed=False):
        from .model_evaluation import compute
        return self._safe('evaluate_forecast',lambda:compute(predictions,actuals,actual_complete_through=actual_complete_through,actual_confirmed=actual_confirmed))
    def train_candidate(self,data=None,metadata=None,*,output_root=None,as_of=None,trainer=None):
        def call():
            b=self._request(data,metadata);info=self.models.train_candidate(b,output_root=output_root,as_of=as_of,trainer=trainer)
            return AnalysisResult(Status.OK,'train_candidate',data_id=b.data_id,data=info,policies={'automatically_activated':False},unit='model_metadata')
        return self._safe('train_candidate',call)
    def run_full_analysis(self,data=None,metadata=None,*,forecast=None,as_of=None):
        def call():
            from .demand_forecast import compute as predict
            from .inventory_projection import compute as project
            from .inventory_risk import compute as risk
            from .purchase_recommendation import compute as purchase
            bundle=self._request(data,metadata);steps=[];results={};previous=None
            for name,fn in [('forecast',lambda:forecast if forecast is not None else predict(bundle,self.settings,self.models,as_of=as_of)),('inventory',lambda:project(bundle,results['forecast'],self.settings)),('risk',lambda:risk(results['inventory'],self.settings)),('purchase',lambda:purchase(results['risk'],self.settings))]:
                try:result=fn()
                except Exception as exc:
                    err=translate(exc);result=AnalysisResult(err.status,name,data_id=bundle.data_id,error={'code':err.code,'message':str(err),'details':err.details})
                steps.append(dict(operation=name,status=result.status.value,elapsed_seconds=result.elapsed_seconds,error=result.error))
                if not result.succeeded:return result.child('run_full_analysis',data={'stages':steps,'completed':{k:v.data for k,v in results.items()}},error=result.error)
                results[name]=result
            final=results['purchase'].child('run_full_analysis',data={**{k:v.data for k,v in results.items()},'stages':steps});final._runtime={};return final
        return self._safe('run_full_analysis',call)
