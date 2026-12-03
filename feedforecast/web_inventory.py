"""54단계 저장 재고 자료의 허용목록 조회와 요약. GET에서 계산 서비스/예측 호출 없음."""
from collections import defaultdict
from decimal import Decimal
from pathlib import PureWindowsPath
from .web_result_store import WebDataError

SCENARIOS={
 'BASE':'정상 입고 · MAX 수요',
 'RECEIPT_DELAY_1D':'정상 예정 입고1일 지연',
 'NO_FUTURE_RECEIPTS':'향후 입고 미확보',
 'OVERDUE_RECEIPTS_NEXT_DAY':'기한 경과 미입고 다음 날 회수 가정',
 'OVERDUE_SHIPMENTS_UNSCHEDULED':'기한 경과 미출고 일정 미확정',
 'SUM_INDEPENDENT':'신규 예측과 기존 미출고 독립 합산',
 'SUM_EMPIRICAL_DELIVERY':'경험적 출고일 전환 후 독립 합산'}

ROLE_TITLES={'inventory_available':'현재 장부·가용·제외 재고','inventory_expected_receipts':'미입고 발주 잔량·예정일','inventory_lot_balance':'LOT별 원장 잔고·가용성','inventory_pending_shipments':'확정 주문 미출고','inventory_daily':'시나리오별7일 예상 재고','risk_product':'상품별 위험·부족일·안전재고','risk_business':'사업자별 위험','risk_scenarios':'시나리오 비교','purchase_recommendations':'부분 발주 검토량·일정','purchase_candidates':'공급업체 후보·조달 소요일','purchase_projection_with_recommendation':'가상 권장 입고 반영 재고','purchase_comparison':'권장 전후 가정 비교'}
COLUMN_LABELS=dict(book_stock_kg='장부 재고 (kg)',unavailable_stock_kg='가용 제외 재고 (kg)',expired_stock_kg='유통기한 경과 재고 (kg)',quality_blocked_stock_kg='품질 차단 재고 (kg)',expiring_stock_kg='기간 내 만료 위험 재고 (kg)',physical_stock_kg='물리 재고 (kg)',net_stock_kg='순재고 (kg)',analysis_date='분석 대상일',scenario='시나리오',remaining_kg='미입고/미출고 잔량 (kg)',received_to_base_kg='기준일까지 입고량 (kg)',overdue='기한 경과 여부',expected_receipt_date='예정 입고일',ordered_at='발주/주문 시각',selected_supplier_id='선택 공급업체 ID',supplier_id='공급업체 ID',supplier_name='공급업체명',lead_time_days='조달 소요일 (달력일)',earliest_receipt_date='최단 입고 가능일',target_receipt_date='목표 입고일',safety_order_date='안전재고 기준 발주 검토일',shortage_last_order_date='부족 방지 마지막 발주일',pure_required_7d_kg='순수7일 필요량 (kg)',reference_review_days='참고 검토주기 (일)',protection_days='확정 보호기간 (일)',reference_protection_days='참고 보호기간 (일)',order_multiple_status='발주단위 확정 상태',execution_context='의사결정 해석 범위',urgent='긴급 검토 여부',assumed_receipt_date='가정 입고일',feasible_order_date='가능 발주일',past_order_deadline='발주 시점 경과 여부',normal_lead_can_prevent_first_shortage='정상 납기로 최초 부족 예방 가능',full_protection_calculable='전체 보호기간 계산 가능',reference_multiple_kg='과거 참고 발주배수 (kg)',operational_order_multiple_kg='운영 발주배수 · 미확정',minimum_order_kg='최소 발주량 · 미확정',operational_review_days='운영 검토주기 · 미확정',eligible='공급 후보 적합 여부',calendar_basis='날짜 계산 가정',mean_actual_lead_days='관측 평균 납품일수',late_receipt_details='지연 입고 상세 수',completed_receipt_details='완료 입고 상세 수',lot_number='LOT 번호',expires_on='유통기한',manufactured_on='제조일',quality_status='품질 상태',supply_status='공급 상태',supply_block_reason='공급 차단 사유',block_reason='차단 사유',expired='유통기한 경과',quality_blocked='품질 차단',product_blocked='상품 공급 차단',unavailable='가용 제외',previous_physical_kg='전일 물리 재고 (kg)',previous_backlog_kg='전일 미충족 잔량 (kg)',previous_net_kg='전일 순재고 (kg)',incoming_kg='반영 입고량 (kg)',recommended_incoming_kg='가상 권장 입고량 (kg)',expired_remaining_kg='만료 제외 잔량 (kg)',planned_demand_kg='정책상 계획 수요 (kg)',fulfilled_kg='충족 수요 (kg)',new_unmet_kg='당일 신규 미충족 (kg)',carry_unmet_kg='이월 미충족 (kg)',below_safety='안전재고 미달',forecast_planned_kg='예측 수요 (kg)',confirmed_pending_kg='기존 확정 미출고 (kg)',scheduled_receipt_kg='정상 예정 입고 (kg)',delayed_receipt_assumed_kg='지연 입고 가정량 (kg)',future_order_kg='향후 주문 수요 (kg)',current_available_kg='현재 가용 재고 (kg)',total_forecast_orders_kg='7일 예측 수요 (kg)',total_planned_demand_kg='7일 정책 수요 (kg)',scheduled_receipts_kg='7일 정상 예정 입고 (kg)',min_net_stock_kg='기간 내 최소 순재고 (kg)',ending_net_stock_kg='종료 순재고 (kg)',ending_physical_kg='종료 물리 재고 (kg)',shortage_days='부족 일수',max_shortage_kg='최대 부족량 (kg)',ending_backlog_kg='종료 미충족 잔량 (kg)',expiry_loss_kg='만료 손실 (kg)',inventory_risk='재고 위험 분류',supply_restricted='공급 제한',data_status='자료·가정 상태',final_protection_status='전체 보호기간 정책 상태',first_safety_breach='최초 안전재고 미달일',is_active_link='공급 관계 활성 여부',is_active_supplier='공급업체 활성 여부',is_active='활성 여부',created_at='등록 시각',updated_at='수정 시각')

def column_term(column):
    c=column.removesuffix('_before').removesuffix('_after')
    if c.endswith('_id'):return 'identifier'
    if c in ['created_at','updated_at'] or c.endswith('_changed_at'):return 'as-of'
    if c=='package_weight_kg':return 'package-weight'
    if c=='scenario':return 'scenario'
    if 'safety' in c or c=='below_safety':return 'safety-stock'
    if 'unmet' in c:return 'unmet-demand'
    if 'backlog' in c:return 'backlog'
    if 'shortage' in c:return 'shortage'
    if 'lead' in c:return 'lead-time'
    if 'supplier' in c:return 'supplier'
    if 'protection' in c:return 'protection-period'
    if 'review' in c:return 'review-period'
    if 'multiple' in c:return 'order-multiple'
    if 'minimum_order' in c:return 'MOQ'
    if 'quality' in c or 'blocked' in c or 'unavailable' in c:return 'unavailable-stock'
    if 'expired' in c or 'expir' in c:return 'expiry'
    if 'book_stock' in c:return 'book-stock'
    if 'available' in c:return 'available-stock'
    if 'physical' in c:return 'physical-stock'
    if 'net' in c:return 'net-stock'
    if 'recommend' in c or 'required' in c or 'final_' in c:return 'partial'
    if 'order_date' in c or 'order_deadline' in c or c=='urgent':return 'order-timing'
    if 'receipt' in c or 'incoming' in c or 'received' in c:return 'receipts'
    if 'pending' in c:return 'pending-shipment'
    if 'fulfilled' in c:return 'fulfillment'
    if 'planned' in c:return 'MAX'
    if 'forecast' in c:return 'base-date' if 'date' in c else 'forecast'
    if 'lot' in c:return 'LOT'
    if c=='analysis_date':return 'base-date'
    if c=='feeding_stage':return 'feeding-stage'
    if 'reference' in c:return 'reference-policy'
    if 'eligible' in c or 'active' in c or 'supply' in c:return 'supply-status'
    if c=='status' or c=='full_protection_calculable':return 'partial'
    return 'assumption'

def enrich_table(item,columns):
    item=dict(item);aliases={}
    if 'business_id_before' in columns:aliases['business_id']='business_id_before'
    labels={}
    for c in columns:
        plain=c.removesuffix('_before').removesuffix('_after')
        if plain in COLUMN_LABELS:labels[c]=COLUMN_LABELS[plain]+(' · 반영 전' if c.endswith('_before') else ' · 반영 후' if c.endswith('_after') else '')
    item.update(filter_aliases=aliases,column_terms={c:column_term(c) for c in columns},column_labels=labels,columns=list(columns),scenario_support='scenario' in columns)
    role=item['id'].split('_',2)[-1] if item['id'].startswith('job_') else item.get('inventory_role')
    if role in ROLE_TITLES:item['title']=ROLE_TITLES[role]
    if aliases:item['filter_support']=list(dict.fromkeys(item.get('filter_support',[])+list(aliases)))
    if 'analysis_date' in columns:item['date_column']='analysis_date'
    return item

def view(store,jobs,menu_id,run_id,business_id,product_id,scenario):
    spec=next((s for s in store.json('web/catalog/inventory_pages.json') if s['menu_id']==menu_id),None)
    if spec is None:raise WebDataError('연결되지 않은 재고 화면',404)
    if scenario not in SCENARIOS:raise WebDataError('지원하지 않는 시나리오',400)
    roles={}
    if run_id=='legacy':
        pointer=store.json('data/processed_v4/inventory_stage_40/latest_run_v4.json');f=store.json('data/processed_v4/date_rule_39_1/latest_forecast_39_1.json')
        if pointer['model_version']!=f['version'] or pointer['forecast_base_date']!=f['forecast_base_date']:raise WebDataError('저장 예측과 재고의 모델/기준일이 다릅니다.',409)
        # 과거 경로는 감사용으로만 사용. 실제 참조는 현재 프로젝트의 등록 경로다.
        if PureWindowsPath(pointer['provenance']['forecast_run']).name!=PureWindowsPath(f['archive_directory']).name:raise WebDataError('예측 실행 출처 불일치',409)
        import hashlib
        for identifier,key in [('forecast_daily','forecast_product_sha256'),('forecast_farm','forecast_farm_sha256')]:
            path=store.resolve(store.registered(identifier,'csv'))
            if hashlib.sha256(path.read_bytes()).hexdigest()!=pointer['provenance'][key]:raise WebDataError('과거 재고 입력 예측과 현재 저장 예측이 다릅니다.',409)
        metadata=dict(run_id=pointer['run_id'],forecast_base_date=pointer['forecast_base_date'],model_version=pointer['model_version'],data_version='V4',scope={'is_partial':False,'scenarios':list(SCENARIOS)},state='COMPLETED',analysis_status='PARTIAL',elapsed_seconds=pointer.get('pipeline_execution_seconds'),forecast_dependency=dict(source='verified_saved_39_1',source_run_id=PureWindowsPath(f['archive_directory']).name,prediction_executed=False),analysis_warnings=['과거 저장 연구 결과. 현재 입력 변경 여부는 신규 실행 탭에서 확인하세요.'])
        tables=[store.registered(id,'csv') for id in spec['datasets']]
        for item in store.registry():
            if item.get('inventory_role'):roles[item['inventory_role']]=item['id']
    else:
        metadata=jobs.info(run_id)
        if metadata['state']!='COMPLETED' or not set(metadata['operations'])&{'inventory','inventory_risk','purchase','inventory_scenarios'}:raise WebDataError('완료된 재고 분석 실행을 선택하세요.',409)
        roles={t['id'].split(run_id+'_',1)[1]:t['id'] for t in metadata['tables']}
        tables=[jobs.registered(roles[role]) for role in spec['roles'] if role in roles]
        if not tables:raise WebDataError('선택 이력에 해당 단계 결과가 없습니다. 필요한 분석을 실행하세요.',409)
    if scenario not in metadata['scope'].get('scenarios',list(SCENARIOS)):raise WebDataError('선택 실행에 이 시나리오가 없습니다.',404)
    def rows(role,scenario_filter=True):
        if role not in roles:return []
        _,columns,data=store.csv(roles[role]);selected=[]
        for r in data:
            if scenario_filter and 'scenario' in columns and r['scenario']!=scenario:continue
            if business_id and r.get('business_id',r.get('business_id_before'))!=business_id:continue
            if product_id and r.get('product_id')!=product_id:continue
            selected.append(r)
        return selected
    available=rows('inventory_available')
    if not available:raise WebDataError('선택 사업자/상품은 해당 결과 범위에 없습니다.',404)
    allowed={r['product_id'] for r in available}
    daily=rows('inventory_daily');risk=rows('risk_product');purchase=rows('purchase_recommendations');receipts=rows('inventory_expected_receipts')
    def total(values,key):
        nums=[Decimal(r[key]) for r in values if r.get(key) is not None]
        if any(not x.is_finite() for x in nums):raise WebDataError('비정상 수량입니다.',409)
        return str(sum(nums,Decimal(0)))
    shortages=[r['first_shortage_date'] for r in risk if r.get('first_shortage_date')]
    metrics=dict(available_stock_kg=total(available,'available_stock_kg'),book_stock_kg=total(available,'book_stock_kg'),unavailable_stock_kg=total(available,'unavailable_stock_kg'),scheduled_receipts_kg=total([r for r in receipts if str(r['overdue']).lower()=='false'],'remaining_kg'),overdue_receipts_kg=total([r for r in receipts if str(r['overdue']).lower()=='true'],'remaining_kg'),safety_breach_products=sum(bool(r.get('first_safety_breach')) for r in risk) if 'risk_product' in roles else None,shortage_products=sum(r['inventory_risk']=='부족' for r in risk) if 'risk_product' in roles else None,unmet_demand_kg=total(risk,'unmet_at_due_kg') if 'risk_product' in roles else None,first_shortage_date=min(shortages)[:10] if shortages else None,partial_purchase_kg=total(purchase,'recommended_7d_kg') if 'purchase_recommendations' in roles else None,final_recommended_qty_kg=None)
    metrics['scenario_incoming_kg']=total(daily,'incoming_kg')
    # 전체 상품/시나리오 비교는 선택 상품의 실제 위험 행에서 다시 합산한다.
    comparisons=[]
    if 'risk_product' in roles:
        for code in metadata['scope'].get('scenarios',list(SCENARIOS)):
            rs=[r for r in rows('risk_product',False) if r['scenario']==code]
            dates=[r['first_shortage_date'] for r in rs if r.get('first_shortage_date')]
            comparisons.append(dict(scenario=code,label=SCENARIOS[code],unmet_demand_kg=total(rs,'unmet_at_due_kg'),shortage_products=sum(r['inventory_risk']=='부족' for r in rs),first_shortage_date=min(dates)[:10] if dates else None))
    totals=defaultdict(lambda:defaultdict(Decimal))
    for r in daily:
        for k in ['physical_stock_kg','net_stock_kg','safety_stock_kg']:totals[r['analysis_date'][:10]][k]+=Decimal(r[k])
    plot=dict(type='line',title='7일 예상 재고 · '+SCENARIOS[scenario],x_label='분석 대상일',y_label='kg',series=[dict(key=k,label=label) for k,label in [('physical_stock_kg','물리 재고'),('net_stock_kg','순재고'),('safety_stock_kg','안전재고')]],points=[dict(x=day,values={k:str(v) for k,v in values.items()}) for day,values in sorted(totals.items())])
    return dict(spec=spec,metadata=metadata,query_scope=dict(business_id=business_id,product_id=product_id,scenario=scenario,is_partial=metadata['scope']['is_partial'] or bool(business_id or product_id),product_count=len(allowed)),scenarios=SCENARIOS,tables=tables,metrics=metrics,comparison=comparisons,plot=plot,forecast_link='/#M07',new_analysis_executed=False)
