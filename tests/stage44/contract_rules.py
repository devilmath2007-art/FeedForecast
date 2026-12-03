"""44단계 규격 검증 도구. 운영 adapter/API/DB 연결이 아니며 원본 스키마를 고치지 않는다."""
import copy,re
from datetime import date,datetime
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP

def decimal_value(value):
    if isinstance(value,bool):raise ValueError('수치에 boolean 사용 불가')
    try:q=Decimal(str(value))
    except InvalidOperation as exc:raise ValueError('수치 형식 오류') from exc
    if not q.is_finite():raise ValueError('입력 NaN/Infinity 불가')
    return q

def number(value,precision,scale=0,*,round_output=False):
    q=decimal_value(value);unit=Decimal(1).scaleb(-scale);converted=q.quantize(unit,rounding=ROUND_HALF_UP)
    if not round_output and converted!=q:raise ValueError('입력 scale 초과: 임의 반올림하지 않음')
    if abs(converted)>=Decimal(10)**(precision-scale):raise ValueError('NUMBER 정밀도 범위 초과')
    return converted

def identifier(value):
    q=number(value,19)
    if q<=0:raise ValueError('식별자는 양수')
    return int(q)

def parse_design(text):
    """HWP의 명시 컬럼/공통 컬럼을 독립 재해석한다. RUNNING의 NN은 토큰 NN이 아니다."""
    tables={};table=None
    shared={'is_active':dict(type='CHAR(1)',nn=True,default='Y'),'created_at':dict(type='TIMESTAMP(6)',nn=True,default='LOCALTIMESTAMP'),'updated_at':dict(type='TIMESTAMP(6)',nn=False)}
    for line_no,line in enumerate(text.splitlines(),1):
        m=re.match(r'TABLE \d+\. ([a-z_]+)',line)
        if m:table=m[1];tables[table]={'columns':{},'unique':[]};continue
        if line.startswith('5. 테이블'):table=None
        if table is None:continue
        m=re.match(r'([a-z_]+): (NUMBER(?:\(\d+(?:,\d+)?\))?|VARCHAR2\(\d+ CHAR\)|CHAR\(\d+\)|TIMESTAMP\(\d+\)|DATE)(.*)',line)
        if m:
            col,typ,tail=m.groups();pk=bool(re.search(r'\bPK\b',tail));r=dict(type=typ,nn=pk or bool(re.search(r'\bNN\b',tail)),design_line=line_no)
            if pk:r['pk']=True
            fk=re.search(r'FK → ([a-z_]+)',tail)
            if fk:r['fk']=fk[1]
            if re.search(r'\bUK\b',tail):r['unique']=True
            default=re.search(r"DEFAULT ('[^']+'|\d+)",tail)
            if default:r['default']=default[1].strip("'")
            tables[table]['columns'][col]=r
        elif line in ['is_active, created_at, updated_at','created_at, updated_at','created_at']:
            for col in line.split(', '):tables[table]['columns'][col]={**shared[col],'design_line':line_no}
        for uk in re.findall(r'UK\(([^)]+)\)',line):tables[table]['unique'].append([c.strip() for c in uk.split(',')])
    return tables

POSITIVE={'products':['package_weight_kg'],'purchase_order_items':['ordered_qty_kg'],'order_items':['ordered_qty_kg'],'receipt_items':['received_qty_kg'],'shipment_items':['shipped_qty_kg'],'forecast_configs':['horizon_days'],'forecast_runs':['applied_horizon_days']}
NONNEGATIVE={'products':['safety_stock_kg'],'farms':['delivery_lead_days'],'supplier_products':['lead_time_days'],'farm_daily_consumptions':['consumed_kg'],'farm_feed_profiles':['reported_stock_kg'],'forecast_results':['predicted_demand_kg'],'forecast_runs':['evaluation_mae_kg','evaluation_rmse_kg']}
ENUMS={('orders','order_status'):['DRAFT','CONFIRMED','CANCELLED'],('purchase_orders','purchase_order_status'):['DRAFT','CONFIRMED','CANCELLED'],('receipts','receipt_status'):['DRAFT','CONFIRMED','CANCELLED'],('shipments','shipment_status'):['DRAFT','CONFIRMED','CANCELLED'],('orders','data_source'):['ACTUAL','SIMULATED'],('farm_daily_consumptions','data_source'):['REPORTED','SIMULATED'],('farm_feed_profiles','data_source'):['REPORTED','SIMULATED'],('products','supply_status'):['AVAILABLE','BLOCKED'],('lots','quality_status'):['AVAILABLE','BLOCKED'],('forecast_configs','model_code'):['BASELINE','RANDOM_FOREST','LSTM'],('forecast_runs','run_status'):['RUNNING','SUCCEEDED','FAILED'],('forecast_runs','training_data_source'):['ACTUAL','SIMULATED','MIXED']}

def validate_tables(frames,spec,*,allow_csv_default_blanks=True):
    """설계/자료형/FK 기본 계약을 검증한다. Oracle CHECK·트랜잭션을 실행한 것이 아니다."""
    import pandas as pd
    for table,d in frames.items():
        if table not in spec:raise ValueError('알 수 없는 테이블')
        if list(d)!=list(spec[table]['columns']):raise ValueError('컬럼/순서 불일치 '+table)
        for col,r in spec[table]['columns'].items():
            s=d[col];notnull=s.notna()&s.ne('');values=s[notnull];typ=r['type']
            if r['nn'] and not (allow_csv_default_blanks and 'default' in r) and not notnull.all():raise ValueError('필수 NULL '+table+'.'+col)
            if r.get('pk') and (not notnull.all() or s.duplicated().any()):raise ValueError('PK 오류')
            if r.get('unique') and values.duplicated().any():raise ValueError('UK 오류')
            if typ.startswith('NUMBER'):
                match=re.fullmatch(r'NUMBER\((\d+)(?:,(\d+))?\)',typ);p=int(match[1]);scale=int(match[2] or 0)
                for value in values:
                    q=number(value,p,scale)
                    if col in POSITIVE.get(table,[]) and q<=0:raise ValueError('양수 제약')
                    if col in NONNEGATIVE.get(table,[]) and q<0:raise ValueError('비음수 제약')
                    if table=='stock_movements' and col=='quantity_delta_kg' and q==0:raise ValueError('원장0금지')
            elif typ.startswith(('VARCHAR2','CHAR')):
                length=int(re.search(r'\((\d+)',typ)[1])
                if any(not isinstance(x,str) or len(x)>length for x in values):raise ValueError('문자열 자료형/길이 '+table+'.'+col+' dtype='+str(s.dtype))
                if col=='is_active' and not values.isin(['Y','N']).all():raise ValueError('Y/N 오류')
            else:
                for value in values:
                    ts=pd.Timestamp(value)
                    if typ=='DATE' and ts!=ts.normalize():raise ValueError('업무 DATE 자정 위반')
                    if ts.tzinfo is not None:raise ValueError('TIMESTAMP 무시간대 규약: 사전 시간대 변환 필요')
            if (table,col) in ENUMS and not values.isin(ENUMS[table,col]).all():raise ValueError('허용 상태/출처 아님')
        for uk in spec[table].get('unique',[]):
            if d.duplicated(uk).any():raise ValueError('복합 UK 오류')
    for table,d in frames.items():
        for col,r in spec[table]['columns'].items():
            if r.get('fk'):
                parent=r['fk'];pk=next(c for c,v in spec[parent]['columns'].items() if v.get('pk'))
                if not d[col].dropna().isin(frames[parent][pk]).all():raise ValueError('FK 불일치')
    p=frames['products'].set_index('product_id');farms=frames['farms'].set_index('farm_id');orders=frames['orders'].set_index('order_id')
    oi=frames['order_items'];cons=frames['farm_daily_consumptions']
    if not oi.order_id.map(orders.farm_id).map(farms.business_id).eq(oi.product_id.map(p.business_id)).all():raise ValueError('주문 사업자 불일치')
    if not cons.farm_id.map(farms.business_id).eq(cons.product_id.map(p.business_id)).all():raise ValueError('소비 사업자 불일치')
    for table,state,time in [('orders','order_status','ordered_at'),('purchase_orders','purchase_order_status','ordered_at'),('receipts','receipt_status','received_at'),('shipments','shipment_status','shipped_at')]:
        if frames[table].loc[frames[table][state]=='CONFIRMED',time].isna().any():raise ValueError('확정 업무 시각 누락')
    return True

def assert_no_machine_paths(value):
    if isinstance(value,dict):
        for k,v in value.items():
            if k in ['password_hash','login_id','account_id']:raise ValueError('인증 자료 제외')
            assert_no_machine_paths(v)
    elif isinstance(value,list):
        for x in value:assert_no_machine_paths(x)
    elif isinstance(value,str) and (re.match(r'^[A-Za-z]:[\\/]',value) or value.startswith('\\\\')):raise ValueError('실행 예시에 컴퓨터 절대경로 금지')

def storage_groups(product,configs,metadata,run_header,started_at,completed_at):
    """기존 계산값의 DB 정밀도 예시만 구성. DB키를 만들거나 INSERT하지 않는다."""
    import pandas as pd
    if not metadata.get('is_simulated'):raise ValueError('이 예시는 현재 SIMULATED 모델만 검증합니다. 다른 학습 출처 매핑은 별도 검토가 필요합니다.')
    selected=configs[(configs.model_code=='RANDOM_FOREST')&(configs.is_active=='Y')&(configs.horizon_days==7)]
    groups=[];rounding=[]
    for (business,pid),data in product.groupby(['business_id','product_id']):
        match=selected[selected.product_id==pid]
        if len(match)!=1:raise ValueError('상품별 RF config가 정확히 하나여야 함')
        base=pd.Timestamp(run_header['forecast_base_date']);days=pd.date_range(base+pd.Timedelta(days=1),periods=7)
        if data.forecast_date.duplicated().any() or set(pd.to_datetime(data.forecast_date))!=set(days):raise ValueError('상품7일 날짜 누락/중복')
        if not pd.Timestamp(metadata['training_from'])<=pd.Timestamp(metadata['training_to'])<base:raise ValueError('strict 학습 날짜 위반')
        version=metadata['model_name']+'@'+metadata['version']
        if len(version)>100:raise ValueError('applied_model_version 길이초과')
        rows=[]
        for x in data.sort_values('forecast_date').itertuples():
            if decimal_value(x.predicted_kg)<0:raise ValueError('음수 예측량')
            q=number(x.predicted_kg,12,2,round_output=True);day=str(pd.Timestamp(x.forecast_date).date())
            rows.append({'forecast_date':day,'predicted_demand_kg':format(q,'.2f')})
            rounding.append(dict(business_id=int(business),product_id=int(pid),forecast_date=day,raw_predicted_kg=str(x.predicted_kg),storage_predicted_demand_kg=format(q,'.2f'),difference_kg=str(q-decimal_value(x.predicted_kg))))
        parent=dict(config_id=str(identifier(match.config_id.iloc[0])),forecast_base_date=str(base.date()),applied_model_version=version,applied_horizon_days=7,training_from=metadata['training_from'],training_to=metadata['training_to'],evaluation_from=None,evaluation_to=None,training_data_source='SIMULATED',run_status='SUCCEEDED',evaluation_mae_kg=None,evaluation_rmse_kg=None,started_at=started_at,completed_at=completed_at,error_message=None)
        groups.append(dict(correlation={'business_id':str(int(business)),'product_id':str(int(pid))},forecast_runs_fields=parent,identity_binding={'run_id':'Oracle 생성 PK를 외부 시스템이 받아 이 그룹의7개 결과에 바인딩','forecast_id':'Oracle IDENTITY 생성; 예시에서 임의 부여하지 않음'},forecast_results_fields_without_run_id=rows))
    return groups,rounding
