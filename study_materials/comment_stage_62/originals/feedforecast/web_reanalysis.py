"""공통 입력 검증/과거 행렬을 재사용하는 무학습 기술통계. 원본에 쓰지 않는다."""
import pandas as pd
from .contracts import AnalysisResult,Status
from .data_validation import validate
from . import _legacy

def compute(bundle,settings,scope,operations):
    n=validate(bundle,settings);e=_legacy.operational()
    base,start,_=e.choose_origin(n,scope.get('forecast_base_date'))
    for key in ['date_from','date_to']:
        if scope.get(key) and not start<=pd.Timestamp(scope[key])<=base:raise ValueError('관측기간은 확인된 과거 구간 안에서 선택하세요.')
    # choose_origin/prepare는 기존 예측과 동일한 확정 출처·마감·미래 절단 규칙이다.
    prepared=e.prepare(n,base,start);combos=prepared['combos']
    f=pd.DataFrame(prepared['demand'].T,columns=pd.MultiIndex.from_frame(combos[['business_id','farm_id','product_id']]))
    f.index=prepared['dates'];f=f.stack([0,1,2],future_stack=True).rename('demand_kg').reset_index()
    f.columns=['date','business_id','farm_id','product_id','demand_kg']
    for key in ['business_id','product_id','farm_id']:
        if scope.get(key):f=f[f[key].astype(str)==scope[key]]
    if scope.get('date_from'):f=f[f.date>=pd.Timestamp(scope['date_from'])]
    if scope.get('date_to'):f=f[f.date<=pd.Timestamp(scope['date_to'])]
    if f.empty:raise ValueError('선택 범위의 확인된 관측 자료가 없습니다.')
    daily=f.groupby(['business_id','product_id','date'],as_index=False).demand_kg.sum()
    tables={}
    if 'data_check' in operations:
        tables['validation']=pd.DataFrame([{'table':k,'rows':len(v),'status':'PASS'} for k,v in bundle.frames.items()])
    if 'daily_statistics' in operations:
        tables['daily']=daily
        for label,freq in [('monthly','MS'),('yearly','YS')]:
            tables[label]=daily.groupby(['business_id','product_id',pd.Grouper(key='date',freq=freq)],as_index=False).agg(demand_kg=('demand_kg','sum'),observed_days=('date','count'))
    if 'statistics' in operations:
        d=daily.groupby(['business_id','product_id']).demand_kg.agg(days='count',mean_kg='mean',variance_kg2='var',std_kg='std',total_kg='sum',median_kg='median').reset_index()
        d['cv_percent']=d.std_kg/d.mean_kg.where(d.mean_kg.ne(0))*100;tables['statistics']=d
    if 'correlation_moving' in operations:
        # 경계 이전 과거를 포함해 MA를 계산한 뒤 표시 기간을 자른다.
        h=pd.DataFrame(prepared['demand'].T,columns=pd.MultiIndex.from_frame(combos[['business_id','farm_id','product_id']]))
        h.index=prepared['dates'];h=h.stack([0,1,2],future_stack=True).rename('demand_kg').reset_index();h.columns=f.columns
        for key in ['business_id','product_id','farm_id']:
            if scope.get(key):h=h[h[key].astype(str)==scope[key]]
        h=h.groupby(['business_id','product_id','date'],as_index=False).demand_kg.sum().sort_values(['business_id','product_id','date'])
        for k in [7,14,30]:h[f'ma{k}_kg']=h.groupby(['business_id','product_id']).demand_kg.transform(lambda x:x.rolling(k,min_periods=k).mean())
        if scope.get('date_from'):h=h[h.date>=pd.Timestamp(scope['date_from'])]
        if scope.get('date_to'):h=h[h.date<=pd.Timestamp(scope['date_to'])]
        tables['moving_average']=h;rows=[]
        for b,d in daily.groupby('business_id'):
            wide=d.pivot(index='date',columns='product_id',values='demand_kg')
            for x in wide:
                for y in wide:
                    if x!=y:rows.append(dict(business_id=b,product_id=x,other_product_id=y,pearson_r=wide[x].corr(wide[y]),sample_count=len(wide[[x,y]].dropna())))
        tables['correlation']=pd.DataFrame(rows,columns=['business_id','product_id','other_product_id','pearson_r','sample_count'])
    if 'farm_summary' in operations:
        events=f[f.demand_kg>0].sort_values(['farm_id','product_id','date']).copy()
        events['interval']=events.groupby(['farm_id','product_id']).date.diff().dt.days
        g=events.groupby(['business_id','farm_id','product_id'],as_index=False).agg(order_days=('date','count'),qty_mean_kg=('demand_kg','mean'),order_total_kg=('demand_kg','sum'),interval_mean=('interval','mean'),interval_std=('interval','std'),interval_median=('interval','median'),interval_min=('interval','min'),interval_max=('interval','max'))
        c=n['consumption'].copy();c=c[c.date.between(f.date.min(),f.date.max())]
        c=c.groupby(['farm_id','product_id'],as_index=False).agg(consumption_total_kg=('consumed_kg','sum'),consumption_days=('date','nunique'),daily_consumption_mean_kg=('consumed_kg','mean'))
        tables['farm_summary']=g.merge(c,on=['farm_id','product_id'],how='left',validate='one_to_one')
        herd=pd.read_csv(settings.project_root/'data/original/farm_monthly_herd.csv',dtype=str)
        farms=bundle.frames['farms'][['farm_id','business_id','farm_name']].copy();farms['source_farm_code']=farms.farm_name.str.extract(r'(F\d+)$')
        herd=herd.rename(columns={'farm_id':'source_farm_code','month':'source_month'}).merge(farms,on='source_farm_code',validate='many_to_one')
        month=pd.to_datetime(herd.source_month+'-01');herd['date']=month+pd.Timedelta(days=1421);herd['available_date']=month+pd.offsets.MonthBegin(1)+pd.Timedelta(days=1421)
        # 원본 월 관측 참고표이며 미래 월은 제외. 실제 공개 시점은 알려져 있지 않다.
        herd=herd[herd.available_date<=base]
        for key in ['business_id','farm_id']:
            if scope.get(key):herd=herd[herd[key].astype(str)==scope[key]]
        if scope.get('date_from'):herd=herd[herd.date>=pd.Timestamp(scope['date_from'])]
        if scope.get('date_to'):herd=herd[herd.date<=pd.Timestamp(scope['date_to'])]
        tables['herd_monthly']=herd
    return AnalysisResult(Status.OK,'web_descriptive_analysis',data_id=bundle.data_id,forecast_base_date=str(base.date()),data=tables,policies={'automatic_training':False,'observed_from':str(f.date.min().date()),'observed_to':str(f.date.max().date()),'regression_refit':False,'variance_ddof':1,'herd_availability':'다음 원본월 시작일+1421일 가정; 참고 관측표'})
