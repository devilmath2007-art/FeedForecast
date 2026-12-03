"""요청별 데이터/결과 규약. DataFrame을 JSON으로 바꾸는 행위도 명시적으로 한다."""
from dataclasses import dataclass,field
from enum import Enum
from datetime import date,datetime
import copy,math,uuid
from typing import Any

class Status(str,Enum):
    OK='OK';WARNING='WARNING';PARTIAL='PARTIAL';DATA_INSUFFICIENT='DATA_INSUFFICIENT';MODEL_UNAVAILABLE='MODEL_UNAVAILABLE';INVALID_INPUT='INVALID_INPUT';FAILED='FAILED'

@dataclass
class InputData:
    frames:dict
    metadata:dict
    data_id:str
    source:dict=field(default_factory=dict)

    def clone(self):return InputData({k:v.copy(deep=True) for k,v in self.frames.items()},copy.deepcopy(self.metadata),self.data_id,copy.deepcopy(self.source))

def json_safe(value):
    """NaN/NaT는 JSON null로 바꾸며 비표준 NaN을 반환하지 않는다."""
    import pandas as pd
    import numpy as np
    if isinstance(value,pd.DataFrame):return json_safe(value.to_dict(orient='records'))
    if isinstance(value,dict):return {str(k):json_safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [json_safe(v) for v in value]
    if value is None or value is pd.NA or value is pd.NaT:return None
    if isinstance(value,np.generic):return json_safe(value.item())
    if isinstance(value,float) and not math.isfinite(value):return None
    if isinstance(value,(datetime,date,pd.Timestamp)):return value.isoformat()
    if isinstance(value,Enum):return value.value
    if isinstance(value,(str,int,float,bool)):return value
    return str(value)

@dataclass
class AnalysisResult:
    status:Status
    operation:str
    run_id:str=field(default_factory=lambda:uuid.uuid4().hex)
    data_id:str|None=None
    forecast_base_date:str|None=None
    forecast_start:str|None=None
    forecast_end:str|None=None
    model_name:str|None=None
    model_version:str|None=None
    training_to:str|None=None
    data:dict=field(default_factory=dict)
    unit:str='kg'
    policies:dict=field(default_factory=dict)
    warnings:list=field(default_factory=list)
    missing:list=field(default_factory=list)
    elapsed_seconds:float=0.
    error:dict|None=None
    _runtime:dict=field(default_factory=dict,repr=False)

    @property
    def succeeded(self):return self.status in {Status.OK,Status.WARNING,Status.PARTIAL}
    def to_dict(self):return json_safe({k:v for k,v in self.__dict__.items() if not k.startswith('_')})
    def child(self,operation,**updates):
        base={k:copy.deepcopy(v) for k,v in self.__dict__.items() if k not in ['data','_runtime','operation','error']};base.update(operation=operation,**updates);return AnalysisResult(**base)
