"""등록된 과거 연구 자료만 조회한다. 학습·원 연구 실행기 import 없음."""
import csv,json,math,re
from decimal import Decimal,InvalidOperation
from datetime import date
from .web_result_store import WebDataError

# Only the audited mixed summary/product CSV has decimal-form integer IDs.
# Compare lexical integer parts; never rewrite rows or coerce arbitrary identifiers.
_INTEGER_ID_COLUMNS = {'research55_078': frozenset({'business_id', 'product_id'})}
_INTEGER_TEXT = re.compile(r'(0|[1-9][0-9]*)(?:\.0+)?', re.ASCII)

def id_matches(item, column, raw, requested):
    if raw == requested:
        return True
    if column not in _INTEGER_ID_COLUMNS.get(item['id'], ()):
        return False
    if not isinstance(raw, str) or not isinstance(requested, str):
        return False
    left, right = _INTEGER_TEXT.fullmatch(raw), _INTEGER_TEXT.fullmatch(requested)
    return bool(left and right and left.group(1) == right.group(1))

def table(store,item,*,business_id=None,product_id=None,farm_id=None,date_from=None,date_to=None,q='',sort=None,direction='asc',page=1,page_size=20,all_rows=False,scenario=None,model=None,origin_date=None,scope=None):
    path=store.resolve(item);columns=item['columns'];aliases=item.get('filter_aliases',{})
    if path.stat().st_size>150*1024*1024:raise WebDataError('등록 연구 자료 크기 제한 초과',413)
    if date_from and date_to and date_from>date_to:raise WebDataError('조회 기간 역전',400)
    for key,value in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)]:
        if value and key not in item['filter_support']:raise WebDataError('이 연구 표에서 지원하지 않는 필터: '+key,400)
    mc=item.get('model_column');dc=item.get('date_column') or ('date' if 'date' in columns else None)
    for value,supported,label in [(model,mc,'모델'),(origin_date,'origin_date' in columns,'평가 기준일'),(scope,'scope' in columns,'평가 집계 범위'),(scenario,'scenario' in columns,'시나리오'),(date_from or date_to,dc,'조회 날짜')]:
        if value and not supported:raise WebDataError('이 표는 '+label+' 필터를 지원하지 않습니다.',400)
    if item.get('streaming') and not any([model,business_id,product_id,farm_id,origin_date,date_from,date_to,q]):raise WebDataError('대용량 연구 상세는 모델·평가 기준일 또는 농가/상품·기간을 먼저 선택하세요.',413)
    if item.get('streaming') and mc and 'origin_date' in columns and not (model and origin_date):raise WebDataError('대용량 예측 상세에는 모델과 평가 기준일이 모두 필요합니다.',413)
    selected=[];needle=q.casefold()
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=columns:raise WebDataError('연구 자료 컬럼이 등록 시점과 달라졌습니다.',409)
        for raw in reader:
            if None in raw:raise WebDataError('원문 연구 CSV 형식 오류',409)
            row={c:None if raw[c]=='' else raw[c] for c in columns}
            if any(value and not id_matches(item,aliases.get(key,key),row.get(aliases.get(key,key)),value) for key,value in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)]):continue
            if model and row.get(mc)!=model:continue
            if scope and row.get('scope')!=scope:continue
            if scenario and row.get('scenario')!=scenario:continue
            if origin_date and (row.get('origin_date') or '')[:10]!=str(origin_date):continue
            if date_from and (not row.get(dc) or row[dc][:10]<str(date_from)):continue
            if date_to and (not row.get(dc) or row[dc][:10]>str(date_to)):continue
            if needle and not any(needle in str(v).casefold() for v in row.values() if v is not None):continue
            selected.append(row)
            if len(selected)>store.MAX_MATCHES:raise WebDataError('선택 결과가5만행을 넘습니다. 모델·평가 기준일·농가/상품·기간을 좁히세요.',413)
    sort=sort or columns[0]
    if sort not in columns:raise WebDataError('정렬 컬럼 없음',400)
    numeric=sort in item.get('numeric_columns',[]) or sort.endswith('_id')
    def key(row):
        v=row[sort]
        if v is None:return (2,'')
        if numeric:
            try:
                number=Decimal(v)
                if number.is_finite():return (0,number)
            except InvalidOperation:pass
        return (1,v)
    present=[r for r in selected if r[sort] is not None];missing=[r for r in selected if r[sort] is None];present.sort(key=key,reverse=direction=='desc');selected=present+missing
    start=(page-1)*page_size
    return dict(id=item['id'],title=item['title'],columns=columns,rows=selected if all_rows else selected[start:start+page_size],total=len(selected),page=page,page_size=page_size,source=path.relative_to(store.root).as_posix(),data_version=item['data_version'],numeric_columns=item.get('numeric_columns',[]),column_terms=item.get('column_terms',{}),column_labels={'MAE_7days':'7일 누적 MAE (kg)','scope':'평가 집계 범위','origin_date':'평가 기준일','CI95_low':'95% 구간 하한','CI95_high':'95% 구간 상한','importance':'설명변수 중요도','actual_kg':'실제 주문량 (kg)'},value_terms={'feature':{**{f'lag_{k}':'lag' for k in [1,3,7,14,30]},'ma7':'MA7','ma14':'MA14','ma30':'MA30','std7':'std','std30':'std','day_of_week':'weekday','horizon_day':'forecast-horizon','order_interval_mean':'cycle','order_interval_std':'std','days_since_order':'days-since-order','recent_5_order_mean':'order-quantity','target_cycle_position':'cycle-position','consumption_ma7':'consumption','consumption_ma30':'consumption','consumption_std30':'std','consumption_since_order':'consumption-since-order','head_count':'herd','growing':'feeding-stage','early_fattening':'feeding-stage','late_fattening':'feeding-stage','matching_stage_heads':'herd','cycle_b_expected_order':'cycle-B','cycle_b_forecast_kg':'cycle-B'},'model':{'Historical Mean':'historical-mean','MA7':'MA7','MA14':'MA14','MA30':'MA30','Random Forest':'Random-Forest','Farm Cycle A':'cycle-A','Farm Cycle B':'cycle-B','Farm Cycle C':'cycle-C','RF-0':'RF-0','RF-A':'RF-A','RF-B':'RF-B','RF-C':'RF-C','TWO_STAGE_RF_HARD':'TWO_STAGE_RF_HARD','TWO_STAGE_RF_EXPECTED':'expected','HYBRID_FARM_CYCLE_RF':'hybrid','RELATIVE_STOCK_THRESHOLD_PROXY':'stock-proxy-model'},'scope':{'product_macro_mean':'macro','all_product_cases_micro':'micro','national_sum_products_first':'sum-first'}},column_precision={c:6 for c in columns if c in ['MAE','RMSE','MAE_7days','Bias','WAPE','CI95_low','CI95_high','importance']},supports=dict(business_id='business_id' in item['filter_support'],product_id='product_id' in item['filter_support'],farm_id='farm_id' in item['filter_support'],date=bool(dc)),note='V4 과거 연구 결과. 운영 신규 예측과 구분. 집계 범위/원점·모델 조건을 확인하세요. 표시만 반올림하며 NULL·원문 식별번호·CSV 정밀도를 보존합니다.')

def page(store,menu_id):
    spec=next((p for p in store.json('web/catalog/research_pages.json') if p['menu_id']==menu_id),None)
    if not spec:raise WebDataError('등록 연구 메뉴 없음',404)
    return dict(spec=spec,datasets=[store.registered(id,'csv') for id in spec['datasets']],new_analysis_executed=False)

def plot(store,identifier,metric='MAE',**filters):
    item=store.registered(identifier,'csv')
    if not item.get('research55'):raise WebDataError('등록 연구 표만 허용',400)
    data=table(store,item,all_rows=True,**filters);rows=data['rows'];columns=data['columns']
    if not rows:raise WebDataError('선택한 실제 연구 자료 없음',404,code='EMPTY_RESULT')
    if {'feature','importance'}.issubset(columns):
        labels=[k for k in [item.get('model_column'),'component','validation_month'] if k and k in columns]
        buckets={}
        for row in rows:
            label=' · '.join(str(row[k]) for k in labels) or item['title']
            value=row['importance']
            if value is not None:buckets.setdefault((label,row['feature']),[]).append(Decimal(value))
        series=sorted({label for label,_ in buckets});features=sorted({feature for _,feature in buckets})
        if len(series)>30 or len(features)>100:raise WebDataError('중요도 모델/상품 범위를 좁히세요.',413)
        return dict(type='line',title='저장 설명변수 중요도 · 선택 조건',x_label='설명변수(축에 올리면 원문·상세 표/CSV)',tick_labels={feature:(str(i+1)+': '+feature[:12]+('…' if len(feature)>12 else '')) for i,feature in enumerate(features)},y_label='중요도 (0~1)',series=[dict(key=f's{i}',label=label) for i,label in enumerate(series)],points=[dict(x=feature,values={f's{i}':float(sum(buckets[(label,feature)])/len(buckets[(label,feature)])) if (label,feature) in buckets else None for i,label in enumerate(series)}) for feature in features],note='현재 표/CSV와 같은 필터의 저장 중요도. 같은 모델·구성요소·월·변수의 상품별 중요도는 동등 비중 평균. 분류/회귀·월은 별도 계열이며 학습·인과효과·성능 우열을 뜻하지 않습니다.')
    if {'actual_kg','predicted_kg','forecast_date'}.issubset(columns):
        groups={}
        for r in rows:
            values=groups.setdefault(r['forecast_date'][:10],dict(actual_kg=Decimal(0),predicted_kg=Decimal(0)))
            for c in values:values[c]+=Decimal(r[c])
        if len(groups)>370:raise WebDataError('기간을 좁히세요.',413)
        return dict(type='line',title='과거 실제 주문·예측 합계 · '+str(filters.get('model') or '선택 모델'),x_label='과거 평가 대상일',y_label='kg',series=[dict(key='actual_kg',label='실제 주문'),dict(key='predicted_kg',label='예측')],points=[dict(x=x,values={k:float(v) for k,v in d.items()}) for x,d in sorted(groups.items())],note='선택 원점·사업자/상품 합계. 다른 원점·모델을 섞으면 합계가 중복되므로 하나씩 선택합니다.')
    if metric in ['MAE','RMSE','MAE_7days','Bias','WAPE'] and metric in columns and item.get('model_column'):
        if 'scope' in columns and len({r['scope'] for r in rows})>1:raise WebDataError('평가 집계 범위를 하나 선택하세요.',400)
        x=item['model_column'];seen=[r[x] for r in rows]
        if len(seen)!=len(set(seen)):raise WebDataError('모델당 여러 조건이 있습니다. 기존 PNG/상세 표로 조건을 확인하세요.',400)
        points=[dict(x=r[x],values={metric:float(r[metric]) if r[metric] is not None else None}) for r in rows]
        return dict(type='line',title='과거 모델별 '+metric,x_label='기존 연구 모델',y_label='%' if metric=='WAPE' else 'kg',series=[dict(key=metric,label=metric)],points=points,note='상품 동일 비중/사례 전체/상품 합산 후 지표는 서로 다릅니다. 현재 선택 집계 범위를 확인하세요.')
    raise WebDataError('이 표의 새 조회 그래프는 제공하지 않습니다. 기존 연구 PNG와 상세 원문을 확인하세요.',400)
