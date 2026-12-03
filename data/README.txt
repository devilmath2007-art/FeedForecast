한우 사료 유통 통합 더미 데이터 V2 — 2018-01-01~2022-12-31
목적: 5.2 AI 분석 및 예측, 재고 및 발주 추천 학습용. 실제 거래 자료가 아님.
original: 이전 5년치 생성 파일 그대로 보존. reference: 사용자 제공 CSV 2개와 XLSX 보존. XLSX는 기존 개체별 가상 자료의 참고본으로 이번 시뮬레이션에서 독립 실측 자료로 사용하지 않음.
실제 근거: 전국 고기소용 월별 배합사료 생산량 상대지수(기존 original/source_monthly_index.csv). 개체별 급여 자료도 합성 자료임. 원본 농가 주문량과 날짜는 변경하지 않음. 기상자료 미반영.
추가 가정: 3개 사업자, 각 10개 농가(기존 농가 ID 순서로 순환 배정), 상품별 2개 가상 공급업체 공유. 기본 납기 볏짚 3/5일, 배합사료 2/4일, 사일리지 4/6일. 주말 포함 달력일. 납품 지연 확률 22%, 분할 입고 확률 12%, 공급업체 2 선택 확률 20%. 주문 요청 출고일 0/1/2일 후. 출고는 요청일 이후 가능한 재고만큼 오래된 LOT부터 차감, 미출고는 이월. 초기 재고 8/9/7일분, 안전재고 2/2/3일분. 초기 설정은 최초 30일 평균을 사용한 시뮬레이션 준비용 가정(실제 예측 평가에 사용하지 말 것). 이후 발주 정책은 그날까지 최근 28일 주문량과 재고 포지션(재고+미입고-미출고) 기준, 발주점 이하이면 납기+5일 수요+안전재고까지 보충. 발주 단위 1000/2000/2000kg. 모든 수량 kg, 사일리지는 원물 기준. 유통기한/가격/비용/창고 용량/반품/취소/공급 한도는 미모형화. LOT은 제조번호가 아니라 가상 입고 단위이며 실물 보관 적합성은 검증하지 않음.

integrated 폴더 파일
businesses.csv 사업자 기준정보
farms.csv 사업자 배정 농가 (original의 농가 정보 유지)
products.csv 상품 기준정보
suppliers.csv 공급업체 기준정보
supplier_products.csv 공급업체-상품별 납기/최소 발주 배수
inventory_policy.csv 사업자-상품별 초기재고, 안전재고 및 정책
customer_orders.csv 주문 원본 기반 건별 주문/요청 출고일/기말 처리상태
purchase_orders.csv 발주 및 예정 입고일/기말 상태
receipts.csv 실제(시뮬레이션) 입고 이력, 발주 ID 연결
shipments.csv 출고 상세, 주문 ID 및 LOT ID 연결 (한 주문 여러 행 가능)
lots.csv 초기/입고 LOT
stock_movements.csv 수량 증감 원장 (초기 양수, 입고 양수, 출고 음수)
daily_inventory.csv 5년간 사업자-상품별 일별 재고 및 미처리량, 안전재고 미달
current_inventory.csv 2022-12-31 업무 마감 기준 재고 스냅샷
expected_receipts.csv 동일 시점 미입고 잔량 및 약속일, 기한 경과 표시. 과거 약속일은 재확인 필요.
expected_shipments.csv 동일 시점 미출고 잔량 및 요청일, 기한 경과 표시. 기한 경과분은 별도 우선 처리 필요.
daily_demand.csv 5년간 사업자-상품별 주문량(예측 대상) 및 출고량(비교 대상), 주문 없는 날 0 포함
monthly_transactions.csv 일별 자료의 월별 합계
validation.txt 정합성 검증 결과

학습 순서: original/monthly_consumption.csv 및 daily_consumption.csv로 소비 분석, integrated/daily_demand.csv로 사업자별 주문 예측, daily_inventory.csv로 재고 분석, current_inventory.csv와 expected_*로 미래 7일 예상 재고 계산. 고객/발주 상태 및 잔량은 2022-12-31 기준이므로 과거 날짜 모델 학습에 그대로 사용하면 미래 정보 누출 가능. 과거 시점 분석에는 해당 날짜까지 발생한 거래와 daily_inventory만 사용. 예측값 및 MAE/RMSE는 향후 직접 구현할 결과이므로 미생성.
Oracle 적재: 이 CSV는 논리적 교환용 구조. 팀의 실제 테이블 PK/FK/헤더-상세 구조로 매핑 필요. 집계/스냅샷 파일까지 전부 테이블로 적재할 필요 없음. 기존 original 파일과 integrated 주문을 중복 적재하지 말 것. 테스트 DB 전용.
재현: Python + pandas + numpy, python generate_supply.py (난수 seed 20261126). 원본 폴더 유지. 모든 CSV UTF-8 BOM. validation.txt 검증 결과 참고. 실제 예측 성능이 아니라 합성 환경에서의 실험 성능만 평가 가능.
