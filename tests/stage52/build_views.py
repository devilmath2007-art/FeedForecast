"""기존 CSV/로그의 웹 조회용 기술통계만 별도 작성한다. 연구 실행기/fit 호출 없음."""
from pathlib import Path
import csv,hashlib,json,re
import pandas as pd
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/web_stage_52';VIEWS=OUT/'views';SOURCES={};OUTPUTS=[]
def read(relative,columns=None):
    p=ROOT/relative;SOURCES[relative]=hashlib.sha256(p.read_bytes()).hexdigest()
    return pd.read_csv(p,dtype=str,usecols=columns,keep_default_na=False,encoding='utf-8-sig')
def save(name,d):
    VIEWS.mkdir(exist_ok=True);path=VIEWS/(name+'.csv');d.to_csv(path,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d');OUTPUTS.append(dict(id=name,path=str(path.relative_to(ROOT)).replace('\\','/'),rows=len(d),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
def main():
    p=read('data/oracle_v4/products.csv');farms=read('data/oracle_v4/farms.csv');daily=read('data/processed_v4/daily_demand_v4.csv')
    daily['date']=pd.to_datetime(daily.date);daily['demand_kg']=pd.to_numeric(daily.demand_kg);daily=daily.sort_values(['business_id','product_id','date'])
    assert not daily.duplicated(['business_id','product_id','date']).any()
    labels=['business_id','product_id','product_code','product_name','feeding_stage']
    def named(d):return d.merge(p[labels],on=['business_id','product_id'],validate='many_to_one')
    for name,freq in [('monthly','MS'),('yearly','YS')]:
        d=daily.groupby(['business_id','product_id',pd.Grouper(key='date',freq=freq)],as_index=False).agg(demand_kg=('demand_kg','sum'),observed_days=('date','count'))
        save(name,named(d))
    group=daily.groupby(['business_id','product_id'],sort=False)
    stats=group.demand_kg.agg(days='count',total_kg='sum',mean_kg='mean',variance_kg2='var',std_kg='std',min_kg='min',max_kg='max',median_kg='median').reset_index()
    stats['cv_percent']=(stats.std_kg/stats.mean_kg.where(stats.mean_kg.ne(0)))*100
    stats['zero_days']=group.demand_kg.apply(lambda x:int(x.eq(0).sum())).to_numpy()
    stats['zero_rate_percent']=stats.zero_days/stats.days*100;save('statistics',named(stats))
    ma=daily.copy()
    for n in [7,14,30]:ma[f'ma{n}_kg']=group.demand_kg.transform(lambda s:s.rolling(n,min_periods=n).mean())
    save('moving_average',named(ma))
    correlations=[]
    for business,d in daily.groupby('business_id'):
        wide=d.pivot(index='date',columns='product_id',values='demand_kg');corr=wide.corr()
        for x in wide:
            for y in wide:
                if x!=y:correlations.append(dict(business_id=business,product_id=x,other_product_id=y,pearson_r=corr.loc[x,y],sample_count=len(wide[[x,y]].dropna())))
    save('product_correlation',named(pd.DataFrame(correlations)))
    weekday=daily.assign(weekday=daily.date.dt.day_of_week)
    weekdays=weekday.groupby(['business_id','product_id','weekday'],as_index=False).agg(demand_kg=('demand_kg','sum'),calendar_days=('date','count'))
    weekdays['daily_mean_kg']=weekdays.demand_kg/weekdays.calendar_days;weekdays['weekday_name']=weekdays.weekday.map(dict(enumerate(['월','화','수','목','금','토','일'])));save('weekday',named(weekdays))
    orders=read('data/oracle_v4/orders.csv',['order_id','farm_id','ordered_at','order_status','data_source']);items=read('data/oracle_v4/order_items.csv',['order_id','product_id','ordered_qty_kg'])
    selected=orders[(orders.order_status=='CONFIRMED')&(orders.data_source=='SIMULATED')]
    events=selected.merge(items,on='order_id',validate='one_to_many');events['date']=pd.to_datetime(events.ordered_at).dt.normalize();events['ordered_qty_kg']=pd.to_numeric(events.ordered_qty_kg)
    assert events.ordered_qty_kg.gt(0).all()
    events=events.groupby(['farm_id','product_id','date'],as_index=False).ordered_qty_kg.sum().sort_values(['farm_id','product_id','date'])
    events['interval_days']=events.groupby(['farm_id','product_id']).date.diff().dt.days
    fs=events.groupby(['farm_id','product_id'],as_index=False).agg(order_days=('date','count'),interval_mean=('interval_days','mean'),interval_median=('interval_days','median'),interval_std=('interval_days','std'),interval_min=('interval_days','min'),interval_max=('interval_days','max'),qty_mean_kg=('ordered_qty_kg','mean'),order_total_kg=('ordered_qty_kg','sum'))
    fs=fs.merge(farms[['farm_id','business_id','farm_name']],on='farm_id',validate='many_to_one');fs=named(fs)
    start=daily.date.min();end=daily.date.max();days=int((end-start).days)+1;fs['daily_order_mean_kg']=fs.order_total_kg/days
    # 소비 자료는 필요한5열만 청크 집계하며 원본을 수정하지 않는다.
    consumption=ROOT/'data/oracle_v4/farm_daily_consumptions.csv';SOURCES[str(consumption.relative_to(ROOT)).replace('\\','/')]=hashlib.sha256(consumption.read_bytes()).hexdigest();parts=[]
    for chunk in pd.read_csv(consumption,dtype={'farm_id':str,'product_id':str},usecols=['farm_id','product_id','usage_date','consumed_kg','data_source'],chunksize=50000):
        d=chunk[(chunk.data_source=='SIMULATED')&pd.to_datetime(chunk.usage_date).between(start,end)]
        parts.append(d.groupby(['farm_id','product_id'],as_index=False).agg(consumption_total_kg=('consumed_kg','sum'),consumption_days=('usage_date','count')))
    consumption_stats=pd.concat(parts).groupby(['farm_id','product_id'],as_index=False)[['consumption_total_kg','consumption_days']].sum()
    fs=fs.merge(consumption_stats,on=['farm_id','product_id'],validate='one_to_one');fs['daily_consumption_mean_kg']=fs.consumption_total_kg/fs.consumption_days.where(fs.consumption_days.gt(0));fs['complete_consumption_days']=fs.consumption_days.eq(days)
    fs['difference_kg']=fs.order_total_kg-fs.consumption_total_kg;fs['difference_rate_percent']=fs.difference_kg/fs.consumption_total_kg.where(fs.consumption_total_kg.ne(0))*100;fs['expected_order_qty_kg']=fs.daily_consumption_mean_kg*fs.interval_mean;fs['order_error_kg']=fs.qty_mean_kg-fs.expected_order_qty_kg
    herd=read('data/original/farm_monthly_herd.csv');herd=herd.rename(columns={'farm_id':'source_farm_code','month':'source_month'})
    mapping=farms[['farm_id','business_id','farm_name']].copy();mapping['source_farm_code']=mapping.farm_name.str.extract(r'(F\d+)$');assert mapping.source_farm_code.notna().all() and mapping.source_farm_code.is_unique
    herd=herd.merge(mapping,on='source_farm_code',validate='many_to_one')
    for c in ['head_count','growing','early_fattening','late_fattening']:herd[c]=pd.to_numeric(herd[c])
    assert (herd.head_count==herd[['growing','early_fattening','late_fattening']].sum(axis=1)).all()
    source_month=pd.to_datetime(herd.source_month+'-01');herd['date']=source_month+pd.Timedelta(days=1421);herd['available_date']=source_month+pd.offsets.MonthBegin(1)+pd.Timedelta(days=1421)
    save('herd_monthly',herd)
    hs=herd.groupby(['farm_id','business_id','farm_name','source_farm_code'],as_index=False).agg(head_mean=('head_count','mean'),growing_mean=('growing','mean'),early_mean=('early_fattening','mean'),late_mean=('late_fattening','mean'))
    save('herd_mean',hs)
    fs=fs.merge(hs[['farm_id','source_farm_code','head_mean','growing_mean','early_mean','late_mean']],on='farm_id',validate='many_to_one')
    for col in ['head','growing','early','late']:fs[col+'_interval']=fs[col+'_mean']*fs.interval_mean
    fs['qty_per_head_day_kg']=fs.qty_mean_kg/fs.head_interval.where(fs.head_interval.gt(0));save('farm_statistics',fs)
    logpath=ROOT/'data/processed_v4/logs/09_herd_order_relationship.txt';SOURCES[str(logpath.relative_to(ROOT)).replace('\\','/')]=hashlib.sha256(logpath.read_bytes()).hexdigest()
    parsed=[];current_name=None;record=None
    for line in logpath.read_text(encoding='utf-8').splitlines():
        title=re.fullmatch(r'\[(.+)\]',line.strip())
        if title:current_name=title[1]
        score=re.fullmatch(r'모델 ([ABCD]): R2 = (-?[\d.]+)',line.strip())
        if score and current_name:record=dict(product_name=current_name,model=score[1],r2=score[2],slope=None,intercept=None,growing_coefficient=None,early_coefficient=None,late_coefficient=None,precision_note='기존 로그의 소수4자리 표시값; 재학습하지 않음');parsed.append(record)
        if record:
            for label,col in [('기울기','slope'),('절편','intercept'),('육성기 계수','growing_coefficient'),('비육 전기 계수','early_coefficient'),('비육 후기 계수','late_coefficient')]:
                m=re.fullmatch(label+r': (-?[\d.]+)',line.strip())
                if m:record[col]=m[1]
    assert len(parsed)==36;save('regression_saved',pd.DataFrame(parsed))
    # Scope totals must match without model fitting or full historical prediction replay.
    assert abs(events.ordered_qty_kg.sum()-daily.demand_kg.sum())<1e-6
    lineage=dict(source_files=SOURCES,outputs=OUTPUTS,data_version='V4',status='PASS',research_main_executed=False,model_fit=False,purpose='월/연/분산/MA14 등 기존 미저장 항목의 조회용 기술통계. 원본·연구 결과 보존.',source_from=str(start.date()),source_to=str(end.date()),farm_product_combinations=len(fs),source_shift_days=1421)
    (OUT/'view_lineage_52.json').write_text(json.dumps(lineage,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(views=len(OUTPUTS),rows={x['id']:x['rows'] for x in OUTPUTS},fit=False),ensure_ascii=False))
if __name__=='__main__':main()
