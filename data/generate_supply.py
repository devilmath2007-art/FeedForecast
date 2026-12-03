from pathlib import Path
from collections import defaultdict, deque
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'original'; OUT=ROOT/'integrated'; OUT.mkdir(exist_ok=True)
rng=np.random.default_rng(20261126)
orders=pd.read_csv(SRC/'farm_orders.csv'); farms=pd.read_csv(SRC/'farms.csv'); products=pd.read_csv(SRC/'products.csv')
# Fixed farm assignments, integer grams internally for exact accounting.
B=['B001','B002','B003']; P=products.product_id.tolist(); start=pd.Timestamp('2018-01-01'); end=pd.Timestamp('2022-12-31'); dates=pd.date_range(start,end)
fm={f:B[i%3] for i,f in enumerate(farms.farm_id)}
orders['business_id']=orders.farm_id.map(fm); orders['date']=pd.to_datetime(orders.order_date); orders['g']=(orders.order_qty_kg*1000).round().astype('int64'); orders=orders.sort_values(['date','farm_id','product_id']).reset_index(drop=True)
orders['order_id']=[f'O{i+1:06d}' for i in range(len(orders))]
orders['requested_delivery_date']=orders.date+pd.to_timedelta(rng.choice([0,1,2],len(orders),p=[.25,.6,.15]),unit='D')
keys=[(b,p) for b in B for p in P]; groups=orders.groupby('date'); byday={d:list(g.itertuples(index=False)) for d,g in groups}
actual=orders.groupby(['date','business_id','product_id']).g.sum().to_dict()
base={k:max(1,round(sum(actual.get((d,*k),0) for d in dates[:30])/30)) for k in keys}
# Supplier-specific lead times and policy assumptions (not measured).
sup=[]; links=[]; pol=[]; stock={}; lots=defaultdict(deque); hist=defaultdict(lambda:deque(maxlen=28)); backlog=defaultdict(deque); arrivals=defaultdict(list); po=[]; receipts=[]; ships=[]; movements=[]; led=[]; lotrows=[]; om={}; openpo=defaultdict(int); recvtotal=defaultdict(int); shiptotal=defaultdict(int)
for j,p in enumerate(P):
 for a in range(2):
  s=f'S{j*2+a+1:03d}'; lead=[3,2,4][j]+a*2; sup.append([s,f'가상 {products.iloc[j].product_name} 공급업체 {a+1}']); links.append([s,p,lead,1000 if j==0 else 2000])
link={(r[0],r[1]):r[2] for r in links}
def lotadd(b,p,d,q,ref):
 lid=f'L{len(lotrows)+1:07d}'; lotrows.append([lid,b,p,d,ref,q/1000]); lots[b,p].append([lid,q]); movements.append([d,b,p,lid,'INITIAL' if ref=='INITIAL' else 'RECEIPT',ref,q/1000]); return lid
for k in keys:
 b,p=k; q=base[k]*[8,9,7][P.index(p)]; safe=base[k]*[2,2,3][P.index(p)]; stock[k]=q; pol.append([b,p,base[k]/1000,q/1000,safe/1000,[2,2,3][P.index(p)],5]); lotadd(b,p,start,q,'INITIAL')
safety={(r[0],r[1]):round(r[4]*1000) for r in pol}
for d in dates:
 opening=stock.copy(); rec=defaultdict(int); out=defaultdict(int); ordered=defaultdict(int)
 for oid,k,q in arrivals.pop(d,[]):
  rid=f'R{len(receipts)+1:06d}'; b,p=k; lid=lotadd(b,p,d,q,rid); receipts.append([rid,oid,b,p,d,lid,q/1000]); stock[k]+=q; openpo[k]-=q; recvtotal[oid]+=q; rec[k]+=q
 for r in byday.get(d,[]):
  k=(r.business_id,r.product_id); backlog[k].append([r.order_id,r.requested_delivery_date,int(r.g)]); om[r.order_id]=r; ordered[k]+=int(r.g)
 for k in keys:
  b,p=k; due=sorted(backlog[k],key=lambda x:(x[1],x[0])); new=deque()
  for oid,dd,q in due:
   if dd>d or stock[k]==0: new.append([oid,dd,q]); continue
   send=min(q,stock[k]); remain=send
   while remain:
    lid,available=lots[k][0]; used=min(available,remain); sid=f'H{len(ships)+1:07d}'; ships.append([sid,oid,b,om[oid].farm_id,p,d,lid,used/1000]); movements.append([d,b,p,lid,'SHIPMENT',sid,-used/1000]); remain-=used; available-=used
    if available: lots[k][0][1]=available
    else: lots[k].popleft()
   stock[k]-=send; out[k]+=send; shiptotal[oid]+=send
   if q>send: new.append([oid,dd,q-send])
  backlog[k]=new; pending=sum(x[2] for x in new); late=sum(x[2] for x in new if x[1]<=d); hist[k].append(ordered[k]); avg=round((sum(hist[k])+base[k]*max(0,28-len(hist[k])))/28); avg=max(1,avg)
  j=P.index(p); primary=f'S{j*2+1:03d}'; secondary=f'S{j*2+2:03d}'; supplier=secondary if rng.random()<.2 else primary; lead=link[supplier,p]; position=stock[k]+openpo[k]-pending; reorder=avg*lead+safety[k]; target=avg*(lead+5)+safety[k]; purchase=0
  if position<=reorder:
   pack=(1000 if j==0 else 2000)*1000; purchase=max(pack,((target-position+pack-1)//pack)*pack); oid=f'PO{len(po)+1:06d}'; promised=d+pd.Timedelta(days=lead); delay=int(rng.choice([0,1,2,3,5],p=[.78,.10,.06,.04,.02])); split=rng.random()<.12; first=purchase if not split else round(purchase*.65); arr=promised+pd.Timedelta(days=delay); arrivals[arr].append((oid,k,first));
   if first<purchase: arrivals[arr+pd.Timedelta(days=int(rng.integers(1,4)))].append((oid,k,purchase-first))
   po.append([oid,b,supplier,p,d,promised,lead,purchase/1000]); openpo[k]+=purchase
  assert stock[k]==opening[k]+rec[k]-out[k] and stock[k]>=0
  led.append([d,b,p,opening[k]/1000,ordered[k]/1000,rec[k]/1000,out[k]/1000,stock[k]/1000,pending/1000,late/1000,openpo[k]/1000,safety[k]/1000,purchase/1000,avg/1000,reorder/1000,int(stock[k]<safety[k])])
def save(name,rows,cols):
 df=pd.DataFrame(rows,columns=cols); df.to_csv(OUT/(name+'.csv'),index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.3f'); return df
save('businesses',[[b,f'가상 사료 유통업체 {i+1}'] for i,b in enumerate(B)],['business_id','business_name'])
fa=farms.copy(); fa.insert(1,'business_id',fa.farm_id.map(fm)); fa.to_csv(OUT/'farms.csv',index=False,encoding='utf-8-sig'); products.to_csv(OUT/'products.csv',index=False,encoding='utf-8-sig')
save('suppliers',sup,['supplier_id','supplier_name']); save('supplier_products',links,['supplier_id','product_id','lead_time_days','order_multiple_kg']); save('inventory_policy',pol,['business_id','product_id','baseline_daily_demand_kg','initial_stock_kg','safety_stock_kg','safety_days','replenishment_cycle_days'])
po_df=save('purchase_orders', [r+[recvtotal[r[0]]/1000,round(r[-1]-recvtotal[r[0]]/1000,3),'RECEIVED' if round(r[-1]*1000)==recvtotal[r[0]] else 'PARTIAL' if recvtotal[r[0]] else 'OPEN'] for r in po],['purchase_order_id','business_id','supplier_id','product_id','purchase_date','expected_receipt_date','lead_time_days','ordered_kg','received_kg','remaining_kg','status'])
rc=save('receipts',receipts,['receipt_id','purchase_order_id','business_id','product_id','receipt_date','lot_id','receipt_kg']); sh=save('shipments',ships,['shipment_id','order_id','business_id','farm_id','product_id','shipment_date','lot_id','shipment_kg']); lo=save('lots',lotrows,['lot_id','business_id','product_id','received_date','source_ref','initial_quantity_kg']); mv=save('stock_movements',movements,['movement_date','business_id','product_id','lot_id','movement_type','source_ref','quantity_change_kg']); daily=save('daily_inventory',led,['date','business_id','product_id','opening_stock_kg','order_qty_kg','receipt_kg','shipment_kg','closing_stock_kg','unshipped_order_kg','due_unshipped_kg','open_purchase_kg','safety_stock_kg','new_purchase_kg','trailing_daily_demand_kg','reorder_point_kg','below_safety_stock'])
ordf=save('customer_orders',[[r.order_id,r.business_id,r.farm_id,r.product_id,r.date,r.requested_delivery_date,r.g/1000,shiptotal[r.order_id]/1000,(r.g-shiptotal[r.order_id])/1000,'SHIPPED' if r.g==shiptotal[r.order_id] else 'PARTIAL' if shiptotal[r.order_id] else 'OPEN'] for r in orders.itertuples(index=False)],['order_id','business_id','farm_id','product_id','order_date','requested_delivery_date','ordered_kg','shipped_kg','remaining_kg','status'])
# As-of end date, only promised quantities, never expose future realized simulation arrivals.
po_df.loc[po_df.remaining_kg>0,['purchase_order_id','business_id','supplier_id','product_id','expected_receipt_date','remaining_kg']].assign(as_of_date=end.strftime('%Y-%m-%d')).to_csv(OUT/'expected_receipts.csv',index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.3f')
ordf.loc[ordf.remaining_kg>0,['order_id','business_id','farm_id','product_id','requested_delivery_date','remaining_kg']].assign(as_of_date=end.strftime('%Y-%m-%d')).to_csv(OUT/'expected_shipments.csv',index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.3f')
daily[daily.date==end].to_csv(OUT/'current_inventory.csv',index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.3f')
daily[['date','business_id','product_id','order_qty_kg','shipment_kg']].to_csv(OUT/'daily_demand.csv',index=False,encoding='utf-8-sig',date_format='%Y-%m-%d',float_format='%.3f')
# Independent reconciliation using recorded tables, integer grams.
def grams(s): return (s*1000).round().astype('int64')
assert len(daily)==len(dates)*9
assert (grams(daily.opening_stock_kg)+grams(daily.receipt_kg)-grams(daily.shipment_kg)==grams(daily.closing_stock_kg)).all()
assert (daily.closing_stock_kg>=0).all()
assert (grams(ordf.shipped_kg)<=grams(ordf.ordered_kg)).all()
assert (grams(po_df.received_kg)<=grams(po_df.ordered_kg)).all()
assert grams(ordf.ordered_kg).sum()==orders.g.sum()==grams(daily.order_qty_kg).sum()
assert grams(sh.shipment_kg).sum()==grams(daily.shipment_kg).sum()==grams(ordf.shipped_kg).sum()
assert grams(rc.receipt_kg).sum()==grams(daily.receipt_kg).sum()==grams(po_df.received_kg).sum()
assert (mv.assign(g=grams(mv.quantity_change_kg)).groupby('lot_id').g.sum()>=0).all()
assert grams(mv.quantity_change_kg).sum()==grams(daily[daily.date==end].closing_stock_kg).sum()
assert (daily.groupby(['business_id','product_id']).apply(lambda x: (grams(x.opening_stock_kg.iloc[1:]).to_numpy()==grams(x.closing_stock_kg.iloc[:-1]).to_numpy()).all())).all()
report={'검증':'수량 정합성 검증 통과','농가 주문 건수':len(ordf),'발주 건수':len(po_df),'입고 건수':len(rc),'출고 LOT 상세 건수':len(sh),'일별 재고 행':len(daily),'안전재고 미달 행':int(daily.below_safety_stock.sum()),'재고 0 행':int((daily.closing_stock_kg==0).sum()),'미출고 주문 잔량 kg':round(ordf.remaining_kg.sum(),3),'미입고 발주 잔량 kg':round(po_df.remaining_kg.sum(),3),'기말 미출고 주문 건수':int((ordf.remaining_kg>0).sum()),'기말 미입고 발주 건수':int((po_df.remaining_kg>0).sum())}
(OUT/'validation.txt').write_text('\n'.join(f'{k}: {v}' for k,v in report.items()),encoding='utf-8'); print(report)
# Further checks at individual transaction and business/product/day level.
assert (ordf.set_index('order_id').shipped_kg.mul(1000).round().astype('int64') == sh.assign(g=grams(sh.shipment_kg)).groupby('order_id').g.sum().reindex(ordf.order_id,fill_value=0)).all()
assert (po_df.set_index('purchase_order_id').received_kg.mul(1000).round().astype('int64') == rc.assign(g=grams(rc.receipt_kg)).groupby('purchase_order_id').g.sum().reindex(po_df.purchase_order_id,fill_value=0)).all()
orig=pd.read_csv(SRC/'daily_orders_long.csv'); orig['date']=pd.to_datetime(orig.date)
a=daily.assign(g=grams(daily.order_qty_kg)).groupby(['date','product_id']).g.sum(); b=orig.assign(g=grams(orig.order_qty_kg)).set_index(['date','product_id']).g.sort_index(); assert a.equals(b)
for f,datecol in [('expected_receipts','expected_receipt_date'),('expected_shipments','requested_delivery_date')]:
 df=pd.read_csv(OUT/(f+'.csv')); df['overdue_at_snapshot']=(pd.to_datetime(df[datecol])<=end).astype(int); df.to_csv(OUT/(f+'.csv'),index=False,encoding='utf-8-sig',float_format='%.3f')
# Monthly aggregates are derived, not independent dummy numbers.
m=daily.copy(); m['month']=m.date.dt.strftime('%Y-%m'); m.groupby(['month','business_id','product_id'],as_index=False)[['order_qty_kg','receipt_kg','shipment_kg','new_purchase_kg']].sum().to_csv(OUT/'monthly_transactions.csv',index=False,encoding='utf-8-sig',float_format='%.3f')
with (OUT/'validation.txt').open('a',encoding='utf-8') as f: f.write('\n개별 주문별 출고 합계, 개별 발주별 입고 합계 및 원본 일별 상품 주문량 대조: 통과\n')

