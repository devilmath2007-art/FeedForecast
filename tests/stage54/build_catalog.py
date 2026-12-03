"""40단계 체크리스트 자료만 등록. 계산·그림 생성 없음."""
import csv,json
from pathlib import Path
from feedforecast.web_inventory import enrich_table,ROLE_TITLES
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_54'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
    catalog=[r for r in read(R/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv') if r['menu_id'] in ['M15','M16','M17','M18']]
    registry=[d for d in json.loads((R/'web/catalog/datasets.json').read_text(encoding='utf-8')) if not d.get('inventory54')]
    mapping={};items=[];members={m:dict(datasets=[],documents=[],graphs=[],checklist_ids=[]) for m in ['M15','M16','M17','M18']}
    roles={'inventory_available_stock_v4.csv':'inventory_available','inventory_expected_receipts_v4.csv':'inventory_expected_receipts','inventory_lot_balance_v4.csv':'inventory_lot_balance','inventory_pending_shipments_v4.csv':'inventory_pending_shipments','inventory_all_scenario_projection_v4.csv':'inventory_daily','inventory_risk_by_business_v4.csv':'risk_business','inventory_risk_by_product_v4.csv':'risk_product','inventory_scenario_comparison_v4.csv':'risk_scenarios','purchase_recommendation_v4.csv':'purchase_recommendations','purchase_supplier_candidates_v4.csv':'purchase_candidates','purchase_recommendation_effect_v4.csv':'purchase_comparison','purchase_recommendation_projection_v4.csv':'purchase_projection_with_recommendation'}
    def add(path,menu):
        if path not in mapping:
            p=R/path;assert p.is_file(),path;kind='csv' if p.suffix=='.csv' else 'png' if p.suffix=='.png' else 'text';id='inventory54_'+str(len(items)+1).zfill(2);mapping[path]=id
            # 40단계 파일은 최신 실행 아카이브에 연결. 원본 공급업체 표는 현재V4로 명시.
            relative=path.replace('data/processed_v4/inventory_stage_40/','{inventory_run}/')
            d=dict(id=id,title=ROLE_TITLES.get(roles.get(p.name),p.stem),path=relative,kind=kind,data_version='V4 · 40단계 저장' if 'inventory_stage_40' in path else 'V4 원자료',inventory54=True,unit='kg',term_ids=[])
            if kind=='csv':
                with p.open(encoding='utf-8-sig',newline='') as f:columns=next(csv.reader(f))
                d.update(columns=columns,filter_support=[k for k in ['business_id','product_id','farm_id'] if k in columns],numeric_columns=[c for c in columns if c.endswith(('_kg','_days','_products','_details'))],scenario_support='scenario' in columns)
                if p.name in roles:d['inventory_role']=roles[p.name]
                d=enrich_table(d,columns);d['term_ids']=list(set(d['column_terms'].values()))
            if kind=='png':
                chart=int(p.name.split('_')[1]);details={1:('사업자별 현재 장부·가용 재고','가로 사업자 / 세로 kg','장부·가용'),2:('상품별 현재 가용 재고','가로 kg / 세로 사업자:상품','현재 가용'),3:('BASE 신규 예측·MAX 수요·입고','가로 계획 날짜 / 세로 kg','39-1 주문 예측·MAX 계획 수요·가용 입고'),4:('BASE 사업자별 예상 순재고','가로 분석 날짜 / 세로 순재고 kg','사업자별 선; 상품 대체 아님'),5:('BASE 상품별 예상 순재고','가로 분석 날짜 / 세로 순재고 kg','상품별 선·사업자별 패널'),6:('BASE 안전재고 여유','가로 날짜 / 세로 상품','색상 순재고−안전재고 kg; 음수 미달'),7:('BASE 이월 미충족 위험','가로 날짜 / 세로 상품 ID','색상 이월 미충족 kg'),8:('현재 LOT 유통기한 임박','가로 상품 / 세로 기준일 가용 잔량 kg','7일 내 만료 예정 현재 잔량; 미래 손실과 구분'),9:('7개 시나리오 미충족 수요','가로 확률 없는 시나리오 / 세로 kg','기한 내 미충족 합계'),10:('BASE 부분 발주 검토량','가로 kg / 세로 사업자:상품','7일 순수 부분량; 최종 발주량 미확정'),11:('BASE 가상 권장 입고 전후','가로 날짜 / 세로 전체 순재고 kg','신규 권장 입고 없음·권장 입고 가정; 개별 부족 상쇄 주의'),12:('BASE 발주·목표 입고 일정','가로 달력 날짜 / 세로 상품','파랑 발주일·빨강×목표 입고일·주황△가정 입고일')}
                title,axis,legend=details[chart];d.update(title=title,axis=axis,legend=legend,term_ids=['projection','scenario','partial','net-stock'],note='현재 화면 필터와 새 실행을 반영하지 않는 과거 연구 그림. 확대하여 원문을 확인하세요.')
            items.append(d)
        d=next(x for x in items if x['id']==mapping[path]);key={'csv':'datasets','text':'documents','png':'graphs'}[d['kind']]
        if d['id'] not in members[menu][key]:members[menu][key].append(d['id'])
    for row in catalog:
        m=row['menu_id'];members[m]['checklist_ids'].append(row['item_id'])
        for key in ['saved_results','saved_graphs']:
            for path in row[key].split('; '):
                if path:add(path,m)
    extras={'M15':['inventory_expiry_risk_v4.csv','inventory_expiry_allocation_v4.csv'],'M16':['inventory_risk_by_feed_type_v4.csv','inventory_risk_by_feeding_stage_v4.csv'],'M17':['order_delivery_lead_analysis_v4.csv','purchase_recommendation_additional_validation_v4.csv'],'M18':['forecast_shipping_date_conversion_v4.csv','shipment_history_analysis_v4.csv','inventory_stage_40_report_v4.md','inventory_stage_40_validation_v4.md']}
    for m,files in extras.items():
        for file in files:add('data/processed_v4/inventory_stage_40/'+file,m)
    purposes={'M15':'자료 기준일의 장부·가용·제외 LOT 재고, 미입고·미출고 및7일 예상 재고를 확인합니다.','M16':'안전재고 미달과 실제 수요 미충족을 구분하고 부족일·미충족 수량을 확인합니다.','M17':'순수7일 부분 발주 검토량, 공급업체·조달 소요일·검토 시점과 가상 입고 효과를 확인합니다.','M18':'동일 예측·자료·기준일에서 정상 입고와 입고 미확보 등7개 가정의 차이를 비교합니다.'}
    page_roles={'M15':['inventory_available','inventory_expected_receipts','inventory_lot_balance','inventory_pending_shipments','inventory_daily','inventory_expiry','inventory_shipping_conversion'],'M16':['risk_product','risk_business','risk_scenarios'],'M17':['purchase_recommendations','purchase_candidates','purchase_comparison','purchase_projection_with_recommendation'],'M18':['risk_scenarios','inventory_daily','risk_product']}
    terms=['LOT','FEFO','expiry','book-stock','available-stock','unavailable-stock','physical-stock','net-stock','safety-stock','shortage','unmet-demand','backlog','receipts','pending-shipment','fulfillment','projection','risk','partial','supplier','lead-time','MOQ','order-multiple','order-timing','protection-period','review-period','reference-policy','supply-status','counterfactual','assumption','scenario','BASE','MAX','SUM','delay']
    pages=[]
    for m,spec in members.items():
        pages.append(dict(menu_id=m,**spec,roles=page_roles[m],purpose=purposes[m],interpretation='현재란 달력 오늘이 아니라 자료 기준일입니다. 안전재고 미달은 반드시 미충족 수요를 뜻하지 않습니다. 공급업체·발주일·소요일은 기존 자료와 달력일 가정입니다.',limitations='부분 발주량은 확정 발주량이 아닙니다. 운영 검토주기·신규 상품 발주배수·MOQ와 전체 보호기간 수요가 미확정이므로 최종 발주량은 NULL입니다. FEFO·상태 스냅샷·미래 LOT 가용성·지연 회수는 연구 가정이며 실제 거래를 생성하지 않습니다.',term_ids=terms))
    write(R/'web/catalog/datasets.json',registry+items);write(R/'web/catalog/inventory_pages.json',pages)
    menus=json.loads((R/'web/catalog/menus.json').read_text(encoding='utf-8'))
    for m in menus:
        if m['id'] in members:m['ready']=True
    write(R/'web/catalog/menus.json',menus)
    write(O/'resource_summary_54.json',dict(screens=len(pages),checklist_items=len(catalog),csv=sum(i['kind']=='csv' for i in items),documents=sum(i['kind']=='text' for i in items),graphs=sum(i['kind']=='png' for i in items),sources=mapping))
    print('등록 완료:',len(items),'자료')
if __name__=='__main__':main()
