"""최신 연속 완료일과 엄격 학습일 규칙은39-1 함수를 재사용한다."""
from . import _legacy
from .exceptions import AnalysisError
from .contracts import Status

def resolve(normalized,*,as_of=None):return _legacy.operational().choose_origin(normalized,as_of)
def training_window(normalized,*,as_of=None):return _legacy.operational().training_window(normalized,as_of)
def validate_model_dates(metadata,base):
    import pandas as pd
    if not pd.Timestamp(metadata['training_from'])<=pd.Timestamp(metadata['training_to'])<pd.Timestamp(base):raise AnalysisError('MODEL_DATE_RULE_VIOLATION','training_from <= training_to < forecast_base_date 필요',Status.MODEL_UNAVAILABLE)
def forecast_period(base,horizon=7):
    import pandas as pd
    if horizon!=7:raise AnalysisError('HORIZON_UNSUPPORTED','현재 검증된 서비스는7일입니다.')
    return pd.date_range(pd.Timestamp(base)+pd.Timedelta(days=1),periods=horizon)
