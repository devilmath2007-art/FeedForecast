# 학습 안내: 기존 공통 완료일 선택과 엄격한 운영 학습 날짜 규칙을 재사용한다.
# 학습 관점: 동적 기준일 / 학습 종료<기준일 / 향후7일.
"""최신 연속 완료일과 엄격 학습일 규칙은39-1 함수를 재사용한다."""
from . import _legacy
from .exceptions import AnalysisError
from .contracts import Status

# 정규화된 입력과 선택 as_of를 기존 choose_origin에 전달해 기준일·시작일·증빙을 반환한다.
def resolve(normalized,*,as_of=None):return _legacy.operational().choose_origin(normalized,as_of)
# 운영 학습에 허용되는 기준일 이전 확정 구간을 반환한다. 소비 누락을0으로 메우지 않는다.
def training_window(normalized,*,as_of=None):return _legacy.operational().training_window(normalized,as_of)
# training_from<=training_to<base를 요구한다. 학습 종료와 기준일이 같아도 운영 규칙 위반이다.
def validate_model_dates(metadata,base):
    import pandas as pd
    if not pd.Timestamp(metadata['training_from'])<=pd.Timestamp(metadata['training_to'])<pd.Timestamp(base):raise AnalysisError('MODEL_DATE_RULE_VIOLATION','training_from <= training_to < forecast_base_date 필요',Status.MODEL_UNAVAILABLE)
# 기준일 다음날부터7개의 연속 날짜를 반환한다. 지원기간을 다른 값으로 임의 확장하지 않는다.
def forecast_period(base,horizon=7):
    import pandas as pd
    if horizon!=7:raise AnalysisError('HORIZON_UNSUPPORTED','현재 검증된 서비스는7일입니다.')
    return pd.date_range(pd.Timestamp(base)+pd.Timedelta(days=1),periods=horizon)
