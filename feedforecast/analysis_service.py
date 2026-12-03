# 학습 안내: 입력을 공통 계약으로 바꾸고 예측→재고→위험→발주를 연결하는 서비스 경계다.
# 학습 관점: 입력 사본 / 명시 학습 / 오류 상태·실측시간 / 같은자료 분석 연결.
"""42단계에서 호출할 서비스 경계. HTTP/DB/자동 저장·재학습은 구현하지 않는다."""
import time,copy
from .config import Settings
from .contracts import AnalysisResult,InputData,Status
from .exceptions import translate,AnalysisError
from .model_manager import ModelManager

class AnalysisService:
    def __init__(self,settings=None,model_manager=None):self.settings=settings or Settings();self.models=model_manager or ModelManager(self.settings)
    # CSV/레코드/DataFrame/InputData를 독립 사본과 재계산 지문이 있는 InputData로 만든다. 호출자가 가진 표를 직접 변경하지 않는다.
    def _request(self,data=None,metadata=None):
        from .data_loader import load_csv,from_frames,fingerprint
        if data is None:return load_csv(self.settings,metadata=metadata)
        if isinstance(data,InputData):
            request=data.clone();request.data_id=fingerprint(request.frames,request.metadata);return request
        if isinstance(data,dict):return from_frames(data,metadata,self.settings)
        raise AnalysisError('INPUT_TYPE_UNSUPPORTED','InputData/테이블별 DataFrame 또는 레코드 사전이 필요합니다.')
    # 전달된 함수를 실행하고 monotonic 경과시간을 기록한다. 예외는 코드·상세·자료부족 상태가 있는 AnalysisResult로 반환한다.
    def _safe(self,operation,function):
        started=time.monotonic()
        try:
            result=function();result.elapsed_seconds=time.monotonic()-started;return result
        except Exception as exc:
            err=translate(exc);return AnalysisResult(err.status,operation,error=dict(code=err.code,message=str(err),details=err.details),missing=[err.code] if err.status==Status.DATA_INSUFFICIENT else [],elapsed_seconds=time.monotonic()-started)
    # verify_files는 파일 해시 확인 여부, load는 실제 모델 적재 여부다. 예측이나 학습을 실행하는 메서드는 아니다.
    def get_model_info(self,*,version=None,verify_files=True,load=False):
        def call():
            m=self.models.verify(version,load=load) if verify_files else self.models.info(version)[0]
            return AnalysisResult(Status.OK,'get_model_info',model_name=m['model_name'],model_version=m['version'],training_to=m['training_to'],data={'metadata':m,'model_file_count':m['model_count'],'cached_model_loads':self.models.loads},unit='metadata')
        return self._safe('get_model_info',call)
    # 입력 검증 결과의 테이블/조합 정보를 반환한다. inventory=True이면22테이블과 재고 마감까지 요구한다.
    def validate_input_data(self,data=None,metadata=None,*,inventory=False):
        def call():
            from .data_validation import validate
            b=self._request(data,metadata);n=validate(b,self.settings,inventory=inventory)
            return AnalysisResult(Status.OK,'validate_input_data',data_id=b.data_id,data={'tables':list(b.frames),'farm_product_combinations':len(n['combos'])},unit='metadata')
        return self._safe('validate_input_data',call)
    # 실제 공통 완료일 범위에서 기준일과 다음7일을 반환한다. 마지막 주문 발생일로 완료일을 대신하지 않는다.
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
    # 이미 검증된 forecast가 주어지면 재사용하고 없을 때만 추론한다. 재고 계산에는 같은 입력 지문·날짜가 필요하다.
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
    # 확정 실제량과 예측을 평가 전용 계산기로 전달한다. 실제량의 완료일/확정 여부는 예측 입력과 별도 계약이다.
    def evaluate_forecast(self,predictions,actuals,*,actual_complete_through,actual_confirmed=False):
        from .model_evaluation import compute
        return self._safe('evaluate_forecast',lambda:compute(predictions,actuals,actual_complete_through=actual_complete_through,actual_confirmed=actual_confirmed))
    # 명시 호출된 후보 학습만 연결한다. 후보 정보 반환은 자동 활성화를 뜻하지 않으며 일반 분석에서 호출하지 않는다.
    def train_candidate(self,data=None,metadata=None,*,output_root=None,as_of=None,trainer=None):
        def call():
            b=self._request(data,metadata);info=self.models.train_candidate(b,output_root=output_root,as_of=as_of,trainer=trainer)
            return AnalysisResult(Status.OK,'train_candidate',data_id=b.data_id,data=info,policies={'automatically_activated':False},unit='model_metadata')
        return self._safe('train_candidate',call)
    # 같은 bundle과 예측을 단계마다 공유한다. 중간 실패 시 완료된 단계와 오류를 반환하며 뒤 단계를 정상 성공으로 만들지 않는다.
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
