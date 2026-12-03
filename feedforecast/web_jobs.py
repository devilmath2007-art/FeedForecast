# 학습 안내: 사용자 요청을 단일 실행 대기열로 처리하고 범위·상태·불변 저장 결과를 관리한다.
# 학습 관점: 비동기 작업 / 중복 실행 방지 / 경과 시간 / 부분 결과.
"""53단계 공통 실행 조정. 명시 POST만 실행, 불변 결과/상태 원자 저장."""
import csv,hashlib,json,re,threading,time,uuid,logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from .outputs import export_result
from .contracts import json_safe
from .web_result_store import WebDataError
from .web_run_lease import RunLease

OPERATIONS={'forecast':'운영 수요 예측','data_check':'현재 데이터 정합성','daily_statistics':'일·월·연 통계','statistics':'평균·분산·표준편차·CV','correlation_moving':'상관관계·MA7/14/30','farm_summary':'농가 주문·소비·두수 관측 요약'}
OPERATIONS.update(inventory='현재/7일 예상 재고',inventory_risk='재고 위험',purchase='부분 권장 발주·공급업체',inventory_scenarios='재고 시나리오 비교')
OPERATIONS['research_evaluation']='저장 연구 예측의 지표 재집계 · 학습 없음'
def now():return datetime.now(ZoneInfo('Asia/Seoul')).isoformat()
def atomic(path,value):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8');tmp.replace(path)

# 실행 조정 객체는 분석 계산 자체보다 잠금·수명주기·저장 메타데이터의 일관성을 책임진다.
class WebJobs:
    # 단일 작업 스레드와 파일 임대를 함께 사용한다. 재시작 시 남은 대기/실행 상태는 완료로 간주하지 않고 실패로 기록한다.
    def __init__(self,resources,store,output_root=None):
        self.resources=resources;self.store=store;self.root=output_root or store.root/'data/processed_v4/web_runs_stage_53'
        self.root.mkdir(parents=True,exist_ok=True);self.lock=threading.RLock();self.active=None;self.started={};self.pool=ThreadPoolExecutor(max_workers=1)
        lease=RunLease(self.root/'execution.lock')
        if lease.acquire():
            try:
                for p in self.root.glob('*/job.json'):
                    info=json.loads(p.read_text(encoding='utf-8'))
                    if info['state'] in ['QUEUED','RUNNING']:
                        info.update(state='FAILED',error='서버 중단으로 완료되지 않은 실행입니다. 기존 완료 결과를 선택하세요.',completed_at=now());atomic(p,info)
            finally:lease.close()
    def close(self):self.pool.shutdown(wait=True)
    def folder(self,identifier):
        if not re.fullmatch(r'[a-f0-9]{32}',identifier):raise WebDataError('실행 ID 형식 오류',400)
        p=(self.root/identifier).resolve()
        if not p.is_relative_to(self.root.resolve()):raise WebDataError('실행 경로 오류',400)
        return p
    # 입력은 실행 ID, 반환값은 상태 사전이다. 실행 중 경과 초는 단조 증가 시계의 시작값과 현재값 차이로 계산한다.
    def info(self,identifier):
        p=self.folder(identifier)/'job.json'
        if not p.is_file():raise WebDataError('저장 실행이 없습니다.',404)
        with self.lock:
            d=json.loads(p.read_text(encoding='utf-8'))
            if identifier in self.started and d['state'] in ['RUNNING','QUEUED']:d['elapsed_seconds']=time.perf_counter()-self.started[identifier]
            return d
    def history(self):
        return sorted([self.info(p.parent.name) for p in self.root.glob('*/job.json')],key=lambda x:x['created_at'],reverse=True)
    def signatures(self):
        from .web_freshness import data_signatures
        return data_signatures(self.resources.settings,self.store.root)
    # 자료 검증·공통 완료일·모델 학습 종료일을 확인하고 전후 파일 지문을 비교한다. 확인 중 변경되면 실행 근거가 불안정하므로 거부한다.
    def check(self,base=None):
        r=self.resources
        with r.lock:
            before=self.signatures();b=r.bundle();resolved=r.require(r.service.resolve_forecast_base_date(b,as_of=base));m=r.require(r.service.get_model_info()).data['metadata']
            from .date_manager import validate_model_dates
            validate_model_dates(m,resolved.forecast_base_date)
            after=self.signatures()
            if before!=after:raise WebDataError('확인 중 데이터가 바뀌었습니다. 변경을 완료한 뒤 다시 확인하세요.',409)
        last=next((x for x in self.history() if x['state']=='COMPLETED' and not x['scope']['is_partial']),None)
        lower=max(datetime.fromisoformat(m['training_to']).date()+timedelta(days=1),datetime.fromisoformat(resolved.data['history_from']).date()+timedelta(days=29))
        upper=resolved.data['completion_selection']['latest_common_completed_date']
        return dict(data_id=b.data_id,input_version=b.metadata.get('input_version','CERTIFIED_V4'),data_version='V4',data_type='SIMULATED',forecast_base_date=resolved.forecast_base_date,forecast_from=resolved.forecast_start,forecast_to=resolved.forecast_end,training_to=m['training_to'],supported_base_from=str(lower),supported_base_to=upper,model_version=m['version'],source_hashes=before,checked_at=now(),changed_since_last_full=None if last is None else before!=last.get('source_hashes'),reference_run_id=None if last is None else last['run_id'],message='파일 SHA256·승인 데이터 버전·연속 완료일·운영 모델 해시 확인. 변경된 미인증 자료는 실행 거부; 자동 재학습 없음.')
    # 선택 연산과 조회 범위를 실행 메타데이터로 고정한다. 농가·기간 등 부분 범위나 일부 시나리오는 전체 결과와 구분한다.
    def submit(self,request):
        operations=request['operations'];scope={k:request.get(k) for k in ['business_id','product_id','farm_id','forecast_base_date','date_from','date_to']}
        from .web_inventory_execution import INVENTORY_OPERATIONS
        inventory=bool(set(operations)&INVENTORY_OPERATIONS)
        if inventory:
            if any(scope.get(k) for k in ['farm_id','date_from','date_to']):raise WebDataError('사업자 재고는 농가/관측기간 필터를 실행 입력으로 사용할 수 없습니다.',400)
            scope['scenarios']=request.get('scenarios') or list(self.resources.settings.scenarios)
            if not scope['scenarios'] or len(set(scope['scenarios']))!=len(scope['scenarios']) or set(scope['scenarios'])-set(self.resources.settings.scenarios):raise WebDataError('지원하지 않거나 중복된 시나리오입니다.',400)
        scope['is_partial']=any(scope.get(k) for k in ['business_id','product_id','farm_id','date_from','date_to'])
        if 'research_evaluation' in operations:
            if operations!=['research_evaluation'] or not all(request.get(k) for k in ['research_dataset_id','research_model','research_origin_date']):raise WebDataError('연구 자료·모델·원점을 지정한 독립 실행이 필요합니다.',400)
            scope.update(is_partial=True,research_model=request['research_model'],research_origin_date=request['research_origin_date'])
        if inventory and set(scope['scenarios'])!=set(self.resources.settings.scenarios):scope['is_partial']=True
        with self.lock:
            if self.active:raise WebDataError('분석이 이미 실행 중입니다. 현재 실행 '+self.active+' 완료 후 요청하세요.',409)
            lease=RunLease(self.root/'execution.lock')
            if not lease.acquire():raise WebDataError('다른 실행기가 분석 중입니다. 현재 이력을 확인하세요.',409)
            try:
                identifier=uuid.uuid4().hex;folder=self.folder(identifier);folder.mkdir(exist_ok=False)
                info=dict(run_id=identifier,state='QUEUED',operations=operations,scope=scope,data_version='V4',created_at=now(),started_at=None,completed_at=None,elapsed_seconds=0.,error=None,tables=[],automatic_training=False)
                if inventory:info.update(forecast_source=request.get('forecast_source','legacy'),analysis_stage='54')
                if operations==['research_evaluation']:info.update(analysis_stage='55',research_request=dict(dataset_id=request['research_dataset_id'],model=request['research_model'],origin_date=request['research_origin_date']))
                atomic(folder/'job.json',info);self.active=identifier;self.started[identifier]=time.perf_counter();self._lease=lease
                self.pool.submit(self._run,identifier)
                return info
            except Exception:
                lease.close();self.active=None;self.started.pop(identifier,None);raise
    # 대기→실행→완료/실패 순서로 처리한다. 재고 연산이 함께 있으면 같은 예측을 공유하고 최종 자료 지문도 다시 확인한다.
    def _run(self,identifier):
        folder=self.folder(identifier);info=self.info(identifier);info.update(state='RUNNING',started_at=now());atomic(folder/'job.json',info)
        try:
            if info['operations']==['research_evaluation']:
                from .web_research_evaluation import compute
                with self.resources.lock:result,evidence=compute(self,info)
                info.update(evidence);info['scope']['forecast_base_date']=result.forecast_base_date
                self.save_results(folder,info,[result],set())
                info.update(state='COMPLETED',completed_at=now(),error=None)
                return
            r=self.resources;scope=info['scope'];evidence=self.check(scope['forecast_base_date']);info.update({k:v for k,v in evidence.items() if k not in ['message']})
            scope['forecast_base_date']=evidence['forecast_base_date']
            with r.lock:
                bundle=r.bundle();self.validate_scope(bundle,scope)
                results=[]
                from .web_inventory_execution import INVENTORY_OPERATIONS,obtain_forecast,execute
                inventory_operations=set(info['operations'])&INVENTORY_OPERATIONS
                if inventory_operations:
                    forecast,dependency=obtain_forecast(self,bundle,scope,info['forecast_source'])
                    if 'forecast' in info['operations']:
                        import copy
                        results.append(self.select_forecast(copy.deepcopy(forecast),scope))
                    result,dependency,stages=execute(self,bundle,scope,inventory_operations,info['forecast_source'],forecast,dependency)
                    info.update(forecast_dependency=dependency,stages=stages,analysis_status=result.status.value,analysis_warnings=result.warnings,analysis_missing=result.missing)
                    results.append(result)
                elif 'forecast' in info['operations']:
                    result=r.require(r.service.forecast_demand(bundle,as_of=scope['forecast_base_date']))
                    result=self.select_forecast(result,scope);results.append(result)
                descriptive=[o for o in info['operations'] if o!='forecast' and o not in INVENTORY_OPERATIONS]
                if descriptive:
                    from .web_reanalysis import compute
                    results.append(compute(bundle,r.settings,scope,descriptive))
                if self.signatures()!=evidence['source_hashes']:raise WebDataError('실행 중 자료 변경 감지. 결과를 완료로 등록하지 않았습니다.',409)
                self.save_results(folder,info,results,inventory_operations)
                info.update(state='COMPLETED',completed_at=now(),error=None)
        except Exception as exc:
            logging.getLogger(__name__).exception('web job failed %s',identifier)
            public=getattr(exc,'code',None)
            if not public:public=str(exc) if isinstance(exc,(WebDataError,ValueError)) else 'ANALYSIS_FAILED'
            info.update(state='FAILED',completed_at=now(),error=public,tables=[])
        finally:
            with self.lock:
                # 완료·실패 모두 실제 경과 초를 확정한다. 상태 저장 중 오류가 발생해도 실행 잠금 해제를 시도한다.
                info['elapsed_seconds']=time.perf_counter()-self.started.pop(identifier)
                try:atomic(folder/'job.json',json_safe(info))
                finally:self.active=None;self._lease.close()
    # 표 파일과 해시·상대경로·지원 필터를 등록한다. 식별자 컬럼은 수치 표시용 컬럼에서 제외한다.
    def save_results(self,folder,info,results,inventory_operations):
        for result in results:
            result.policies.update(web_scope=info['scope'],automatic_training=False)
            target=export_result(result,replace(self.resources.settings,output_dir=folder/'exports'),directory=folder/'exports')
            for name,frame in result.data.items():
                if not hasattr(frame,'columns') or len(frame.columns)==0:continue
                p=target/(name+'.csv');numeric=[c for c in frame if __import__('pandas').api.types.is_numeric_dtype(frame[c]) and not c.endswith('_id')]
                item=dict(id=f"job_{info['run_id']}_{name}",title=name,path=p.relative_to(self.store.root).as_posix(),kind='csv',data_version='V4',unit='kg',date_column='forecast_date' if 'forecast_date' in frame else 'analysis_date' if 'analysis_date' in frame else 'date' if 'date' in frame else None,numeric_columns=numeric,filter_support=[k for k in ['business_id','product_id','farm_id'] if k in frame],column_terms={c:'identifier' for c in frame if c.endswith('_id')},sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                if inventory_operations and name.startswith(('inventory_','risk_','purchase_')):
                    from .web_inventory import enrich_table
                    item=enrich_table(item,list(frame.columns))
                if result.operation=='web_research_evaluation':
                    item['column_terms'].update({c:{'model':'research-model','scope':'macro','MAE':'MAE','RMSE':'RMSE','MAE_7days':'weekly-MAE','Bias':'Bias','WAPE':'WAPE','origin_date':'origin','actual_kg':'actuals','predicted_kg':'forecast'}.get(c,'research-condition') for c in frame if not c.endswith('_id')})
                info['tables'].append(item)
    # 식별자의 존재뿐 아니라 사업자 소속도 검증하여 다른 사업자의 상품·농가 조합을 거부한다.
    def validate_scope(self,bundle,scope):
        p=bundle.frames['products'];f=bundle.frames['farms'];b=bundle.frames['businesses']
        for key,d in [('business_id',b),('product_id',p),('farm_id',f)]:
            if scope.get(key) and scope[key] not in set(d[key].astype(str)):raise WebDataError('선택한 식별자가 없습니다: '+key,400)
        owner=[]
        if scope.get('business_id'):owner.append(scope['business_id'])
        for key,d in [('product_id',p),('farm_id',f)]:
            if scope.get(key):owner.extend(d.loc[d[key].astype(str)==scope[key],'business_id'].astype(str))
        if len(set(owner))>1:raise WebDataError('사업자·상품·농가 소속이 다릅니다.',400)
    # 농가 행을 먼저 선택한 뒤 날짜별 상품 합계와 7일 합계를 재계산한다. 부분 조회에서도 전체 합계가 남는 오류를 방지한다.
    def select_forecast(self,result,scope):
        import pandas as pd
        farm=result.data['farm'].copy()
        for k in ['business_id','product_id','farm_id']:
            if scope.get(k):farm=farm[farm[k].astype(str)==scope[k]]
        product=farm.groupby(['business_id','product_id','forecast_base_date','forecast_date'],as_index=False).predicted_kg.sum()
        # 기존 컬럼·상품명은 모델 결과에서 재사용하고 농가 필터 후 수량만 재집계한다.
        original=result.data['product'];keys=['business_id','product_id','forecast_base_date','forecast_date'];product=product.merge(original.drop(columns='predicted_kg'),on=keys,validate='one_to_one')
        weekly=product.groupby(['business_id','product_id'],as_index=False).predicted_kg.sum().rename(columns={'predicted_kg':'predicted_weekly_kg'})
        template=result.data['weekly'];weekly=weekly.merge(template.drop(columns='predicted_weekly_kg'),on=['business_id','product_id'],validate='one_to_one')
        result.data=dict(farm=farm,product=product,weekly=weekly)
        if scope['is_partial']:result.operation='web_partial_forecast'
        return result
    # 완료 상태와 저장 파일 SHA256을 확인한 등록 자료만 반환한다. 임의 경로 조회를 허용하는 함수가 아니다.
    def registered(self,identifier):
        m=re.fullmatch(r'job_([a-f0-9]{32})_([a-z_]+)',identifier)
        if not m:raise WebDataError('등록되지 않은 실행 자료',404)
        info=self.info(m[1])
        if info['state']!='COMPLETED':raise WebDataError('완료된 실행의 결과만 조회할 수 있습니다.',409)
        for item in info['tables']:
            if item['id']==identifier:
                path=self.store.local(item['path'])
                if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:raise WebDataError('저장 결과 무결성 오류',409)
                return item
        raise WebDataError('등록되지 않은 실행 표',404)
