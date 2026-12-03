# 학습 안내: 저장 폴더 기준 상대 참조와 해시로 기존 예측을 안전하게 재사용한다.
# 학습 관점: portable_v2 / 감사 경로 분리 / 입력·모델·날짜 동일성.
"""운영 예측 저장 형식 2: 실행 참조는 저장 폴더 기준, 절대경로는 감사용."""
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from .contracts import AnalysisResult, Status
from .exceptions import AnalysisError


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# 저장 폴더 밖/다른OS 절대경로/상위경로/링크 이탈을 거부하고 실제 로컬 파일만 반환한다.
def local_file(folder, name):
    # 다른 OS의 절대경로/역슬래시/상위 경로 및 symlink 탈출도 거부한다.
    if not isinstance(name,str) or '\\' in name or PureWindowsPath(name).drive or PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts:
        raise AnalysisError('SAVED_FORECAST_PATH_INVALID','저장 폴더 기준 상대경로가 필요합니다.')
    path=(folder/name).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise AnalysisError('SAVED_FORECAST_PATH_INVALID','로컬 저장 파일이 없거나 범위를 벗어났습니다.')
    return path


# 농가/상품/주간 CSV와 result.json의 상대 경로·해시를 기록한다. absolute_directory는 감사 정보이며 실행 참조가 아니다.
def write_manifest(target, result):
    if result.operation not in ['forecast_demand','saved_forecast'] or not {'farm','product','weekly'}.issubset(result.data):
        return
    tables={k:dict(path=k+'.csv',sha256=digest(target/(k+'.csv'))) for k in ['farm','product','weekly']}
    manifest=dict(format_version=2,reference_base='MANIFEST_DIRECTORY',result=dict(path='result.json',sha256=digest(target/'result.json')),tables=tables,audit=dict(absolute_directory=str(target)))
    (target/'forecast_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')


# manifest·파일 해시·demand_input_id·모델·출처·엄격 학습 날짜를 검증해 saved_forecast 결과를 반환한다.
# ID는 문자열로 먼저 읽고 정수 검증기로 변환한다. 예측 수량을 새로 계산하거나 모델을 학습하지 않는다.
def load_portable(folder,bundle,settings):
    import pandas as pd
    from .data_loader import demand_identity
    from .data_validation import validate
    from .date_manager import resolve,validate_model_dates
    from .model_manager import ModelManager
    from .value_types import integer_series
    manifest=json.loads((folder/'forecast_manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format_version')!=2 or manifest.get('reference_base')!='MANIFEST_DIRECTORY' or set(manifest.get('tables',{}))!={'farm','product','weekly'}:
        raise AnalysisError('SAVED_FORECAST_FORMAT_INVALID','지원하지 않는 저장 형식입니다.')
    # 각 상대 참조를 경로 검증한 뒤 해시를 대조한다. 읽히는 파일과 승인된 바이트가 같은지 확인하기 위한 내부 함수다.
    def verified(entry):
        path=local_file(folder,entry['path'])
        if digest(path)!=entry['sha256']:
            raise AnalysisError('SAVED_FORECAST_INTEGRITY_FAILED','저장 예측 해시 불일치')
        return path
    info=json.loads(verified(manifest['result']).read_text(encoding='utf-8'))
    if info.get('policies',{}).get('demand_input_id')!=demand_identity(bundle):
        raise AnalysisError('INPUT_VERSION_MISMATCH','저장 예측의 주문/소비 입력과 다릅니다.')
    model,_=ModelManager(settings).info(info['model_version'])
    base,_,_=resolve(validate(bundle,settings),as_of=info['forecast_base_date'])
    validate_model_dates(model,base)
    if info.get('model_name')!=model['model_name'] or info.get('training_to')!=model['training_to'] or bundle.metadata.get('data_policy')!=model['training_data_policy']:
        raise AnalysisError('INPUT_VERSION_MISMATCH','저장 모델/자료 정책 불일치')
    tables={}
    date_columns={'farm':{'forecast_base_date','forecast_date','last_order_date'},'product':{'forecast_base_date','forecast_date'},'weekly':{'forecast_base_date','forecast_from','forecast_to'}}
    for key,entry in manifest['tables'].items():
        path=verified(entry);columns=pd.read_csv(path,nrows=0).columns
        ids={c:str for c in columns if c.endswith('_id')}
        frame=pd.read_csv(path,dtype=ids,encoding='utf-8-sig')
        for col in frame:
            if col in ids:frame[col]=integer_series(frame[col],label=key+'.'+col)
            elif col in date_columns[key]:frame[col]=pd.to_datetime(frame[col])
        tables[key]=frame
    fields={k:v for k,v in info.items() if k in AnalysisResult.__dataclass_fields__ and k not in ['data','_runtime','status','operation','data_id','elapsed_seconds','policies']}
    result=AnalysisResult(Status.OK,'saved_forecast',data_id=bundle.data_id,data=tables,policies={**info['policies'],'source':'portable_v2'},**fields)
    result._runtime={'model_metadata':model}
    return result
