"""경로와 고정 모델 계약만 설정한다. 예측 기준일은 자료 마감에서 결정한다."""
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Settings:
    project_root:Path=Path(__file__).resolve().parent.parent
    data_dir:Path|None=None
    model_dir:Path|None=None
    model_version:str|None=None
    output_dir:Path|None=None
    staging_dir:Path|None=None
    schema_path:Path|None=None
    horizon:int=7
    threshold:float=.5
    scenarios:tuple[str,...]=('BASE','RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY')

    def __post_init__(self):
        root=Path(self.project_root).resolve();object.__setattr__(self,'project_root',root)
        for name,default in {'data_dir':root/'data/oracle_v4','model_dir':root/'data/operational_models_v4_39_1','output_dir':root/'data/processed_v4/modularization_stage_41/exports','staging_dir':root/'data/model_candidates_v4','schema_path':root/'etl/oracle_v3_schema.json'}.items():object.__setattr__(self,name,Path(getattr(self,name) or default).resolve())
        if self.horizon!=7 or self.threshold!=.5:raise ValueError('검증된 기본 계약은7일/0.5입니다. 설정 변경은 별도 모델 검증이 필요합니다.')
