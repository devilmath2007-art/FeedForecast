# 데이터 전달 규약 — 41단계
## 입력
InputData: frames(테이블별 DataFrame), metadata(자료 확보/정책), data_id(SHA256), source(읽기 출처). 서비스는 입력을 복사하며 전달된 data_id를 믿고 캐시하지 않고 현재 표에서 재계산한다. 자료형은 기존 Oracle 스키마를 기준으로 변환하고 새 DB 컬럼을 만들지 않는다. NUMBER 정수 ID의 소수점, 날짜 형식, 필수 결측/중복/사업자 간 FK를 검증한다.

수요5표: farms, products, orders, order_items, farm_daily_consumptions. 재고는 Oracle22표 전체. 빈 표는 헤더 유지. 외부 데이터의 무주문일은 metadata로 수집 완료가 증명된 구간에서만 0이다. 소비량 누락은 0으로 대체하지 않고 공통 완료일을 앞당기거나 자료 부족을 반환한다. DRAFT/CANCELLED는 확정 주문으로 사용하지 않는다.

metadata 예시(테이블 컬럼이 아닌 호출 문맥):
```python
{
 'coverage': {
   'orders': {'complete_from':'2021-11-22','complete_through':'2026-11-21','incomplete_dates':[]},
   'consumption': {'complete_from':'2021-11-22','complete_through':'2026-11-21','incomplete_dates':[]}},
 'data_policy': {'order_sources':['SIMULATED'],'consumption_sources':['SIMULATED']},
 'inventory_coverage': {'complete_through':'2026-11-21','status_snapshot_assumption':True}
}
```
기본 CSV 입력의 마감 증빙은 V4 22표 원 해시 인증 및 V3 날짜 이동 검증 자료다. 파일이 다르면 마감을 임의 추론하지 않고 외부 수집기의 metadata를 요구한다. reference_policy의 발주 배수/검토5일은 원본 참고값이며 운영 승인 정책으로 격상하지 않는다.

## 날짜/모델
forecast_base_date는 필요한 주문·소비가 모든 농가·상품 조합에 연속 확보된 최신 완료일이다. 시스템 실행일과 다르다. 학습은 training_from <= training_to < forecast_base_date, 예측은 기준일+1..+7이다. 기준일 확정 관측은 특징에 포함하고 이후 실제 주문/소비는 prepare에서 제외한다. 기준일과 학습 종료일 동일은 거부한다.

현재 39-1 운영 모델의 특징21개 순서/float32/threshold0.5/7일/출처 정책을 그대로 검사한다. 운영 모델 버전과 입력 데이터 식별자는 별도 관리한다. 연구 전용 40-4 모델은 거부한다. 데이터의 사업자·상품을 모델 매핑이 지원하지 않으면 자동 학습 없이 MODEL_UNAVAILABLE.

## 공통 결과
AnalysisResult: status, operation, run_id, data_id, forecast_base_date, forecast_start/end, model_name/version, training_to, data, unit, policies, warnings, missing, elapsed_seconds, error. 단위는 기본 kg. `_runtime`은 요청 내부 컨텍스트이며 JSON에 포함하지 않는다. 위험/발주를 이어 호출할 때 Python 결과 객체를 그대로 전달한다. JSON만으로 내부 컨텍스트를 재구성하는 API는 이번 범위에 없다.

상태: OK 정상, WARNING 계산 완료와 가정 경고, PARTIAL 부분 발주 산정, DATA_INSUFFICIENT 필수 자료 부족, MODEL_UNAVAILABLE 모델/특징 불일치, INVALID_INPUT 입력 오류, FAILED 예상 외 실행 실패. succeeded는 앞의 세 상태만 True다. 오류는 code/message/details를 반환하고 0kg 정상 결과로 숨기지 않는다.

to_dict는 DataFrame을 records로, 날짜를 ISO로, NaN/NaT/무한대를 JSON null로 변환한다. 미확정 최종 발주량은 null이며 0으로 대체하지 않는다. 기본 서비스는 반환만 하며 CSV/JSON/그래프는 명시 출력 기능이다.

## 재고/발주 정책
BASE는 확정 미출고와 신규 예측의 MAX. 나머지6 시나리오를 별도 반환한다. LOT FEFO는 분석 가정, 유통기한 당일까지 사용, 입고가 당일 수요보다 먼저, 지연 미입고 BASE 제외, 입고 예정 LOT의 실제 유통기한은 미확보다. 공급 차질 위험과 정보 부족은 별도 표시한다. 안전재고 미달과 물리적 수요 미충족도 구분한다.
보호기간 전체가 7일을 넘거나 검토주기/발주단위/MOQ 미확정이면 final_recommended_qty_kg는 NaN(null)이고 PARTIAL이다. 과거 기준일 분석은 오늘 발주 지시가 아니다. 실제 발주는 생성하지 않는다.

## 평가
business_id/product_id/origin_date/forecast_date/horizon_day가 정확히 대응해야 한다. 농가 단위는 양쪽 farm_id 필수. 동일 모델 키 중복/7일 누락/미확정 미래 실제값을 거부한다. 상품 지표를 먼저 산정한 동일 비중 macro, 모든 상품 사례 micro, 상품을 먼저 합산한 사업자 지표를 구분한다. WAPE 실제합0이면 정의 불가 null. 분류 성능은 order_probability가 있을 때만 별도 반환하고 모델을 자동 재학습하지 않는다.
