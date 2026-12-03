"""FeedForecast 서비스 패키지. import만으로 분석·학습·저장을 실행하지 않는다."""
from .config import Settings
from .contracts import AnalysisResult,InputData,Status
from .analysis_service import AnalysisService

__all__=['Settings','InputData','AnalysisResult','Status','AnalysisService']
