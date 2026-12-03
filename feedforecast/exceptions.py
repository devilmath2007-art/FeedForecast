"""기존 오류 코드를 유지하면서 서비스 결과 상태로 분류한다."""
from .contracts import Status

class AnalysisError(Exception):
    def __init__(self,code,message,status=Status.INVALID_INPUT,details=None):
        super().__init__(message);self.code=code;self.status=status;self.details=details or {}

def translate(error):
    if isinstance(error,AnalysisError):return error
    code=getattr(error,'code',None)
    if code:
        status=Status.MODEL_UNAVAILABLE if code.startswith(('MODEL_','FEATURE_','RESEARCH_','SOURCE_POLICY')) else Status.DATA_INSUFFICIENT if any(x in code for x in ['INCOMPLETE','INSUFFICIENT','COMPLETENESS','CLOSURE','UNKNOWN','INPUT_MISSING']) else Status.INVALID_INPUT
        return AnalysisError(code,str(error),status,getattr(error,'details',{}))
    if isinstance(error,FileNotFoundError):return AnalysisError('FILE_NOT_FOUND',str(error),Status.DATA_INSUFFICIENT)
    if isinstance(error,(ValueError,TypeError,KeyError)):return AnalysisError('INVALID_INPUT',str(error),Status.INVALID_INPUT)
    return AnalysisError('EXECUTION_FAILED',str(error),Status.FAILED)
