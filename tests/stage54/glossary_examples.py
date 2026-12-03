"""신규 용어의 예시는 보존된40단계 실제 모의 결과에서만 가져온다."""
import csv,json
from pathlib import Path
from decimal import Decimal
R=Path(__file__).resolve().parents[2];D=R/'data/processed_v4/inventory_stage_40'
def rows(file):
    with (D/file).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
stock=rows('inventory_available_stock_v4.csv')[0];rec=rows('purchase_recommendation_v4.csv')[0];candidate=rows('purchase_supplier_candidates_v4.csv')[0];daily=rows('inventory_all_scenario_projection_v4.csv');comparison=rows('inventory_scenario_comparison_v4.csv')
last=next(r for r in reversed(daily) if r['scenario']=='BASE' and r['product_id']==stock['product_id']);short=next(r for r in daily if Decimal(r['new_unmet_kg'])>0);lot=rows('inventory_lot_balance_v4.csv')[0];effect=rows('purchase_recommendation_effect_v4.csv')[0]
stock_example=f"상품{stock['product_id']}: 장부{stock['book_stock_kg']}kg−가용 제외{stock['unavailable_stock_kg']}kg=가용{stock['available_stock_kg']}kg."
net_example=f"상품{last['product_id']} BASE {last['analysis_date']}: 물리{last['physical_stock_kg']}−이월{last['carry_unmet_kg']}=순재고{last['net_stock_kg']}kg."
def count_example(code):
    v=next(r for r in comparison if r['scenario']==code);return f"기존40단계 {code}: 부족{v['shortage_products']}상품, 미충족{v['unmet_at_due_kg']}kg, 최초 부족일{v['first_shortage_date'] or '없음'}."
examples={'LOT':f"원문 LOT{lot['lot_id']}, 상품{lot['product_id']}, 만료일{lot['expires_on']}, 장부 잔고{lot['book_stock_kg']}kg.",'FEFO':f"LOT{lot['lot_id']}의 만료일은{lot['expires_on']}이며, 만료일 순으로 가용 LOT를 배정하는 가정입니다.",'expiry':f"원문 LOT{lot['lot_id']} 만료일{lot['expires_on']}, 기한 경과 여부{lot['expired']}.",'book-stock':stock_example,'unavailable-stock':stock_example,'physical-stock':net_example,'net-stock':net_example,'backlog':net_example,'projection':net_example,'fulfillment':f"{short['analysis_date']} 상품{short['product_id']} {short['scenario']}: 수요{short['planned_demand_kg']}kg, 충족{short['fulfilled_kg']}kg, 신규 미충족{short['new_unmet_kg']}kg.",'MOQ':f"공급업체{candidate['supplier_id']}·상품{candidate['product_id']}: minimum_order_kg=NULL; 최종 발주량도NULL.",'supplier':f"상품{candidate['product_id']} 후보 공급업체{candidate['supplier_id']} {candidate['supplier_name']}, 적합 여부{candidate['eligible']}.",'lead-time':f"상품{rec['product_id']} 조달{rec['lead_time_days']}일, 기준일{rec['forecast_base_date']}, 최단 입고일{rec['earliest_receipt_date']}.",'order-multiple':f"후보 업체{candidate['supplier_id']}·상품{candidate['product_id']}: 참고 배수{candidate['reference_multiple_kg']}kg, 운영 배수NULL.",'review-period':f"상품{rec['product_id']}: 참고 검토주기{rec['reference_review_days']}일; 운영 승인값이 아님.",'protection-period':f"상품{rec['product_id']}: 참고 주기{rec['reference_review_days']}+조달{rec['lead_time_days']}=참고 보호기간{rec['reference_protection_days']}일; 확정 보호기간NULL.",'order-timing':f"상품{rec['product_id']}: 목표 입고{rec['target_receipt_date']}, 조달{rec['lead_time_days']}일, 안전재고 발주 검토일{rec['safety_order_date']}.",'reference-policy':f"상품{rec['product_id']}: 참고 주기{rec['reference_review_days']}일·참고 배수{candidate['reference_multiple_kg']}kg, 운영 정책은 미확정.",'counterfactual':f"상품{effect['product_id']} {effect['scenario']}: 가정 입고 전 종료 순재고{effect['ending_net_stock_kg_before']}kg→반영 후{effect['ending_net_stock_kg_after']}kg. 실제 개선 실적 아님.",'risk':count_example('BASE'),'BASE':count_example('BASE'),'scenario':count_example('BASE')+' '+count_example('NO_FUTURE_RECEIPTS')}
for code in ['RECEIPT_DELAY_1D','NO_FUTURE_RECEIPTS','OVERDUE_RECEIPTS_NEXT_DAY','OVERDUE_SHIPMENTS_UNSCHEDULED','SUM_INDEPENDENT','SUM_EMPIRICAL_DELIVERY']:examples[code]=count_example(code)
p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
for t in terms:
    if t['term_id'] in examples:t['example']=examples[t['term_id']]
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
