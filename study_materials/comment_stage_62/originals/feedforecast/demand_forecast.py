"""39-1 predict의 같은 코드 객체를 호출하고 로딩/특징 연결부만 주입한다."""
import copy,time
from . import _legacy
from .contracts import AnalysisResult,Status
from .data_loader import demand_identity
from .data_validation import validate
from .date_manager import resolve,validate_model_dates

def compute(bundle,settings,manager,*,as_of=None):
    started=time.monotonic();e=_legacy.operational();n=validate(bundle,settings);m,directory=manager.info()
    from .exceptions import AnalysisError
    mapping={(r['business_id'],r['product_id']) for r in m['model_mapping']}
    if e.scope_pairs(n)-mapping:raise AnalysisError('MODEL_RETRAIN_REQUIRED','지원하지 않는 사업자/상품 모델',Status.MODEL_UNAVAILABLE)
    base,start,selection=resolve(n,as_of=as_of);validate_model_dates(m,base)
    # 원본 모듈의 전역 상태를 변경하지 않아 서로 다른 요청이 섞이지 않는다.
    predictor=_legacy.bind(e.predict,dict(load_metadata=lambda version,root:(copy.deepcopy(m),directory),load_pair=manager.load_pair,normalize=lambda frames,meta:n,choose_origin=lambda normalized,as_of:(base,start,selection),base_features=_legacy.base_features()))
    p=predictor(bundle.frames,bundle.metadata,m['version'],settings.model_dir,as_of,settings.horizon)
    result=AnalysisResult(Status.OK,'forecast_demand',data_id=bundle.data_id,forecast_base_date=p['forecast_base_date'],forecast_start=p['forecast_from'],forecast_end=p['forecast_to'],model_name=m['model_name'],model_version=m['version'],training_to=m['training_to'],data={k:p[k].copy(deep=True) for k in ['farm','product','weekly']},policies=dict(threshold=settings.threshold,horizon=settings.horizon,demand_input_id=demand_identity(bundle),data_source=m['training_data_policy'],is_simulated=m['is_simulated'],automatic_training=False,input_version=bundle.metadata.get('input_version','CERTIFIED_V4')),elapsed_seconds=time.monotonic()-started)
    result._runtime=dict(model_metadata=m,completion_selection=selection);return result
