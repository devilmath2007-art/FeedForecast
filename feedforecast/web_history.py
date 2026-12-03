"""허용된 과거/신규 실행의 읽기 전용 이력·조건 비교·저장 표 그래프."""
from decimal import Decimal,InvalidOperation
from collections import defaultdict
from .web_result_store import WebDataError

def runs(store,jobs):
    values=[]
    for a in store.json('web/catalog/archive_runs.json'):
        m=store.json(a['metadata_path']);raw=m.get('status','UNKNOWN');base=m.get('forecast_base_date');training=m.get('training_to',m.get('model_training_to'))
        values.append(dict(id=a['id'],run_id=a['run_id'],source_kind='archived_run',raw_state=raw,state='COMPLETED' if raw in ['OK','PASS'] or 'PASS' in raw else raw,data_version='V4',model_version=m.get('model_version',m.get('version')),forecast_base_date=base,training_to=training,strict_date_rule=(training<base) if training and base else None,scope={'is_partial':False,'note':'과거 전체 스냅샷; 상세 범위는 원문 확인'},created_at=m.get('created_at'),elapsed_seconds=m.get('pipeline_execution_seconds',m.get('prediction_seconds')),timing_basis='원문 총 실행 또는 예측 시간(원문 필드 확인)',operations=['archived_inventory' if 'inventory_stage_40' in a['metadata_path'] else 'archived_forecast'],data_id=None,source_hashes={f'data/oracle_v4/{k}.csv':v for k,v in m.get('provenance',{}).get('csv_sha256',{}).items()},error=None))
    for r in jobs.history():
        ops=set(r.get('operations',[]));kind='RESEARCH_EVALUATION' if 'research_evaluation' in ops else 'OPERATIONAL_INVENTORY' if ops&{'inventory','inventory_risk','purchase','inventory_scenarios'} else 'OPERATIONAL_FORECAST' if 'forecast' in ops else 'DESCRIPTIVE_ANALYSIS'
        label={'RESEARCH_EVALUATION':'저장 연구 지표 재집계','OPERATIONAL_INVENTORY':'운영 모의 재고·위험·발주','OPERATIONAL_FORECAST':'운영 모의 수요 예측','DESCRIPTIVE_ANALYSIS':'기초·농가 관측 집계'}[kind]
        values.append({**r,'id':r['run_id'],'source_kind':'web_run','result_kind':kind,'result_label':label,'raw_state':r['state'],'state':'INTERRUPTED' if r['state']=='FAILED' and '서버 중단' in str(r.get('error')) else r['state'],'timing_basis':'입력 확인·대기·계산·저장 포함 서버 경과 시간'})
    return values

def detail(store,jobs,identifier):
    info=next((r for r in runs(store,jobs) if r['id']==identifier),None)
    if info is None:raise WebDataError('등록 이력 없음',404)
    if identifier.startswith('archive_'):
        a=next(a for a in store.json('web/catalog/archive_runs.json') if a['id']==identifier)
        tables=[store.registered(id,'csv') for id in a['assets'] if any(d['id']==id and d['kind']=='csv' for d in store.registry())]
        return dict(info=info,tables=tables,graphs=a['graphs'],metadata_id=a['metadata_id'])
    return dict(info=info,tables=info['tables'] if info['state']=='COMPLETED' else [],graphs=[],metadata_id=None)

def compare(store,jobs,left,right,left_table=None,right_table=None,page=1,page_size=20):
    a=detail(store,jobs,left);b=detail(store,jobs,right);conditions=[]
    for key in ['data_version','model_version','forecast_base_date','scope','operations','data_id']:
        x=a['info'].get(key);y=b['info'].get(key);known=x is not None and y is not None;conditions.append(dict(condition=key,left=x,right=y,equal=x==y if known else None))
    lh=a['info'].get('source_hashes',{});rh=b['info'].get('source_hashes',{});shared=set(lh)&set(rh)
    conditions.append(dict(condition='input_hashes_common',left=len(shared),right=len(shared),equal=all(lh[k]==rh[k] for k in shared) if shared else None))
    result=dict(conditions=conditions,same_conditions=all(c['equal'] is True for c in conditions),warning='조건 차이 또는 확인 불가 항목이 있으면 같은 조건의 성능 개선으로 해석하지 않습니다.',rows=[],total=0)
    if not left_table or not right_table:return result
    if left_table not in {t['id'] for t in a['tables']} or right_table not in {t['id'] for t in b['tables']}:raise WebDataError('선택 이력에 속한 표만 비교할 수 있습니다.',400)
    x=store.table(left_table,all_rows=True);y=store.table(right_table,all_rows=True);common=set(x['columns'])&set(y['columns'])
    keys=sorted(c for c in common if c.endswith('_id') or c in ['forecast_date','analysis_date','scenario','origin_date','horizon_day','model','scope'])
    if not keys:raise WebDataError('공통 비교 키가 없습니다. 조건과 원문을 나란히 확인하세요.',400)
    def index(values):
        d={}
        for r in values:
            key=tuple(r[k] for k in keys)
            if key in d:raise WebDataError('공통 키가 유일하지 않아 수량 차이를 비교하지 않습니다.',400)
            d[key]=r
        return d
    xi=index(x['rows']);yi=index(y['rows']);values=[]
    numeric=[c for c in common-set(keys) if c.endswith('_kg') or c in ['MAE','RMSE','MAE_7days','Bias','WAPE','importance']]
    for key in sorted(set(xi)|set(yi),key=str):
        l=xi.get(key);r=yi.get(key);record={k:v for k,v in zip(keys,key)};record['match']='BOTH' if l and r else 'LEFT_ONLY' if l else 'RIGHT_ONLY'
        for c in sorted(numeric):
            v=l.get(c) if l else None;w=r.get(c) if r else None;record[c+'_left']=v;record[c+'_right']=w
            try:record[c+'_right_minus_left']=str(Decimal(w)-Decimal(v)) if w is not None and v is not None else None
            except InvalidOperation:record[c+'_right_minus_left']=None
        values.append(record)
    result.update(columns=list(values[0]) if values else keys,total=len(values),rows=values[(page-1)*page_size:page*page_size],page=page,page_size=page_size,note='오른쪽−왼쪽, 원정밀도 문자열. 조건이 다르면 설명용 수치 차이일 뿐 성능 개선의 근거가 아닙니다.')
    return result

def plot(store,jobs,identifier,table_id,scenario='BASE'):
    d=detail(store,jobs,identifier)
    if table_id not in {t['id'] for t in d['tables']}:raise WebDataError('선택 이력에 속한 표만 허용',400)
    data=store.table(table_id,all_rows=True);columns=data['columns'];values=data['rows']
    key='forecast_date' if 'forecast_date' in columns else 'analysis_date' if 'analysis_date' in columns else 'date' if 'date' in columns else None
    qty='predicted_kg' if 'predicted_kg' in columns else 'net_stock_kg' if 'net_stock_kg' in columns else 'demand_kg' if 'demand_kg' in columns else None
    if key is None or qty is None:raise WebDataError('이 저장 표에는 시간 수량 그래프가 없습니다. 상세 표로 확인하세요.',400)
    totals=defaultdict(Decimal)
    for r in values:
        if 'scenario' in columns and r['scenario']!=scenario:continue
        if r.get(qty) is not None:totals[r[key][:10]]+=Decimal(r[qty])
    if len(totals)>2000:raise WebDataError('그래프 크기 제한',413)
    return dict(type='line',title='저장 실행 표의 조회 그래프',x_label='저장된 대상일',y_label='kg',series=[dict(key='quantity',label=qty)],points=[dict(x=k,values={'quantity':float(v)}) for k,v in sorted(totals.items())],note='PNG를 새로 생성하지 않았습니다. 선택 이력의 저장 표 합계이며 재분석·학습을 하지 않습니다. 시나리오='+scenario)
