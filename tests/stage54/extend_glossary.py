"""재고 화면의 공통 정의. 프로젝트 값은 기존 결과에서만 인용한다."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
# ID, 원어, 단어별 뜻, 한글, 정의, 규칙/수식, 활용/해석, 한계
rows=[
('LOT','Lot','Lot=제조·입고 묶음','로트','동일 식별번호로 관리하는 사료 재고 단위입니다.','LOT 잔량=입고 원장−출고 원장','LOT별 품질·유통기한과 원장 잔량을 함께 확인합니다.','재고가 있어도 품질·기한·공급 상태로 가용하지 않을 수 있습니다.'),
('FEFO','First Expired First Out','First=먼저, Expired=기한 도래, Out=출고','선기한 선출','유통기한이 먼저 도래하는 가용 LOT부터 수요에 배정하는 분석 방식입니다.','만료일 오름차순 배정; expires_on 당일 포함','향후 재고의 만료 손실을 계산하는 기존 가정입니다.','실제 출고 현장에서 이 정책을 준수했다는 증거는 아닙니다.'),
('expiry','Expiry','Expiry=기한 만료','유통기한','사료 LOT의 가용 기간이 끝나는 날짜입니다.','분석일>expires_on이면 가용 제외','기간 내 만료 예상 잔량과 현재 만료 재고를 구분합니다.','미래 신규 LOT의 기한 정보는 부족하여 가용성 가정을 사용합니다.'),
('backlog','Backlog','Back=뒤, Log=누적 기록','미충족 이월','수요 발생 시 충족하지 못하여 다음 날로 이월한 수량입니다.','순재고=물리 재고−이월 미충족','이월량과 당일 신규 미충족을 따로 표시합니다.','이월량을 매일 중복 합산하면 누적 수요를 과장합니다.'),
('receipts','Receipts','Receipt=입고·수령','입고 및 미입고','발주 잔량 중 예정일과 시나리오 가정에 따라 공급되는 수량입니다.','미입고=발주량−기준일까지 입고량','정상 예정 입고와 기한 경과 미입고를 구분합니다.','예정 입고는 실제 입고 완료가 아닙니다.'),
('MOQ','Minimum Order Quantity','Minimum=최소, Order=발주, Quantity=수량','최소 발주량','공급업체가 허용하는 최소 발주 수량 정책입니다.','이번 운영값 미확정: NULL','최종 권장 발주량을 확정할 수 없는 이유입니다.','미확정을0으로 간주하거나 임의 정책을 만들지 않습니다.'),
('lead-time','Lead Time','Lead=선행, Time=기간','조달 소요일','발주부터 입고까지 필요한 기간입니다.','최단 입고일=기준일+조달 소요일','선택 공급업체별 계약 값과 관측 납품 일수를 구분합니다.','영업일 자료가 없어 달력일로 계산한 연구입니다.'),
('order-multiple','Order Multiple','Order=발주, Multiple=배수','발주 배수','발주 수량이 따라야 하는 단위 배수 정책입니다.','원본 참고1000/2000kg; 신규 단계 상품 운영값은 미확정','참고 배수와 현재 운영 배수를 별도 컬럼으로 제공합니다.','포장 중량을 발주 배수로 대체하지 않습니다.'),
('projection','Inventory Projection','Inventory=재고, Projection=예상 추이','예상 재고','현재 재고에 예정 입고·수요·만료 가정을 적용한 향후 재고입니다.','전일 물리 재고+가용 입고−충족 수요−만료 제외','자료 기준일 다음 날부터7일을 분석합니다.','실제 미래 재고를 보증하지 않습니다.'),
('risk','Inventory Risk','Inventory=재고, Risk=위험','재고 위험','안전재고 미달·수요 미충족 및 공급 제한을 구분한 결과입니다.','안전재고 미달과 부족 여부 별도 계산','주의 상품과 실제 부족 상품을 구별합니다.','확률 추정값이나 실제 사고 발생 확정이 아닙니다.'),
('counterfactual','Counterfactual','Counter=반대 가정, Factual=사실의','가정적 전후 비교','부분 권장량이 목표일 또는 가능한 날에 입고된다고 가정한 비교입니다.','동일 수요에서 권장 입고 전/후 위험 비교','권장량 반영 효과 표와 그래프를 제공합니다.','실제로 발주·입고하거나 개선한 실적이 아닙니다.'),
('assumption','Assumption','Assumption=전제·가정','분석 가정','자료로 직접 확인하지 못해 기존 연구가 명시한 계산 전제입니다.','기존40단계 가정 유지','상태 스냅샷·같은 날 입고 우선·미래 LOT 가용성 등이 해당합니다.','가정을 실제 확인 사실로 해석하지 않습니다.'),
('scenario','Scenario','Scenario=가정된 상황','시나리오','동일 예측과 입력에서 입고·수요 정책을 달리 적용한 비교입니다.','기존7개 코드만 지원','BASE와 NO_FUTURE_RECEIPTS 등의 차이를 표시합니다.','발생 확률이 아니며 임의 시나리오를 추가하지 않습니다.'),
('BASE','Base Scenario','Base=기준','정상 입고 기준','정상 예정 입고를 반영하고 지연 미입고는 제외하는 기준 시나리오입니다.','수요는 기존 MAX 정책','기준 시나리오를 다른 입고 가정과 비교합니다.','기한 경과 미출고의 다음 날 처리 등 원 연구 가정이 포함됩니다.'),
('MAX','Maximum','Maximum=최댓값','최대 수요 결합','신규 예측과 기존 확정 미출고 수요의 큰 값을 사용하는 기존 설계 근사입니다.','계획 수요=max(예측,확정 미출고)','기존 수요의 중복 합산을 피하려는 근사입니다.','서로 독립인 수요를 과소평가할 수 있어 SUM과 비교합니다.'),
('SUM','Summation','Summation=합산','독립 수요 합산','예측 수요와 기존 미출고를 독립 수요로 보고 합산하는 비교입니다.','계획 수요=예측+확정 미출고','MAX 근사와 비교하며 경험적 출고일 이동 여부를 구분합니다.','두 수요가 중복되면 과대평가할 수 있습니다.'),
('delay','Delay','Delay=지연','입고 지연','예정 공급이 정상 예정일보다 늦는 분석 가정입니다.','기존 시나리오는1일 지연 비교','정상 공급과 입고 시점 변경을 비교합니다.','실제 업체 지연 확률이나 계약 위반을 뜻하지 않습니다.'),
('book-stock','Book Stock','Book=장부, Stock=재고','장부 재고','LOT 입출고 원장에서 계산한 수량 잔고입니다.','입고−출고±기타 원장 거래','현재 장부 재고와 가용 재고를 비교합니다.','품질 차단·기한 경과를 제거하기 전 수량입니다.'),
('unavailable-stock','Unavailable Stock','Unavailable=사용 불가, Stock=재고','가용 제외 재고','만료·품질 차단·상품 공급 제한 등으로 분석에 사용할 수 없는 재고입니다.','가용 제외 조건의 합집합','차단 사유와 수량을 함께 조회합니다.','사유별 수량을 단순 더하면 겹친 재고가 중복될 수 있습니다.'),
('physical-stock','Physical Stock','Physical=물리적, Stock=재고','물리 재고','가용 공급에서 실제로 남아 있는 비음수 재고 수량입니다.','물리 재고≥0','가상의 음수 물리 재고를 만들지 않습니다.','물리 재고가0이어도 미충족 잔량은 별도로 남을 수 있습니다.'),
('net-stock','Net Stock','Net=순, Stock=재고','순재고','물리 재고에서 아직 충족하지 못한 이월 수요를 뺀 값입니다.','순재고=물리 재고−이월 미충족','순재고 음수는 재고 부족 수요를 뜻합니다.','음수 원장 잔고나 음수 실물 재고를 뜻하지 않습니다.'),
('pending-shipment','Pending Shipment','Pending=미완료, Shipment=출고','확정 미출고','기준일까지 확정된 주문 중 아직 출고되지 않은 잔량입니다.','미출고=확정 주문량−기준일까지 출고량','기존 주문과 신규 예측의 MAX/SUM 결합에 사용합니다.','등록·수정 이력 부족으로 시점별 상태 가정이 필요합니다.'),
('fulfillment','Demand Fulfillment','Demand=수요, Fulfillment=충족','수요 충족','가용 공급으로 당일 또는 이월 수요를 충족한 수량입니다.','신규 미충족=당일 수요−당일 충족','충족과 미충족을 수량으로 구분합니다.','실제 출고 전표가 아니라 분석 배정입니다.'),
('supplier','Supplier','Supplier=공급자','공급업체','해당 사업자의 상품을 공급할 수 있는 등록 업체입니다.','사업자 소속·활성·상품 관계를 확인','후보 적합 여부와 소요일·과거 납품 참고값을 표시합니다.','선택 후보가 확정 계약이나 실제 발주를 뜻하지 않습니다.'),
('protection-period','Protection Period','Protection=보호, Period=기간','보호기간','발주 정책상 공급을 보호해야 하는 기간입니다.','보통 검토주기+조달기간; 현 운영값 미확정','예측7일을 넘는 전체 보호기간 수요가 없음을 알립니다.','전체 필요량을7일 부분량으로 확정하지 않습니다.'),
('review-period','Review Period','Review=검토, Period=주기','재고 검토주기','재고를 점검하여 발주를 검토하는 주기입니다.','원본5일은 모의 참고값','운영 승인 검토주기와 별도로 표시합니다.','과거 생성 규칙을 운영 정책으로 자동 승인하지 않습니다.'),
('order-timing','Order Timing','Order=발주, Timing=시점','발주 검토 시점','안전재고 미달 또는 부족을 피하기 위해 역산한 검토 날짜입니다.','검토 발주일=목표 입고일−조달 소요일','최단 입고일·목표 입고일·이미 지난 기한을 함께 표시합니다.','과거 발주일은 오늘 실행할 소급 발주 지시가 아닙니다.'),
('reference-policy','Reference Policy','Reference=참고, Policy=정책','참고 정책','원본 생성 자료의 배수·검토주기 등 보존된 참고값입니다.','참고값과 승인 운영값을 구분','공급업체 후보 표에서 비교합니다.','팀 승인 없이 실제 발주 정책으로 사용하지 않습니다.'),
('supply-status','Supply Status','Supply=공급, Status=상태','공급 가능 상태','상품 및 공급업체 관계가 활성이고 공급 가능한지의 상태입니다.','차단·비활성 후보 제외','가용 재고와 조달 후보 판단에 사용합니다.','상태 변경 이력이 없으면 과거 상태를 완전히 재구성할 수 없습니다.')]
for id,en,words,ko,definition,formula,usage,limit in rows:
    if any(t['term_id']==id for t in terms):continue
    terms.append(dict(term_id=id,english=en,word_meanings=words,korean=ko,definition=definition,formula=formula,example='실제 상품·시나리오 수량과 날짜는40단계 저장 상세 표를 확인하세요. '+formula,project_usage=usage,interpretation=usage,limitations=limit,source='analysis_v4/inventory_analysis_v4.py 및 data/processed_v4/inventory_stage_40/inventory_stage_40_report_v4.md',aliases=[id] if id.isupper() else []))
from feedforecast.web_inventory import SCENARIOS
for code,label in SCENARIOS.items():
    if code=='BASE':continue
    if any(t['term_id']==code for t in terms):continue
    definitions={'RECEIPT_DELAY_1D':'정상 예정 입고를 달력1일 뒤에 반영합니다.','NO_FUTURE_RECEIPTS':'향후 예정 입고를 반영하지 않습니다.','OVERDUE_RECEIPTS_NEXT_DAY':'기한 경과 미입고 잔량을 기준일 다음 날 회수한다고 가정합니다.','OVERDUE_SHIPMENTS_UNSCHEDULED':'기한 경과 미출고의 다음 날 일정 확정 가정을 제외합니다.','SUM_INDEPENDENT':'신규 예측 주문과 기존 미출고 수요를 독립 합산합니다.','SUM_EMPIRICAL_DELIVERY':'관측된 주문→출고 소요일로 예측 주문 날짜를 이동한 뒤 기존 미출고와 합산합니다.'}
    terms.append(dict(term_id=code,english=code,korean=label,word_meanings='; '.join({'RECEIPT':'Receipt=입고','DELAY':'Delay=지연','1D':'1D=1일','NO':'No=없음','FUTURE':'Future=향후','RECEIPTS':'Receipts=입고','OVERDUE':'Overdue=기한 경과','NEXT':'Next=다음','DAY':'Day=날','SHIPMENTS':'Shipments=출고','UNSCHEDULED':'Unscheduled=미일정','SUM':'Sum=합','INDEPENDENT':'Independent=독립','EMPIRICAL':'Empirical=경험적','DELIVERY':'Delivery=납품·출고'}.get(w,w) for w in code.split('_')),definition=definitions[code],formula=definitions[code],example='수요 미충족량과 부족일은 선택 범위의 기존/신규 실제 결과에서 조회합니다.',project_usage='기존7개 시나리오 중 하나. 동일 예측·자료·기준일 비교.',interpretation='가정 간 민감도 비교이며 발생 확률이 아닙니다.',limitations='실제 입고·출고를 생성하지 않으며 관측 출고일 이동은7일 밖으로 나갈 수 있습니다.',source='analysis_v4/inventory_analysis_v4.py::SCENARIOS',aliases=[code]))
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8');print('전체 용어:',len(terms))
