from pathlib import Path
import csv, calendar, datetime as dt, collections, math
import numpy as np
P=Path(__file__).resolve().parent
# Input CSVs must be placed alongside this script or in its parent directory.
def locate(name):
    return next(p for p in (P/name,P.parent/name) if p.exists())
def read(path):
    for enc in ('utf-8-sig','cp949'):
        try:
            with path.open(encoding=enc,newline='') as f:return list(csv.reader(f))
        except UnicodeError: pass
    raise ValueError(path)
def write(name, header, rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
raw=read(locate('농림축산식품부_배합사료 생산실적(월별)_20201231(1).csv'))
beef=next(r for r in raw if r[0]=='고기소')
prod={dt.date.fromisoformat(k):float(v.replace(',','')) for k,v in zip(raw[0][1:],beef[1:])}
source=read(locate('hanwoo_feed_daily_dummy_2025-2026.csv'))
cols=['rice_straw_kg','concentrate_feed_kg','corn_silage_kg_as_fed']; stages=['육성기','비육 전기','비육 후기']; names=['볏짚','배합사료','옥수수 사일리지']; ids=['P001','P002','P003']
idx={k:i for i,k in enumerate(source[0])}
profiles={s:np.array([[float(r[idx[c]]) for c in cols] for r in source[1:] if r[idx['growth_stage']]==s]) for s in stages}
means=np.array([profiles[s].mean(axis=0) for s in stages])
months=[dt.date(y,m,1) for y in range(2018,2023) for m in range(1,13)]
rate={m:prod[m]/calendar.monthrange(m.year,m.month)[1] for m in months}; baseline=np.mean(list(rate.values())); factor={m:math.sqrt(rate[m]/baseline) for m in months}
write('source_monthly_index.csv',['month','national_beef_feed_production_source_units','days','production_per_day_source_units','relative_index','applied_concentrate_multiplier'],[(m.strftime('%Y-%m'),int(prod[m]),calendar.monthrange(m.year,m.month)[1],round(rate[m],4),round(rate[m]/baseline,6),round(factor[m],6)) for m in months])
write('stage_profiles.csv',['growth_stage','source_rows','rice_straw_kg_head_day','concentrate_kg_head_day','corn_silage_as_fed_kg_head_day'],[(s,len(profiles[s]),*means[i].round(4)) for i,s in enumerate(stages)])
rng=np.random.default_rng(20261125)
farms=[]
for i in range(30):
    heads=int(rng.integers(20,101)); mix=rng.dirichlet([10,10,10]); cycles=rng.integers([7,4,3],[15,10,8]); phase=[int(rng.integers(c)) for c in cycles]; farms.append((f'F{i+1:03}',heads,mix,cycles,phase))
write('farms.csv',['farm_id','base_head_count','straw_order_cycle_days','concentrate_order_cycle_days','silage_order_cycle_days','data_type'],[(f,h,*c,'synthetic') for f,h,_,c,_ in farms])
write('products.csv',['product_id','product_name','unit'],zip(ids,names,['kg']*3))
# Quantity stored as integer grams for exact aggregation.
daily=collections.defaultdict(lambda:np.zeros(3,dtype=np.int64)); monthly=collections.defaultdict(lambda:np.zeros(3,dtype=np.int64)); orderdaily=collections.defaultdict(lambda:np.zeros(3,dtype=np.int64)); orders=[]; detail=[]; herd=[]
for f,base,mix,cycles,phase in farms:
    accum=np.zeros(3,dtype=np.int64); daynum=0; h=base; current_mix=mix.copy()
    for m in months:
        h=int(np.clip(h+rng.integers(-3,4),20,100)); current_mix=.85*current_mix+.15*rng.dirichlet(30*mix+1); counts=rng.multinomial(h,current_mix); herd.append((m.strftime('%Y-%m'),f,h,*counts))
        for d in range(1,calendar.monthrange(m.year,m.month)[1]+1):
            date=dt.date(m.year,m.month,d); q=np.zeros(3)
            for i,s in enumerate(stages):
                if counts[i]:q+=profiles[s][rng.integers(len(profiles[s]),size=counts[i])].sum(axis=0)
            q[1]*=factor[m]
            # Small farm/day variability, not measured seasonality.
            q*=np.clip(rng.normal(1,.035,3),.88,1.12)
            grams=np.rint(q*1000).astype(np.int64); daily[date]+=grams; monthly[m]+=grams; accum+=grams
            for j in range(3):
                detail.append((date.isoformat(),f,ids[j],round(grams[j]/1000,3),'synthetic'))
                if (daynum+phase[j])%cycles[j]==0:
                    # Replenish accumulated consumption; no future consumption is used.
                    amount=accum[j]; accum[j]=0; orderdaily[date][j]+=amount
                    orders.append((date.isoformat(),f,ids[j],round(amount/1000,3),'synthetic'))
            daynum+=1
    # End-of-window consumption may be replenished after the simulation ends.
write('farm_daily_consumption.csv',['date','farm_id','product_id','consumption_kg','data_type'],detail)
write('farm_monthly_herd.csv',['month','farm_id','head_count','growing','early_fattening','late_fattening'],herd)
write('farm_orders.csv',['order_date','farm_id','product_id','order_qty_kg','data_type'],sorted(orders))
wide=['rice_straw_kg','concentrate_feed_kg','corn_silage_kg_as_fed']
def wide_rows(d,month=False):
    return [(k.strftime('%Y-%m') if month else k.isoformat(),*[round(int(x)/1000,3) for x in v],round(int(v.sum())/1000,3),'synthetic') for k,v in sorted(d.items())]
write('daily_consumption.csv',['date',*wide,'total_kg','data_type'],wide_rows(daily))
write('monthly_consumption.csv',['month',*wide,'total_kg','data_type'],wide_rows(monthly,True))
write('daily_orders.csv',['date',*wide,'total_kg','data_type'],wide_rows({k:orderdaily[k] for k in daily}))
write('daily_orders_long.csv',['date','product_id','order_qty_kg','data_type'],[(k.isoformat(),ids[j],round(orderdaily[k][j]/1000,3),'synthetic') for k in sorted(daily) for j in range(3)])
assert len(daily)==1826 and len(detail)==164340 and len(monthly)==60
assert len({(r[0],r[1],r[2]) for r in detail})==len(detail)
assert np.array_equal(sum(daily.values()),sum(monthly.values()))
assert all(np.all(v>=0) for v in daily.values())
assert all(np.all(orderdaily[k]>=0) for k in daily)
print('rows',len(detail),len(orders),'heads',sum(f[1] for f in farms),'monthly sample',wide_rows(monthly,True)[:3]);print('annual totals',[(y,[round(x/1000,1) for x in sum(v for k,v in monthly.items() if k.year==y)]) for y in range(2018,2023)])
