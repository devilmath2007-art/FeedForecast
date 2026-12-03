"""등록된 저장 결과만 읽는 웹 조회 경계. 분석/모델 모듈을 호출하지 않는다."""
import csv,json,io,re,threading,time
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal,InvalidOperation
from pathlib import Path,PureWindowsPath

class WebDataError(Exception):
    def __init__(self,message,status=503,code=None):super().__init__(message);self.status=status;self.code=code

class WebResultStore:
    MAX_BYTES=20*1024*1024
    MAX_MATCHES=50000
    def __init__(self,root):self.root=Path(root).resolve();self._cache={};self._lock=threading.RLock()
    def local(self,relative):
        if not isinstance(relative,str) or '\\' in relative or PureWindowsPath(relative).drive or Path(relative).is_absolute() or '..' in Path(relative).parts:
            raise WebDataError('등록 자료의 상대경로가 올바르지 않습니다.',400)
        path=(self.root/relative).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():raise WebDataError('등록된 저장 자료가 없거나 프로젝트 범위를 벗어났습니다.')
        return path
    def json(self,relative):
        path=self.local(relative)
        if path.stat().st_size>2*1024*1024:raise WebDataError('설정 자료 크기 제한을 초과했습니다.')
        try:return json.loads(path.read_text(encoding='utf-8'),parse_float=Decimal)
        except (ValueError,UnicodeError):raise WebDataError('저장 설정 자료를 읽을 수 없습니다.') from None
    def registry(self):return self.json('web/catalog/datasets.json')
    def resolve(self,item):
        relative=item['path']
        for token,pointer,base in [('{forecast_run}','data/processed_v4/date_rule_39_1/latest_forecast_39_1.json','data/processed_v4/date_rule_39_1/runs'),('{inventory_run}','data/processed_v4/inventory_stage_40/latest_run_v4.json','data/processed_v4/inventory_stage_40/runs')]:
            if token in relative:
                info=self.json(pointer);version=info.get('version',info.get('model_version'));day=info['forecast_base_date'];run=PureWindowsPath(info.get('archive_directory',info.get('folder',''))).name
                if not all(isinstance(v,str) and re.fullmatch(r'[A-Za-z0-9_-]+',v) for v in [version,day,run]):raise WebDataError('저장 실행 식별자가 올바르지 않습니다.')
                relative=relative.replace(token,f'{base}/{version}/{day}/{run}')
        return self.local(relative)
    def registered(self,identifier,kind):
        if kind=='csv' and identifier.startswith('job_') and hasattr(self,'job_lookup'):
            return self.job_lookup(identifier)
        for item in self.registry():
            if item['id']==identifier and item['kind']==kind:return item
        raise WebDataError('등록되지 않은 자료입니다.',404)
    def csv(self,identifier):
        item=self.registered(identifier,'csv');path=self.resolve(item);stat=path.stat()
        if stat.st_size>self.MAX_BYTES:raise WebDataError('이 자료는 크기 제한을 넘습니다. 대용량 전용 조회 연결이 필요합니다.',413)
        key=(str(path),stat.st_mtime_ns,stat.st_size)
        with self._lock:
            if identifier not in self._cache or self._cache[identifier][0]!=key:
                try:
                    with path.open(encoding='utf-8-sig',newline='') as f:
                        reader=csv.DictReader(f);columns=reader.fieldnames
                        if not columns:raise WebDataError('등록 자료에 컬럼 헤더가 없습니다.')
                        data=[]
                        for row in reader:
                            if len(data)>=self.MAX_MATCHES:raise WebDataError('등록 자료의 행 수가 조회 제한을 넘습니다.',413)
                            if None in row:raise WebDataError('등록 CSV 행의 컬럼 수가 올바르지 않습니다.')
                            data.append({c:None if row[c]=='' else row[c] for c in columns})
                except (UnicodeError,csv.Error):raise WebDataError('저장 CSV를 읽을 수 없습니다.') from None
                self._cache[identifier]=(key,columns,data)
            _,columns,data=self._cache[identifier]
        return item,columns,data
    def table(self,identifier,*,business_id=None,product_id=None,farm_id=None,date_from=None,date_to=None,q='',sort=None,direction='asc',page=1,page_size=20,all_rows=False,scenario=None,model=None,origin_date=None,scope=None,version='V4',other_product_id=None):
        descriptor=self.registered(identifier,'csv')
        if descriptor.get('period_view'):
            if any([scenario,model,origin_date,scope]):raise WebDataError('기간 기술통계에 모델/시나리오/평가 원점 필터를 적용하지 않습니다.',400)
            from .web_period import table
            return table(self,descriptor,business_id=business_id,product_id=product_id,farm_id=farm_id,date_from=date_from,date_to=date_to,q=q,sort=sort,direction=direction,page=page,page_size=page_size,all_rows=all_rows,version=version,other_product_id=other_product_id)
        if version!='V4' or other_product_id:raise WebDataError('이 저장 표의 버전/비교 상품 조건은 지원하지 않습니다.',400)
        if descriptor.get('research55'):
            from .web_research import table
            return table(self,descriptor,business_id=business_id,product_id=product_id,farm_id=farm_id,date_from=date_from,date_to=date_to,q=q,sort=sort,direction=direction,page=page,page_size=page_size,all_rows=all_rows,scenario=scenario,model=model,origin_date=origin_date,scope=scope)
        if any([model,origin_date,scope]):raise WebDataError('이 표는 연구 모델/원점/집계 필터를 지원하지 않습니다.',400)
        item,columns,data=self.csv(identifier)
        sort=sort or columns[0]
        if sort not in columns:raise WebDataError('정렬 컬럼이 올바르지 않습니다.',400)
        if date_from and date_to and date_from>date_to:raise WebDataError('시작일이 종료일보다 늦습니다.',400)
        aliases=item.get('filter_aliases',{})
        for key in ['business_id','product_id','farm_id']:
            value=locals()[key]
            if value and (aliases.get(key,key) not in columns or key not in item.get('filter_support',columns)):raise WebDataError('이 자료에서 지원하지 않는 필터입니다: '+key,400)
        if scenario and 'scenario' not in columns:raise WebDataError('이 자료는 시나리오별 표가 아닙니다.',400)
        date_key=item.get('date_column');date_end=item.get('end_date_column',date_key)
        if (date_from or date_to) and not date_key:raise WebDataError('이 자료는 기간 필터를 지원하지 않습니다.',400)
        needle=q.casefold();selected=[]
        for row in data:
            if scenario and row.get('scenario')!=scenario:continue
            if any(value and row.get(aliases.get(key,key))!=value for key,value in [('business_id',business_id),('product_id',product_id),('farm_id',farm_id)]):continue
            if date_from and (not row.get(date_end) or row[date_end][:10]<str(date_from)):continue
            if date_to and (not row.get(date_key) or row[date_key][:10]>str(date_to)):continue
            if needle and not any(needle in str(v).casefold() for v in row.values() if v is not None):continue
            selected.append(row)
        numeric=sort.endswith(('_id','_kg','_days')) or sort in item.get('numeric_columns',[])
        present=[r for r in selected if r.get(sort) is not None];missing=[r for r in selected if r.get(sort) is None]
        try:present.sort(key=lambda r:Decimal(r[sort]) if numeric else r[sort],reverse=direction=='desc')
        except InvalidOperation:raise WebDataError('등록 자료의 숫자 컬럼을 읽을 수 없습니다.') from None
        selected=present+missing
        start=(page-1)*page_size
        return dict(id=identifier,title=item['title'],columns=columns,rows=selected if all_rows else selected[start:start+page_size],total=len(selected),page=page,page_size=page_size,supports=dict(business_id='business_id' in item.get('filter_support',columns),product_id='product_id' in item.get('filter_support',columns),farm_id='farm_id' in item.get('filter_support',columns),date=bool(date_key)),source=str(self.resolve(item).relative_to(self.root)).replace('\\','/'),unit=item.get('unit',''),data_version=item.get('data_version','V4'),numeric_columns=item.get('numeric_columns',[]),column_terms=item.get('column_terms',{}),column_labels=item.get('column_labels',{}),column_precision=item.get('column_precision',{}),note='원문 문자열·NULL 보존. 정적 집계표는 표시된 집계 범위를 따릅니다.' if item.get('basic') else '원문 문자열·NULL 보존. 기간/농가 필터는 상세 표에만 적용합니다.')
    def dashboard(self,business_id=None,product_id=None):
        start=time.perf_counter();f=self.json('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json');i=self.json('data/processed_v4/inventory_stage_40/latest_run_v4.json')
        if f['version']!=i['model_version'] or f['forecast_base_date']!=i['forecast_base_date']:raise WebDataError('저장 예측과 재고 결과의 모델/기준일이 다릅니다.')
        if f['training_to']>=f['forecast_base_date']:raise WebDataError('저장 결과의 학습 날짜 규칙이 올바르지 않습니다.')
        def selected(identifier,scenario=False):
            _,_,values=self.csv(identifier)
            return [r for r in values if (not scenario or r.get('scenario')=='BASE') and (not business_id or r.get('business_id')==business_id) and (not product_id or r.get('product_id')==product_id)]
        weekly=selected('forecast_weekly');available=selected('available');risk=selected('risk',True);purchase=selected('purchase',True)
        if not weekly:raise WebDataError('선택한 사업자·상품에 저장된 결과가 없습니다.',404)
        scope={r['product_id'] for r in weekly}
        if any({r['product_id'] for r in values}!=scope or len(values)!=len(scope) for values in [weekly,available,risk,purchase]):raise WebDataError('저장 결과의 상품 범위가 일치하지 않습니다.')
        def total(values,key):
            try:
                nums=[Decimal(r[key]) for r in values]
                if any(not n.is_finite() for n in nums):raise ValueError()
                return str(sum(nums,Decimal(0)))
            except (KeyError,TypeError,ValueError,InvalidOperation):raise WebDataError('저장 결과의 필수 수량이 올바르지 않습니다.') from None
        groups={}
        for r in weekly:groups.setdefault(r['business_id'],[]).append(r)
        shortages=[r['first_shortage_date'] for r in risk if r.get('first_shortage_date')]
        active=self.json('data/operational_models_v4_39_1/latest.json')['version']
        return dict(data_version='V4',data_type='SIMULATED',model_name='TWO_STAGE_RF_HARD',model_version=f['version'],active_model_version=active,training_to=f['training_to'],forecast_base_date=f['forecast_base_date'],forecast_from=f['forecast_from'],forecast_to=f['forecast_to'],forecast_run_id=PureWindowsPath(f['archive_directory']).name,inventory_run_id=i['run_id'],query_scope=dict(business_id=business_id,product_id=product_id,business_count=len(groups),product_count=len(scope),is_filtered=bool(business_id or product_id)),calendar_tomorrow=(datetime.now(ZoneInfo('Asia/Seoul')).date()+timedelta(days=1)).isoformat(),status='PARTIAL',metrics=dict(predicted_7d_kg=total(weekly,'predicted_weekly_kg'),available_stock_kg=total(available,'available_stock_kg'),safety_breach_products=sum(bool(r.get('first_safety_breach')) for r in risk),shortage_products=sum(r['inventory_risk']=='부족' for r in risk),unmet_demand_kg=total(risk,'unmet_at_due_kg'),first_shortage_date=min(shortages)[:10] if shortages else None,partial_purchase_kg=total(purchase,'recommended_7d_kg')),business_forecast=[dict(business_id=b,predicted_kg=total(rs,'predicted_weekly_kg')) for b,rs in sorted(groups.items(),key=lambda x:int(x[0]))],sources=[self.table(n,page_size=1)['source'] for n in ['forecast_weekly','available','risk','purchase']],freshness=dict(input='현재 입력 해시 대조 미수행: 저장 결과의 최신성 확인 불가',model='저장 결과와 활성 모델 동일' if active==f['version'] else '활성 모델 변경: 과거 저장 결과',scope='BASE 시나리오 · 저장 자료 기준'),elapsed_seconds=time.perf_counter()-start,new_analysis_executed=False,model_training_performed=False)
    def configuration(self):
        saved=self.json('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json')
        summary=dict(data_version='V4',forecast_base_date=saved['forecast_base_date'],model_version=saved['version'],status='기본 저장 결과 · 각 화면 조건 별도 확인')
        return dict(system_summary=summary,menus=self.json('web/catalog/menus.json'),datasets=[{k:v for k,v in x.items() if k in ['id','title','kind','date_column','term_ids','axis','legend','unit','note','basic','menu_id','data_version','filter_support','numeric_columns','column_terms','column_precision','inventory54','research55','scenario_support','column_labels','period_view']} for x in self.registry()],glossary=self.json('web/glossary/terms_ko.json'),filters={key:self.csv(key)[2] for key in ['businesses','products','farms']})
