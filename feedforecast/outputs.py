"""파일 저장/선택적 렌더링은 계산 이후에만 명시적으로 호출한다."""
from pathlib import Path
import json
from .contracts import json_safe
from .exceptions import AnalysisError

def export_result(result,settings=None,*,directory=None,renderer=None):
    import pandas as pd,re
    from .config import Settings
    settings=settings or Settings()
    root=Path(directory or settings.output_dir).resolve()
    protected=[settings.data_dir,settings.model_dir,settings.project_root/'analysis_v4',settings.project_root/'etl']
    processed=settings.project_root/'data/processed_v4'
    if any(root==p or root.is_relative_to(p) for p in protected) or (root.is_relative_to(processed) and not root.is_relative_to(settings.output_dir.parent)):raise AnalysisError('OUTPUT_DESTINATION_FORBIDDEN','기존 데이터/모델/연구 산출물 경로에 저장하지 않습니다.')
    target=root/result.run_id;target.mkdir(parents=True,exist_ok=False)
    def tables(value,prefix=''):
        if isinstance(value,pd.DataFrame):value.to_csv(target/(re.sub(r'[^A-Za-z0-9_-]','_',prefix)+'.csv'),index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
        elif isinstance(value,dict):
            for k,v in value.items():tables(v,(prefix+'_' if prefix else '')+k)
    tables(result.data);(target/'result.json').write_text(json.dumps(result.to_dict(),ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
    from .saved_forecast import write_manifest
    write_manifest(target,result)
    (target/'summary.md').write_text(f'# {result.operation}\n\n상태: {result.status.value}\n\n기준일: {result.forecast_base_date}\n\n모델: {result.model_version}\n\n경고: '+str(result.warnings)+'\n',encoding='utf-8')
    if renderer is not None:renderer(result,target) # 그래프가 필요할 때만 호출자가 선택한다.
    return target
