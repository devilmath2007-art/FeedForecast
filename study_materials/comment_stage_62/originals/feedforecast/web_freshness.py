"""Read-only comparison of selected evidence; never selects or updates a latest run."""
import hashlib,json,re
from datetime import datetime
from zoneinfo import ZoneInfo
from .web_result_store import WebDataError

def data_signatures(settings,root):
    from .data_loader import schema
    from .data_versions import input_files
    inputs=input_files(settings);paths=list(inputs.values())
    paths += [settings.schema_path,settings.project_root/'data/oracle_v4/reports/reproducibility.json',settings.project_root/'data/oracle_v3/reports/date_checks.csv',settings.project_root/'data/original/farm_monthly_herd.csv']
    paths += sorted((settings.project_root/'data/oracle_v4/reports/reference').glob('*.csv'))
    before=[(p.stat().st_size,p.stat().st_mtime_ns) for p in paths]
    keys={p:k for k,p in inputs.items()}
    hashes={(keys[p] if p in keys else p.relative_to(root).as_posix()):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    if before!=[(p.stat().st_size,p.stat().st_mtime_ns) for p in paths]:raise ValueError('input changed during fingerprint check')
    return hashes

def current_evidence(resources,store):
    result={}
    try:result['source_hashes']=data_signatures(resources.settings,store.root)
    except (OSError,ValueError):result['data_error']='현재 데이터 지문을 안정적으로 읽지 못했습니다.'
    try:result['model_version']=resources.service.models.info()[0]['version']
    except Exception:result['model_error']='현재 운영 모델 버전을 확인하지 못했습니다.'
    return result

def compare(selected,current,view_partial=False):
    # All comparison uses copies; IDs and original metadata remain untouched.
    raw=selected.get('source_hashes') or {};now=current.get('source_hashes') or {}
    valid=lambda values:{k:v.lower() for k,v in values.items() if isinstance(k,str) and isinstance(v,str) and re.fullmatch('[0-9a-fA-F]{64}',v)} if isinstance(values,dict) else {}
    old,live=valid(raw),valid(now);common=set(old)&set(live);changed=sorted(k for k in common if old[k]!=live[k]);missing=sorted(set(live)-set(old));unavailable=sorted(set(old)-set(live))
    complete=bool(old and live) and not missing and not unavailable and len(old)==len(raw) and len(live)==len(now)
    state='CHANGED' if changed else 'SAME' if complete and not current.get('data_error') else 'UNKNOWN'
    version=selected.get('model_version') or selected.get('version');active=current.get('model_version')
    model='SAME' if version and active and version==active else 'CHANGED' if version and active else 'UNKNOWN'
    overall='CHANGED' if 'CHANGED' in [state,model] else 'SAME' if state==model=='SAME' else 'UNKNOWN'
    scope=selected.get('scope') or {};partial=bool(scope.get('is_partial') or any(scope.get(k) for k in ['business_id','product_id','farm_id']))
    def fingerprint(hashes):return hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(',',':')).encode()).hexdigest() if hashes else None
    return dict(state=overall,data=dict(state=state,recorded_files=len(old),current_files=len(live),compared_files=len(common),changed_files=changed,unrecorded_current_files=missing,unavailable_recorded_files=unavailable,recorded_fingerprint=fingerprint(old),current_fingerprint=fingerprint(live),reason=current.get('data_error') or ('기록된 파일 지문이 변경됨' if changed else '동일한 전체 파일 집합의 지문 비교' if complete else '기록 지문 누락/범위 차이로 전체 데이터 동일 여부 확인 불가')),model=dict(state=model,recorded_version=version,current_version=active,reason=current.get('model_error') or '모델 버전 문자열 비교; 모델 파일 전체 무결성 인증과 구분'),stored_scope='PARTIAL' if partial else 'FULL' if scope.get('is_partial') is False else 'UNKNOWN',view_scope='PARTIAL' if partial or view_partial else 'FULL' if scope.get('is_partial') is False else 'UNKNOWN',scope=scope,checked_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),note='선택 결과의 입력 지문·모델 버전만 비교합니다. 같은 기준일/학습 조건의 성능 인증이 아니며 부분 결과를 전체 최신 참조로 승격하지 않습니다.',latest_reference_updated=False)

def selected_metadata(store,jobs,kind,run_id):
    if run_id=='legacy':
        path={'forecast':'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json','inventory':'data/processed_v4/inventory_stage_40/latest_run_v4.json'}.get(kind)
        if not path:raise WebDataError('이력은 명시 실행ID를 선택하세요.',400)
        meta=store.json(path);meta={**meta,'scope':{'is_partial':False}}
    elif kind=='history' and run_id.startswith('archive_'):
        item=next((x for x in store.json('web/catalog/archive_runs.json') if x['id']==run_id),None)
        if not item:raise WebDataError('등록되지 않은 이력입니다.',404)
        meta={**store.json(item['metadata_path']),'scope':{'is_partial':False}}
    else:meta=jobs.info(run_id)
    if not meta.get('source_hashes'):
        hashes=meta.get('provenance',{}).get('csv_sha256',{})
        meta={**meta,'source_hashes':{f'data/oracle_v4/{k}.csv':v for k,v in hashes.items()}}
    return meta
