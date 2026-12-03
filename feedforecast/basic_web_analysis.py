# 학습 안내: 등록된 기존 통계 자료를 조회해 작은 그래프 응답으로 투영한다.
# 학습 관점: 고정 연구 범위 / 필터·빈값·오류 / 상관계수 / 표시와 재학습 구분.
"""52단계: 등록된 기술통계 표의 조회/작은 그래프 투영. 모델·연구 실행기·저장 호출 없음."""
import math
from .web_result_store import WebDataError

# 메뉴의 등록 명세와 자료 계보를 반환한다. 현재 전체 입력 해시를 확인하지 않은 저장표를 최신이라고 단정하지 않는다.
def page(store,menu_id):
    pages=store.json('web/catalog/basic_pages.json')
    for spec in pages:
        if spec['menu_id']==menu_id:
            lineage=store.json('data/processed_v4/web_stage_52/view_lineage_52.json')
            return {**spec,'view_meta':dict(source_from=lineage['source_from'],source_to=lineage['source_to'],current_input_verification='현재 원본 전체 해시 대조 미수행: 저장/조회용 표의 최신성 확인 불가',model_fit=False)}
    raise WebDataError('이 단계에서 연결하지 않은 화면입니다.',404)

# 등록 문서만 크기 제한 안에서 읽어 원문/버전/출처를 반환한다. 임의 파일 경로를 입력받지 않는다.
def document(store,identifier):
    item=store.registered(identifier,'text');path=store.resolve(item)
    if path.stat().st_size>1024*1024:raise WebDataError('문서 크기 제한을 초과했습니다.',413)
    return dict(id=identifier,title=item['title'],data_version=item['data_version'],source=str(path.relative_to(store.root)).replace('\\','/'),text=path.read_text(encoding='utf-8-sig'))

# 그래프 종류와 지원 필터로 등록 CSV를 선택해 선/산점도·단위·범위·요약을 반환한다. 모델 학습과 결과 저장은 하지 않는다.
# 비지원 필터·잘못된 ID/기간은 오류, 유효한 빈 선택은 EMPTY_RESULT로 구분한다.
def plot(store,kind,*,business_id=None,product_id=None,other_product_id=None,farm_id=None,date_from=None,date_to=None,dataset_id='basic_daily'):
    import pandas as pd
    if date_from and date_to and date_from>date_to:raise WebDataError('시작일이 종료일보다 늦습니다.',400)
    # 자료가 지원하는 식별자·날짜만 적용한 원문 행을 반환한다. 고정 집계에 임의 기간 의미를 부여하지 않는다.
    def selected(identifier,product=True,date=True):
        item,columns,rows=store.csv(identifier);values=[]
        if farm_id and 'farm_id' not in columns:raise WebDataError('이 그래프 자료는 농가 필터를 지원하지 않습니다.',400)
        for key,value,master in [('business_id',business_id,'businesses'),('product_id',product_id,'products'),('farm_id',farm_id,'farms')]:
            if value:
                _,_,identities=store.csv(master)
                if not any(r.get(key)==value for r in identities):raise WebDataError('존재하지 않는 조회 식별번호입니다: '+key,404)
        if (date_from or date_to) and date and not item.get('date_column'):raise WebDataError('이 정적 집계는 기간 필터를 지원하지 않습니다.',400)
        for row in rows:
            if business_id and row.get('business_id')!=business_id:continue
            if farm_id and row.get('farm_id')!=farm_id:continue
            if product and product_id and row.get('product_id')!=product_id:continue
            key=item.get('date_column')
            if date and key and date_from and row[key][:10]<str(date_from):continue
            if date and key and date_to and row[key][:10]>str(date_to):continue
            values.append(row)
        return item,values
    def finite(v):return None if pd.isna(v) or not math.isfinite(float(v)) else float(v)
    def numeric(d,cols):
        for col in cols:d[col]=pd.to_numeric(d[col],errors='coerce')
        return d
    stats={};note=' 조회용 기술통계이며 모델 예측·학습을 실행하지 않습니다.'
    if kind in ['timeline','moving','herd-time','weekday']:
        if kind=='timeline':
            if dataset_id not in ['basic_daily','basic_monthly','basic_yearly']:raise WebDataError('시간 집계 자료가 아닙니다.',400)
            identifier=dataset_id;keys=['demand_kg'];x='date';title='일별·월별·연도별 주문 수요';unit='kg';labels={'demand_kg':'확정 주문량'}
        elif kind=='moving':
            if not product_id:raise WebDataError('이동평균 그래프는 상품 한 개를 선택하세요.',400)
            identifier='basic_moving_average';keys=['demand_kg','ma7_kg','ma14_kg','ma30_kg'];x='date';title='선택 상품의 MA7·MA14·MA30';unit='kg';labels={'demand_kg':'일별 주문량','ma7_kg':'MA7','ma14_kg':'MA14','ma30_kg':'MA30'}
        elif kind=='herd-time':identifier='basic_herd_monthly';keys=['head_count','growing','early_fattening','late_fattening'];x='date';title='원본 월별 사육 두수 · 1421일 이동 기준일';unit='마리';labels={'head_count':'전체','growing':'육성기','early_fattening':'비육 전기','late_fattening':'비육 후기'};note+=' 원본 월별 관측을 이동한 기준일이며 실제 V4 달력월 집계가 아닙니다.'
        else:identifier='basic_weekday';keys=['daily_mean_kg'];x='weekday';title='요일별 하루 평균 주문량';unit='kg';labels={'daily_mean_kg':'일평균 주문량'}
        item,values=selected(identifier,product=kind!='herd-time')
        if not values:raise WebDataError('선택 조건의 그래프 자료가 없습니다.',404,code='EMPTY_RESULT')
        d=numeric(pd.DataFrame(values),keys)
        if kind=='moving':d=d.sort_values(x)
        else:d=d.groupby(x,as_index=False)[keys].sum(min_count=1).sort_values(x)
        points=[dict(x=str(r[x]),values={k:finite(r[k]) for k in keys}) for r in d.to_dict('records')]
        x_label='요일(0=월~6=일)' if kind=='weekday' else '날짜' if kind!='herd-time' else '원본 월 시작일+1421일'
        result=dict(type='line',title=title,x_label=x_label,y_label=unit,series=[dict(key=k,label=labels[k]) for k in keys],points=points)
    elif kind=='correlation':
        if not product_id or not other_product_id:raise WebDataError('상관 산점도는 두 상품을 선택하세요.',400)
        _,_,products=store.csv('products');lookup={r['product_id']:r for r in products}
        if product_id not in lookup or other_product_id not in lookup:raise WebDataError('존재하지 않는 상품입니다.',404)
        if lookup[product_id]['business_id']!=lookup[other_product_id]['business_id'] or (business_id and lookup[product_id]['business_id']!=business_id):raise WebDataError('동일 사업자의 두 상품을 선택하세요.',400)
        item,values=selected('basic_daily',product=False);d=numeric(pd.DataFrame([r for r in values if r['product_id'] in [product_id,other_product_id]]),['demand_kg'])
        if d.empty:raise WebDataError('선택 조건의 짝지어진 관측이 없습니다.',404,code='EMPTY_RESULT')
        wide=d.pivot(index='date',columns='product_id',values='demand_kg')
        if product_id not in wide or other_product_id not in wide:raise WebDataError('짝지어진 두 상품의 자료가 없습니다.',404,code='EMPTY_RESULT')
        # 같은 날짜의 두 상품이 모두 관측된 짝만 사용한다. 표본2개 미만 또는 상수 변수이면 Pearson r를 정의하지 않는다.
        pairs=wide[[product_id,other_product_id]].dropna() if product_id!=other_product_id else wide[[product_id]].dropna()
        xvals=pairs[product_id];yvals=pairs[other_product_id]
        if isinstance(xvals,pd.DataFrame):xvals=xvals.iloc[:,0];yvals=yvals.iloc[:,0]
        r=xvals.corr(yvals) if len(pairs)>=2 and xvals.nunique()>1 and yvals.nunique()>1 else None
        stats=dict(pearson_r=finite(r) if r is not None else None,sample_count=len(pairs))
        result=dict(type='scatter',title='상품쌍 일별 수요 산점도',x_label=lookup[product_id]['product_name']+' (kg)',y_label=lookup[other_product_id]['product_name']+' (kg)',points=[dict(x=float(x),y=float(y),label=str(day)) for day,x,y in zip(pairs.index,xvals,yvals)])
    elif kind in ['farm-cycle','consumption','herd-regression']:
        item,values=selected('basic_farm_statistics')
        if not values:raise WebDataError('선택 조건의 농가 자료가 없습니다.',404,code='EMPTY_RESULT')
        if kind=='farm-cycle':x,y='interval_mean','qty_mean_kg';xl,yl='평균 주문 간격(일)','평균 1회 주문량(kg)'
        elif kind=='consumption':x,y='daily_consumption_mean_kg','daily_order_mean_kg';xl,yl='일평균 소비량(kg)','일평균 주문량(kg)'
        else:x,y='head_interval','qty_mean_kg';xl,yl='평균 두수×평균 주문 간격(마리·일)','평균 1회 주문량(kg)';note+=' 회귀선이나 새 계수는 학습하지 않았습니다. 기존 회귀 결과는 저장표/로그를 확인하세요.'
        # 관계 그림에 유효한 두 수치가 있는 행만 사용한다. 두수×간격 산점도가 새 회귀계수를 학습하는 것은 아니다.
        d=numeric(pd.DataFrame(values),[x,y]).dropna(subset=[x,y])
        result=dict(type='scatter',title='농가별 '+xl+' / '+yl,x_label=xl,y_label=yl,points=[dict(x=float(r[x]),y=float(r[y]),label=r['farm_id']+' · '+r['product_name']) for r in d.to_dict('records')]);stats['sample_count']=len(d)
    else:raise WebDataError('지원하지 않는 그래프입니다.',404)
    if len(result['points'])>2000:raise WebDataError('그래프 범위가 큽니다. 상품/기간을 좁혀 주세요.',413)
    result.update(stats=stats,source=str(store.resolve(item).relative_to(store.root)).replace('\\','/'),scope=dict(business_id=business_id,product_id=product_id,other_product_id=other_product_id,farm_id=farm_id,date_from=str(date_from) if date_from else None,date_to=str(date_to) if date_to else None),note=note)
    return result
