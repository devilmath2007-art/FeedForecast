# 학습 안내: 원본을 보존한 추가형 데이터 스냅샷을 검증하고 승인과 활성화를 분리한다.
# 학습 관점: 원문·ID 보존 / 해시·마감 / 승인≠활성화 / 자동 학습 금지.
"""Explicit local approval of immutable, append-only operational input snapshots.
No network receiver, training, or implicit approval. CLI actions are separate.
"""
import argparse, copy, hashlib, json, re, shutil, uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from .exceptions import AnalysisError


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
# 설정 루트 안의 승인 저장소만 반환하고 링크/경로 이탈을 거부한다. 특정 PC 경로를 실행 규약으로 저장하지 않는다.
def registry(settings):
    root=settings.project_root/'data/approved_versions'
    if root.is_symlink() or not root.resolve().is_relative_to(settings.project_root):fail('승인 저장소 경로 이탈')
    return root
def fail(message):raise AnalysisError('DATA_APPROVAL_INVALID',message)
def write_json(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8');temp.replace(path)
def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',value):fail('버전은 영문/숫자/_/-의 단일 식별자여야 합니다.')
    return value

# 기본 입력에서만 활성 버전을 선택하고 승인서/22CSV/스키마 해시를 확인해 폴더와 승인 정보를 반환한다.
def selected(settings):
    """Only the default input participates; explicit alternate folders retain old behavior."""
    if settings.data_dir!=(settings.project_root/'data/oracle_v4').resolve():return None
    pointer=registry(settings)/'active.json'
    if not pointer.exists():return None
    value=json.loads(pointer.read_text(encoding='utf-8'));version=identifier(value.get('version'))
    folder=registry(settings)/version;manifest=folder/'approval.json'
    if folder.resolve().parent!=registry(settings).resolve() or folder.is_symlink():fail('승인 경로 이탈')
    if manifest.is_symlink() or digest(manifest)!=value.get('manifest_sha256'):fail('활성 승인서 무결성 오류')
    info=json.loads(manifest.read_text(encoding='utf-8'))
    verify(settings,folder,info)
    return folder,info

# APPROVED 상태·버전·스키마·파일 집합·해시가 모두 맞아야 읽기 허용한다. 해시는 무결성이지 검토자 권한 인증은 아니다.
def verify(settings,folder,info):
    from .data_loader import schema
    if info.get('status')!='APPROVED' or info.get('version')!=folder.name:fail('미승인 버전')
    if info.get('schema_sha256')!=digest(settings.schema_path):fail('승인 당시 스키마와 다름')
    if set(info.get('hashes',{}))!=set(schema(settings)):fail('승인 테이블 해시 누락')
    for table,expected in info['hashes'].items():
        p=folder/(table+'.csv')
        if p.is_symlink() or p.resolve().parent!=folder.resolve() or digest(p)!=expected:fail('승인 CSV 무결성 오류: '+table)

# 실제 읽을 버전 경로에 기존 논리 파일 키를 연결한다. 물리 폴더가 달라도 저장 결과와 입력 변화 비교를 할 수 있다.
def input_files(settings):
    from .data_loader import schema
    selection=selected(settings);folder=selection[0] if selection else settings.data_dir
    # Stable logical keys let old saved runs detect changes across physical versions.
    paths={f'data/oracle_v4/{n}.csv':folder/(n+'.csv') for n in schema(settings)}
    if selection:
        paths['data/approved_versions/active.json']=registry(settings)/'active.json'
        paths['data/approved_versions/approval.json']=folder/'approval.json'
    return paths

# 주문/소비의 완료 날짜·예외 ID 소속·중복을 검사해 알 수 없는 범위가 조용히 무시되지 않게 한다.
def validate_closure(metadata,frames):
    """Reject unknown/duplicate closure scopes instead of silently ignoring overrides."""
    import pandas as pd
    coverage=metadata.get('coverage')
    if not isinstance(coverage,dict) or set(coverage)!={'orders','consumption'}:fail('주문/소비 완료 범위 두 개가 필요합니다.')
    owners={str(row.farm_id):str(row.business_id) for row in frames['farms'].itertuples()}
    products={str(row.product_id):str(row.business_id) for row in frames['products'].itertuples()}
    today=datetime.now(ZoneInfo('Asia/Seoul')).date()
    def dates(value):
        for key in ['complete_from','complete_through']:
            if key in value:
                raw=value[key]
                if not isinstance(raw,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw) or pd.Timestamp(raw).date()>today:fail('유효한 과거/현재 완료 날짜 필요')
        incomplete=value.get('incomplete_dates',[])
        if not isinstance(incomplete,list) or len(set(incomplete))!=len(incomplete):fail('미완료 날짜 목록 중복/형식 오류')
        for raw in incomplete:
            if not isinstance(raw,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw):fail('미완료 날짜 형식 오류')
            pd.Timestamp(raw)
    fields={'complete_from','complete_through','incomplete_dates'}
    for value in coverage.values():
        if not isinstance(value,dict) or set(value)-fields-{'by_business','by_farm_product'} or not {'complete_from','complete_through'}<=set(value):fail('완료 범위 필드 오류')
        dates(value)
        for group,keys in [('by_business',['business_id']),('by_farm_product',['farm_id','product_id'])]:
            records=value.get(group,[]);seen=set()
            if not isinstance(records,list):fail('완료 범위 목록 필요')
            for row in records:
                if not isinstance(row,dict) or set(row)-fields-set(keys) or not set(keys)<=set(row):fail('완료 범위 대상 필드 오류')
                scope=tuple(str(row[k]) for k in keys)
                if scope in seen:fail('완료 범위 대상 중복')
                seen.add(scope);dates(row)
                if group=='by_business':
                    if scope[0] not in set(owners.values()):fail('완료 범위 사업자 없음')
                elif scope[0] not in owners or scope[1] not in products or owners[scope[0]]!=products[scope[1]]:fail('완료 범위 농가/상품 소속 오류')

# 후보22CSV를 별도 staging에 복사해 스키마·원문 보존·추가 주문/소비·연속 완료일을 확인하고 승인서 dict를 반환한다.
# 기존 행과 마스터를 동결하며 재고 마감은 부모에서 복사한다. 주문/소비 완료일이 늘어도 재고 마감은 승인하지 않는다.
def approve(settings,directory,metadata,*,version,reviewer,evidence):
    """Validate and stage only; activate is a separate explicit command.
    Reviewer attests zero-order dates are closed, not merely that no rows exist.
    """
    import pandas as pd
    from .data_loader import load_csv,schema,from_frames
    from .data_validation import validate
    from .date_manager import resolve,validate_model_dates
    from .model_manager import ModelManager
    from .web_run_lease import RunLease
    version=identifier(version)
    if not isinstance(reviewer,str) or not reviewer.strip() or not isinstance(evidence,str) or not evidence.strip():fail('검토자 및 주문/소비 수집 마감 증빙 설명이 필요합니다.')
    root=registry(settings);root.mkdir(parents=True,exist_ok=True)
    lease=RunLease(root/'approval.lock')
    if not lease.acquire():fail('다른 승인/활성화 작업 진행 중')
    stage=root/('_staging_'+uuid.uuid4().hex)
    try:
        target=root/version
        if target.exists():fail('기존 버전을 덮어쓸 수 없습니다.')
        source=Path(directory).resolve()
        if source==settings.data_dir or source.is_relative_to(root):fail('원본/승인 저장소를 승인 후보로 사용할 수 없습니다.')
        parent=load_csv(settings);spec=schema(settings);frames={};hashes={};stage.mkdir()
        for table,rules in spec.items():
            src=source/(table+'.csv');dst=stage/src.name
            if not src.is_file() or src.is_symlink():fail('필수 CSV 누락/링크: '+table)
            shutil.copyfile(src,dst);hashes[table]=digest(dst)
            frame=pd.read_csv(dst,encoding='utf-8-sig',dtype=str,keep_default_na=False)
            if list(frame.columns)!=list(rules['columns']):fail('정확한 스키마/열 순서 필요: '+table)
            frames[table]=frame
        # Compare original lexical values (including leading zeros), not floats.
        parent_folder=Path(parent.source['directory'])
        for table,frame in frames.items():
            old=pd.read_csv(parent_folder/(table+'.csv'),encoding='utf-8-sig',dtype=str,keep_default_na=False)
            if len(frame)<len(old) or not frame.iloc[:len(old)].reset_index(drop=True).equals(old):fail('기존 행/문자열 변경 또는 순서 변경: '+table)
            if table not in ['orders','order_items','farm_daily_consumptions'] and len(frame)!=len(old):fail('현 모델의 마스터/재고 변경은 별도 승인 필요: '+table)
        if not isinstance(metadata,dict) or set(metadata)!={'coverage','data_policy'}:fail('metadata는 coverage와 data_policy만 허용합니다.')
        meta=copy.deepcopy(metadata)
        if meta.get('data_policy')!=parent.metadata.get('data_policy'):fail('기존 모델의 출처 정책 변경 금지')
        meta['inventory_coverage']=copy.deepcopy(parent.metadata.get('inventory_coverage',{}))
        meta['reference_policy']=copy.deepcopy(parent.metadata.get('reference_policy',{}))
        meta['reference_policy'].pop('source',None)
        # Validate new decimal fields before numeric coercion; never validate IDs via float.
        # 새 수량 문자열의 정밀도/유한성/범위를 Decimal로 검사한 뒤 형변환한다. 정수 ID를 float로 검증하지 않는다.
        from decimal import Decimal,InvalidOperation
        for table,rules in spec.items():
            added=frames[table].iloc[len(parent.frames[table]):]
            for col,rule in rules['columns'].items():
                match=re.fullmatch(r'NUMBER\((\d+),(\d+)\)',rule['type'])
                if not match:continue
                precision,scale=map(int,match.groups())
                for raw in added[col]:
                    if raw=='':continue
                    try:value=Decimal(raw)
                    except InvalidOperation:fail('수량 형식 오류: '+table+'.'+col)
                    if not value.is_finite() or abs(value)>=10**(precision-scale) or value!=value.quantize(Decimal(1).scaleb(-scale)):fail('수량 정밀도/범위 오류: '+table+'.'+col)
        candidate=from_frames(frames,meta,settings)
        validate_closure(meta,candidate.frames)
        normalized=validate(candidate,settings,inventory=True)
        # Missing/default required fields and all duplicates also in non-demand tables.
        for table,rules in spec.items():
            d=candidate.frames[table]
            for col,r in rules['columns'].items():
                if r.get('nn') and 'default' not in r and d[col].isna().any():fail('필수 값 NULL: '+table+'.'+col)
                if r['type'].startswith(('VARCHAR','CHAR')):
                    limit=int(re.search(r'\((\d+)',r['type']).group(1))
                    if d[col].dropna().str.len().gt(limit).any():fail('문자열 길이 초과: '+table+'.'+col)
        old_base,old_start,_=resolve(validate(parent,settings))
        base,start,selection=resolve(normalized)
        if start!=old_start or base<=old_base:fail('기존 공통 시작일 유지 및 완료일 연장 필요')
        for row in selection['completeness_by_combo']:
            if row['missing_consumption_days'] or row['incomplete_order_dates'] or row['incomplete_consumption_dates']:fail('완료 선언 범위 내 결측/미완료 날짜')
        for table,timecol in [('orders','ordered_at'),('farm_daily_consumptions','usage_date')]:
            new=candidate.frames[table].iloc[len(parent.frames[table]):]
            dates=pd.to_datetime(new[timecol]).dt.normalize()
            if not new.data_source.isin(meta['data_policy']['order_sources' if table=='orders' else 'consumption_sources']).all():fail('미허용 신규 출처: '+table)
            if not dates.gt(old_base).all():fail('과거 날짜 추가 금지: '+table)
            if dates.gt(pd.Timestamp(meta['coverage']['orders' if table=='orders' else 'consumption']['complete_through'])).any():fail('완료일 이후 관측 행: '+table)
        # 새 상세는 새 확정 주문에만 연결돼야 한다. 과거 주문에 몰래 수량을 덧붙이거나 승인 모델의 출처 정책을 바꾸지 않는다.
        new_orders=candidate.frames['orders'].iloc[len(parent.frames['orders']):]
        new_items=candidate.frames['order_items'].iloc[len(parent.frames['order_items']):]
        if not new_orders.order_status.eq('CONFIRMED').all() or not new_items.order_id.isin(new_orders.order_id).all() or not new_orders.order_id.isin(new_items.order_id).all():fail('신규 확정 주문/상세 연결 오류')
        model=ModelManager(settings).verify(load=False)
        if meta['data_policy']!=model['training_data_policy']:fail('모델 출처 정책 불일치')
        validate_model_dates(model,base)
        meta['input_version']=version
        meta['evidence']={'kind':'REVIEWED_APPEND_ONLY_SNAPSHOT','reviewer':reviewer,'closure_evidence':evidence,'version':version}
        info=dict(status='APPROVED',version=version,approved_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),reviewer=reviewer,closure_evidence=evidence,parent_data_id=parent.data_id,parent_version=parent.metadata.get('input_version','CERTIFIED_V4'),hashes=hashes,schema_sha256=digest(settings.schema_path),metadata=meta,common_complete_through=str(base.date()),previous_complete_through=str(old_base.date()),model_version=model['version'],training_to=model['training_to'],automatic_training=False,inventory_extension_approved=False)
        write_json(stage/'approval.json',info);stage.rename(target)
        return info
    finally:
        if stage.exists():
            if stage.resolve().parent!=root.resolve():raise RuntimeError('staging cleanup path escaped')
            shutil.rmtree(stage)
        lease.close()

# 승인 당시 부모 자료와 모델이 그대로인지 재확인한 뒤 active.json만 원자적으로 바꾼다. 승인 스냅샷은 덮어쓰지 않는다.
def activate(settings,version,*,reviewer):
    from .web_run_lease import RunLease
    from .data_loader import load_csv
    if not isinstance(reviewer,str) or not reviewer.strip():fail('활성화 검토자 필요')
    version=identifier(version);root=registry(settings);lease=RunLease(root/'approval.lock')
    if not lease.acquire():fail('다른 승인/활성화 작업 진행 중')
    try:
        folder=root/version
        if folder.is_symlink() or folder.resolve().parent!=root.resolve():fail('승인 경로 이탈')
        info=json.loads((folder/'approval.json').read_text(encoding='utf-8'));verify(settings,folder,info)
        parent=load_csv(settings)
        from .model_manager import ModelManager
        from .date_manager import validate_model_dates
        model=ModelManager(settings).verify(load=False)
        validate_model_dates(model,info['common_complete_through'])
        if model['version']!=info['model_version'] or model['training_data_policy']!=info['metadata']['data_policy']:fail('승인 후 운영 모델/출처 정책 변경됨')
        if info['parent_data_id']!=parent.data_id:fail('승인 후 활성 자료가 변경됨; 현재 자료 기준 재검토 필요')
        value=dict(version=version,manifest_sha256=digest(folder/'approval.json'),activated_by=reviewer,activated_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat())
        write_json(root/'active.json',value);return value
    finally:lease.close()

# 로컬 사용자가 명시한 approve/activate 명령만 실행한다. CLI 검토자 이름은 로그인/권한 인증 기능이 아니다.
def main():
    from .config import Settings
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    a=sub.add_parser('approve');a.add_argument('--directory',required=True);a.add_argument('--metadata',required=True);a.add_argument('--version',required=True);a.add_argument('--reviewer',required=True);a.add_argument('--evidence',required=True)
    a=sub.add_parser('activate');a.add_argument('--version',required=True);a.add_argument('--reviewer',required=True)
    args=vars(parser.parse_args());action=args.pop('action');settings=Settings()
    if action=='approve':args['metadata']=json.loads(Path(args['metadata']).read_text(encoding='utf-8'))
    try:result=(approve if action=='approve' else activate)(settings,**args)
    except (AnalysisError,OSError,ValueError,KeyError) as exc:parser.exit(2,'승인/활성화 실패: '+str(exc)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
