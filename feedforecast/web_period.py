# 학습 안내: 선택 버전·소속·기간의 읽기 전용 기술통계를 표·그래프·CSV에 공통 적용한다.
# 학습 관점: 부분월/연 / 표본분산·CV / 기간 이전 MA / 원자료 버전·NULL.
"""Period-scoped read-only descriptive views. No model/research runner or writes."""
import math,threading
from pathlib import Path
import pandas as pd
from .web_result_store import WebDataError

VIEWS={'daily','monthly','yearly','statistics','moving','correlation','farms','overview'}
VERSIONS={'V2':'data/integrated','V3':'data/oracle_v3','V4':'data/oracle_v4'}

# 등록된 경로를 문자열로 읽어 ID 원문을 유지하고 빈 문자열은 결측으로 구분한다. 캐시 표의 사본을 반환해 요청 간 변경을 막는다.
def read(store,path):
    p=store.local(path);key=(str(p),p.stat().st_mtime_ns,p.stat().st_size)
    with store._lock:
        cache=getattr(store,'_period_frames',{});store._period_frames=cache
        if path not in cache or cache[path][0]!=key:cache[path]=(key,pd.read_csv(p,dtype=str,keep_default_na=False).replace('',None))
        return cache[path][1].copy()

# V2/V3/V4의 실제 마스터를 각각 읽는다. 날짜 이동·상품 의미·ID가 다른 버전을 자동 연결하지 않는다.
def masters(store,version):
    if version not in VERSIONS:raise WebDataError('지원하지 않는 자료 버전',400)
    folder=VERSIONS[version];b=read(store,folder+'/businesses.csv');p=read(store,folder+'/products.csv');f=read(store,folder+'/farms.csv')
    if 'farm_name' not in f:f['farm_name']='가상 농가 '+f.farm_id
    return b,p,f

# 버전별 일별 수요 열을 통일하고 날짜/수요 kg만 계산 자료형으로 바꿔 표와 출처를 반환한다.
def daily_source(store,version):
    path={'V2':'data/integrated/daily_demand.csv','V3':'data/processed/daily_demand_v3.csv','V4':'data/processed_v4/daily_demand_v4.csv'}[version]
    d=read(store,path).rename(columns={'order_qty_kg':'demand_kg'});d['date']=pd.to_datetime(d.date);d['demand_kg']=pd.to_numeric(d.demand_kg,errors='raise');return d,path

def options(store,version='V4'):
    b,p,f=masters(store,version);d,path=daily_source(store,version)
    records=lambda frame:frame.astype(object).where(pd.notna(frame),None).to_dict('records')
    return dict(version=version,businesses=records(b),products=records(p),farms=records(f),date_from=d.date.min().strftime('%Y-%m-%d'),date_to=d.date.max().strftime('%Y-%m-%d'),source=path,note='V2: 원본 날짜·B/F/P 문자열ID·3종 공통상품. V3:1421일 이동 날짜·사업자별3종(9개). V4:사업자별성장단계9종(27개). 버전 사이 ID/날짜/수량정밀도를 자동 혼합하지 않습니다.')

# 선택 버전에 존재하는 문자열 ID와 사업자 소속이 일치하는지 확인하고 마스터3개를 반환한다.
def validate_scope(store,version,business_id,product_id,farm_id):
    b,p,f=masters(store,version);owners=[]
    for value,frame,key in [(business_id,b,'business_id'),(product_id,p,'product_id'),(farm_id,f,'farm_id')]:
        if value and value not in set(frame[key]):raise WebDataError('선택 버전에 없는 식별번호: '+key,404)
        if value and key=='business_id':owners.append(value)
        elif value and 'business_id' in frame:owners.extend(frame.loc[frame[key]==value,'business_id'])
    if len(set(owners))>1:raise WebDataError('사업자·상품·농가 소속 불일치',400)
    return b,p,f

# V2 통합 주문과 V3/V4 확정 주문을 서로 다른 규약으로 읽어 주문·소비 표를 반환한다. 주문은 소비의 대체값이 아니다.
def transactions(store,version):
    folder=VERSIONS[version]
    if version=='V2':
        o=read(store,folder+'/customer_orders.csv').rename(columns={'order_date':'date','ordered_kg':'demand_kg'})
        c=read(store,'data/original/farm_daily_consumption.csv').rename(columns={'consumption_kg':'consumed_kg'})
        c=c.merge(read(store,folder+'/farms.csv')[['farm_id','business_id']],on='farm_id',validate='many_to_one')
    else:
        o=read(store,folder+'/orders.csv');o=o[(o.order_status=='CONFIRMED') & o.data_source.isin(['SIMULATED','ACTUAL'])]
        o=read(store,folder+'/order_items.csv').merge(o[['order_id','farm_id','ordered_at']],on='order_id',validate='many_to_one').rename(columns={'ordered_at':'date','ordered_qty_kg':'demand_kg'})
        farms=read(store,folder+'/farms.csv')[['farm_id','business_id']];o=o.merge(farms,on='farm_id',validate='many_to_one')
        c=read(store,folder+'/farm_daily_consumptions.csv').rename(columns={'usage_date':'date'});c=c.merge(farms,on='farm_id',validate='many_to_one')
    for d,col in [(o,'demand_kg'),(c,'consumed_kg')]:d['date']=pd.to_datetime(d.date).dt.normalize();d[col]=pd.to_numeric(d[col],errors='raise')
    return o,c

def names(frame,b,p,f):
    for key,label,master in [('business_id','business_name',b),('product_id','product_name',p),('farm_id','farm_name',f)]:
        if key in frame and label not in frame:frame=frame.merge(master[[key,label]+(['product_code'] if key=='product_id' and 'product_code' in master and 'product_code' not in frame else [])],on=key,how='left',validate='many_to_one')
    return frame

# 등록된 view와 선택 조건으로 DataFrame 및 출처/범위 메타정보를 반환한다. 원연구 저장표와 모델을 갱신하지 않는다.
# 선택기간을 먼저 자른 뒤 월·연을 묶으므로 부분 기간 합계를 완전한 월/연 합계로 오해하지 않는다.
def calculate(store,view,*,version='V4',business_id=None,product_id=None,farm_id=None,date_from=None,date_to=None,other_product_id=None):
    if view not in VIEWS:raise WebDataError('등록되지 않은 기간 집계',404)
    b,p,f=validate_scope(store,version,business_id,product_id,farm_id);daily,path=daily_source(store,version)
    lo=pd.Timestamp(date_from) if date_from else daily.date.min();hi=pd.Timestamp(date_to) if date_to else daily.date.max()
    if lo>hi:raise WebDataError('시작일이 종료일보다 늦습니다.',400)
    if lo<daily.date.min() or hi>daily.date.max():raise WebDataError('선택 버전의 관측기간 밖입니다.',400)
    def select(d,product=True,period=True):
        d=d.copy()
        for k,value in [('business_id',business_id),('product_id',product_id if product else None),('farm_id',farm_id)]:
            if value and k in d:d=d[d[k]==value]
        if period:d=d[d.date.between(lo,hi)]
        return d
    # Farm-filtered demand uses certified product observation dates, not consumption missingness.
    if farm_id:
        o,c=transactions(store,version);events=select(o,product=False,period=False).groupby(['business_id','product_id','date'],as_index=False).demand_kg.sum()
        owner=f.loc[f.farm_id==farm_id,'business_id'].iloc[0];calendar=daily[daily.business_id==owner][['business_id','product_id','date']]
        daily=calendar.merge(events,on=['business_id','product_id','date'],how='left',validate='one_to_one');daily['demand_kg']=daily.demand_kg.fillna(0)
    all_days=select(daily,period=False);window=select(daily)
    note='선택기간을 먼저 자른 뒤 집계. 확인된 주문 관측일의 무주문은0, 소비 미관측은NULL. 표본분산 ddof=1, 평균0의CV는NULL. 원연구/회귀 재적합 없음.'
    ids=['business_id','product_id']
    if view in ['daily','monthly','yearly']:
        d=window.copy();d['observed_from']=d.date;d['observed_to']=d.date
        d['date']=d.date if view=='daily' else d.date.dt.to_period('M' if view=='monthly' else 'Y').dt.start_time
        result=d.groupby(ids+['date'],as_index=False).agg(demand_kg=('demand_kg',lambda x:x.sum(min_count=1)),observed_days=('demand_kg','count'),observed_from=('observed_from','min'),observed_to=('observed_to','max'))
    # 관측수·평균·표본분산 ddof=1·표준편차·CV%를 계산한다. sum(min_count=1)은 전부 결측의 합을0으로 만들지 않으며 평균0 CV는NULL이다.
    elif view=='statistics':
        result=window.groupby(ids,as_index=False).demand_kg.agg(days='count',mean_kg='mean',variance_kg2='var',std_kg='std',total_kg=lambda values:values.sum(min_count=1),median_kg='median',min_kg='min',max_kg='max');result['cv_percent']=result.std_kg/result.mean_kg.where(result.mean_kg.ne(0))*100;zeros=window.assign(zero=window.demand_kg.eq(0)).groupby(ids,as_index=False).zero.sum().rename(columns={'zero':'zero_days'});result=result.merge(zeros,on=ids,validate='one_to_one');result['zero_rate_percent']=result.zero_days/result.days.where(result.days.gt(0))*100
    # 같은 버전의 전체 이전 관측으로 후행 MA7/14/30을 먼저 계산한 뒤 표시 기간을 자른다.
    elif view=='moving':
        d=all_days.sort_values(ids+['date']).copy()
        for n in [7,14,30]:d[f'ma{n}_kg']=d.groupby(ids).demand_kg.transform(lambda s:s.rolling(n,min_periods=n).mean())
        result=d[d.date.between(lo,hi)];note+=' MA는 표시 시작일 이전의 같은 버전 관측을 포함해 계산한 뒤 자릅니다.'
    # 동일 사업자의 같은 날짜 짝 관측만 사용한다. 표본 부족/상수 변수의 r는NULL이며 인과관계로 해석하지 않는다.
    elif view=='correlation':
        if not product_id or not other_product_id:raise WebDataError('같은 사업자의 상품 두 개를 선택하세요.',400)
        other=p[p.product_id==other_product_id]
        if other.empty:raise WebDataError('비교 상품이 선택 버전에 없습니다.',404)
        first=p[p.product_id==product_id]
        if 'business_id' in p and first.business_id.iloc[0]!=other.business_id.iloc[0]:raise WebDataError('같은 사업자의 상품만 비교합니다.',400)
        # Re-select without the first-product restriction for paired observations.
        full=daily.copy()
        if business_id:full=full[full.business_id==business_id]
        full=full[full.date.between(lo,hi)&full.product_id.isin([product_id,other_product_id])]
        records=[]
        for owner,g in full.groupby('business_id'):
            wide=g.pivot(index='date',columns='product_id',values='demand_kg')
            if product_id not in wide or other_product_id not in wide:continue
            pair=wide[[product_id]].dropna() if product_id==other_product_id else wide[[product_id,other_product_id]].dropna();x=pair[product_id];y=pair[other_product_id]
            r=x.corr(y) if len(pair)>1 and x.nunique()>1 and y.nunique()>1 else None
            for day in pair.index:records.append(dict(business_id=owner,product_id=product_id,other_product_id=other_product_id,date=day,x_kg=x.loc[day],y_kg=y.loc[day],pearson_r=r,sample_count=len(pair)))
        result=pd.DataFrame(records,columns=['business_id','product_id','other_product_id','date','x_kg','y_kg','pearson_r','sample_count'])
    # 기간 안의 같은 날짜 주문을1사건으로 합산하고 연속 사건 차이를 일 단위 주기로 계산한다. 소비 미수집은0으로 채우지 않는다.
    elif view=='farms':
        o,c=transactions(store,version);o=select(o);c=select(c).groupby(['business_id','farm_id','product_id','date'],as_index=False).consumed_kg.sum(min_count=1)
        events=o.groupby(['business_id','farm_id','product_id','date'],as_index=False).demand_kg.sum().sort_values(['farm_id','product_id','date'])
        events['interval']=events.groupby(['farm_id','product_id']).date.diff().dt.days
        group=['business_id','farm_id','product_id'];stats=events.groupby(group,as_index=False).agg(order_days=('date','count'),qty_mean_kg=('demand_kg','mean'),order_total_kg=('demand_kg','sum'),interval_mean=('interval','mean'),interval_std=('interval','std'),interval_median=('interval','median'),interval_min=('interval','min'),interval_max=('interval','max'))
        consumption=c.groupby(group,as_index=False).agg(consumption_days=('consumed_kg','count'),consumption_total_kg=('consumed_kg',lambda s:s.sum(min_count=1)),daily_consumption_mean_kg=('consumed_kg','mean'))
        combos=f[['business_id','farm_id']].merge(p[['business_id','product_id']] if 'business_id' in p else p[['product_id']],how='inner' if 'business_id' in p else 'cross')
        for key,value in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)]:
            if value:combos=combos[combos[key]==value]
        counts=window.groupby(ids,as_index=False).demand_kg.count().rename(columns={'demand_kg':'observed_days'})
        result=combos.merge(stats,on=group,how='left').merge(consumption,on=group,how='left').merge(counts,on=ids,how='left')
        for key in ['order_days','order_total_kg']:result[key]=result[key].fillna(0)
        result['daily_order_mean_kg']=result.order_total_kg/result.observed_days.where(result.observed_days.gt(0));
        herd=read(store,'data/processed_v4/web_stage_52/views/herd_monthly.csv') if version!='V2' else read(store,'data/original/farm_monthly_herd.csv').rename(columns={'month':'source_month'})
        if version=='V2':herd['date']=herd.source_month+'-01';herd=herd.merge(f[['farm_id','business_id']],on='farm_id',validate='many_to_one')
        herd['date']=pd.to_datetime(herd.date);herd['head_count']=pd.to_numeric(herd.head_count);herd=select(herd,product=False)
        hm=herd.groupby(['business_id','farm_id'],as_index=False).agg(head_mean=('head_count','mean'),herd_months=('date','count'));result=result.merge(hm,on=['business_id','farm_id'],how='left');result['head_interval']=result.head_mean*result.interval_mean;
        note+=' 주문 간격은 선택기간 안의 서로 다른 주문일 사이만 계산. 같은 날 복수 주문은 한 사건. 기간 밖 주문/소비를 사용하지 않습니다.'
    else:
        o,c=transactions(store,version);o=select(o);c=select(c)
        records=[]
        for owner,g in window.groupby('business_id'):
            oo=o[o.business_id==owner];cc=c[c.business_id==owner]
            records.append(dict(data_version=version,business_id=owner,product_id=product_id,farm_id=farm_id,product_count=g.product_id.nunique(),farm_count=(f[f.business_id==owner].farm_id.nunique() if not farm_id else 1),observed_days=g.date.nunique(),date_from=lo,date_to=hi,order_events=len(oo.groupby(['farm_id','product_id','date'])),order_total_kg=oo.demand_kg.sum(),consumption_observations=int(cc.consumed_kg.count()),consumption_total_kg=cc.consumed_kg.sum(min_count=1),source_policy='V2 SHIPPED/OPEN 통합 모의 주문' if version=='V2' else 'CONFIRMED·SIMULATED/ACTUAL kg 주문'))
        result=pd.DataFrame(records,columns=['data_version','business_id','product_id','farm_id','product_count','farm_count','observed_days','date_from','date_to','order_events','order_total_kg','consumption_observations','consumption_total_kg','source_policy'])
    if result.empty and not len(result.columns):result=pd.DataFrame(columns=['business_id','product_id','observed_days'])
    for key in ['zero_days','days','observed_days','order_days','consumption_days','herd_months','sample_count','product_count','farm_count','order_events','consumption_observations']:
        if key in result:result[key]=result[key].astype('Int64')
    if 'data_version' not in result:result.insert(0,'data_version',version)
    if farm_id and 'farm_id' not in result:result['farm_id']=farm_id
    result['period_from']=lo.strftime('%Y-%m-%d');result['period_to']=hi.strftime('%Y-%m-%d')
    result=names(result,b,p,f)
    if other_product_id and 'other_product_id' in result:result['other_product_name']=p.set_index('product_id').product_name.get(other_product_id)
    if view=='overview':note+=' 현황의 상품/농가 ID NULL은 조회 필터 미지정(전체)을 뜻합니다.'
    if view in ['overview','farms']:path+=' + '+VERSIONS[version]+'/customer_orders.csv + data/original/farm_daily_consumption.csv' if version=='V2' else ' + '+VERSIONS[version]+'/orders.csv + '+VERSIONS[version]+'/order_items.csv + '+VERSIONS[version]+'/farm_daily_consumptions.csv'
    if view=='farms':path+=' + 월별 두수 참고 자료(기간 내 기록만)'
    return result,dict(version=version,source=path,date_from=lo.strftime('%Y-%m-%d'),date_to=hi.strftime('%Y-%m-%d'),note=note)

# 같은 calculate 결과에 표 전용 검색·정렬·페이지를 적용한다. 숫자를 표시로 반올림하지 않고 원값 문자열/NULL로 전달한다.
def table(store,item,**kwargs):
    scope={k:kwargs.get(k) for k in ['business_id','product_id','farm_id','date_from','date_to','other_product_id']};scope['version']=kwargs.get('version','V4')
    frame,meta=calculate(store,item['period_view'],**scope)
    q=kwargs.get('q','').casefold()
    if q:frame=frame[frame.apply(lambda row:any(q in str(v).casefold() for v in row if pd.notna(v)),axis=1)]
    sort=kwargs.get('sort') or frame.columns[0]
    if sort not in frame:raise WebDataError('정렬 컬럼이 없습니다.',400)
    frame=frame.sort_values(sort,ascending=kwargs.get('direction','asc')=='asc',na_position='last',kind='stable')
    def safe(v):
        if pd.isna(v):return None
        if isinstance(v,pd.Timestamp):return v.strftime('%Y-%m-%d')
        return str(v)
    records=[{k:safe(v) for k,v in row.items()} for row in frame.to_dict('records')];total=len(records);page=kwargs.get('page',1);size=kwargs.get('page_size',20)
    if kwargs.get('all_rows') and total>50000:raise WebDataError('CSV가5만행을 넘습니다. 기간/상품을 좁히세요.',413)
    return dict(id=item['id'],title=item['title'],columns=list(frame.columns),rows=records if kwargs.get('all_rows') else records[(page-1)*size:page*size],total=total,page=page,page_size=size,source=meta['source'],data_version=meta['version'],note=f"{meta['date_from']}~{meta['date_to']} · {meta['note']}",supports=dict(business_id=True,product_id=True,farm_id=True,date=True),numeric_columns=[k for k in frame if pd.api.types.is_numeric_dtype(frame[k])],column_terms={k:('identifier' if k.endswith('_id') else item.get('column_terms',{}).get(k)) for k in frame if k.endswith('_id') or k in item.get('column_terms',{})},column_labels={'business_name':'사업자명','farm_name':'농가명','product_name':'상품명','other_product_name':'비교 상품명','product_count':'포함 상품 수','farm_count':'선택 범위 등록 농가 수','order_events':'일별 주문 사건 수','consumption_observations':'소비 관측 건수','source_policy':'버전별 자료 출처 정책','data_version':'자료 버전','period_from':'조회기간 시작','period_to':'조회기간 종료','herd_months':'기간 내 두수 월 기록 수','observed_from':'실제 포함 시작일','observed_to':'실제 포함 종료일','x_kg':'선택 상품 수요 kg','y_kg':'비교 상품 수요 kg'},column_precision={k:0 for k in ['zero_days','days','observed_days','order_days','consumption_days','herd_months','sample_count','product_count','farm_count','order_events','consumption_observations'] if k in frame})

# 표와 같은 calculate 결과를 그림 데이터로 변환한다. kg/kg²/%/일을 구분하고 명칭 축약은 표시용이며 회귀를fit하지 않는다.
def plot(store,identifier,metric='mean_kg',farm_plot='farm-cycle',**scope):
    scope={k:(v.isoformat() if hasattr(v,'isoformat') else v) for k,v in scope.items()}
    item=store.registered(identifier,'csv')
    if not item.get('period_view'):raise WebDataError('등록된 기간 조회 자료만 허용합니다.',400)
    d,meta=calculate(store,item['period_view'],**scope);view=item['period_view']
    def value(v):return None if pd.isna(v) or not math.isfinite(float(v)) else float(v)
    if d.empty:raise WebDataError('선택기간의 자료가 없습니다.',404,code='EMPTY_RESULT')
    if view=='correlation':
        if d.business_id.nunique()>1:raise WebDataError('산점도는 사업자 하나를 선택하세요.',400)
        return dict(type='scatter',title='선택기간 상품쌍 수요 상관',x_label=d.product_name.iloc[0]+' (kg)',y_label=d.other_product_name.iloc[0]+' (kg)',points=[dict(x=value(r.x_kg),y=value(r.y_kg),label=r.date.strftime('%Y-%m-%d')) for r in d.itertuples()],stats=dict(pearson_r=value(d.pearson_r.iloc[0]),sample_count=len(d)),scope=scope,source=meta['source'],note=meta['note'])
    if view=='farms':
        mapping={'farm-cycle':('interval_mean','qty_mean_kg','평균 주문 간격(일)','평균1회 주문량(kg)'), 'consumption':('daily_consumption_mean_kg','daily_order_mean_kg','관측일 평균 소비량(kg)','관측일 평균 주문량(kg)'), 'herd-regression':('head_interval','qty_mean_kg','기간 관측 평균 두수×주기(마리·일)','평균1회 주문량(kg)')}
        if farm_plot not in mapping:raise WebDataError('지원하지 않는 농가 그래프',400)
        x,y,xl,yl=mapping[farm_plot]
        return dict(type='scatter',title='선택기간 농가 '+farm_plot,x_label=xl,y_label=yl,points=[dict(x=value(r[x]),y=value(r[y]),label=f"{r['farm_name']} · {r['product_name']}") for r in d.to_dict('records') if pd.notna(r[x]) and pd.notna(r[y])],stats={'combinations':len(d)},scope=scope,source=meta['source'],note=meta['note']+' 두수는 기간 내 기록된 월의 평균이며 월 기록이 없으면NULL. 기존 회귀계수는 변경하지 않습니다.')
    tick_labels=None
    if view in ['statistics','overview']:
        key=metric if view=='statistics' else 'order_total_kg'
        if key not in d or not pd.api.types.is_numeric_dtype(d[key]):raise WebDataError('지원하지 않는 비교 통계 항목',400)
        points=[dict(x=' · '.join(str(row[k]) for k in ['business_name','product_name'] if k in row and pd.notna(row[k])),values={key:value(row[key])}) for row in d.to_dict('records')];keys=[key];
        if view=='statistics':tick_labels={point['x']:str(row['business_id'])+' · '+str(row.get('product_code',row['product_id'])) for point,row in zip(points,d.to_dict('records'))}
        xl='사업자·상품';unit='%' if key.endswith('_percent') else 'kg²' if key=='variance_kg2' else '일' if key in ['days','zero_days'] else 'kg'
    else:
        keys=['demand_kg']+(['ma7_kg','ma14_kg','ma30_kg'] if view=='moving' else [])
        if view=='moving' and d[['business_id','product_id']].drop_duplicates().shape[0]!=1:raise WebDataError('이동평균은 상품 하나를 선택하세요.',400)
        g=d.groupby('date',as_index=False)[keys].sum(min_count=1);points=[dict(x=r['date'].strftime('%Y-%m-%d'),values={k:value(r[k]) for k in keys}) for r in g.to_dict('records')];xl='선택기간에 포함된 관측일/부분 집계월·연';unit='kg'
    if len(points)>2000:raise WebDataError('그래프 범위를 좁히세요.',413)
    return dict(type='line',tick_labels=tick_labels,title='선택기간 '+item['title'],x_label=xl,y_label=unit,series=[dict(key=k,label=k) for k in keys],points=points,scope=scope,source=meta['source'],stats={'rows':len(d)},note=meta['note'])
