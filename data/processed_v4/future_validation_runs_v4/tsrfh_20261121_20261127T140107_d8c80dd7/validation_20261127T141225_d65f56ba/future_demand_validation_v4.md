# 39단계 최종 검증 결과

| check | status | detail |
| --- | --- | --- |
| 동적 완료일/월말/연말/윤년 2026-11-21 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2026-11-21 | PASS |  |
| 동적 완료일/월말/연말/윤년 2026-11-27 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2026-11-27 | PASS |  |
| 동적 완료일/월말/연말/윤년 2026-12-01 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2026-12-01 | PASS |  |
| 동적 완료일/월말/연말/윤년 2027-01-15 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2027-01-15 | PASS |  |
| 동적 완료일/월말/연말/윤년 2026-04-30 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2026-04-30 | PASS |  |
| 동적 완료일/월말/연말/윤년 2026-12-31 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2026-12-31 | PASS |  |
| 동적 완료일/월말/연말/윤년 2028-02-28 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2028-02-28 | PASS |  |
| 동적 완료일/월말/연말/윤년 2028-02-29 | PASS |  |
| 마지막 주문 사건과 수집 완료일 구분 2028-02-29 | PASS |  |
| 주문 완료일이 짧으면 공통 종료일 조정 | PASS |  |
| 소비 완료일이 짧으면 공통 종료일 조정 | PASS |  |
| 미완료 날짜 제외 | PASS |  |
| 소비 마지막 날 누락은 관측0이 아님 | PASS |  |
| 내부 결측 뒤 자료를 조용히 접합하지 않음 | PASS |  |
| 완료 근거 없으면 확정 거부 | PASS | {'status': 'COMPLETENESS_UNKNOWN', 'message': 'orders 수집 완료 범위 없음', 'details': {}} |
| 소비 중복 거부 | PASS | {'status': 'DUPLICATE_CONSUMPTION', 'message': '소비 날짜/농가/상품 중복', 'details': {}} |
| 주문 PK 중복 거부 | PASS | {'status': 'DUPLICATE_OR_NULL_ID', 'message': 'orders ID 중복/NULL', 'details': {}} |
| 동일 날짜 복수 주문은 한 사건으로 합산 | PASS |  |
| 최소 이력 미확보 거부 | PASS | {'status': 'INSUFFICIENT_HISTORY', 'message': '최소 30일의 연속 확인 자료가 필요합니다.', 'details': {}} |
| 미완료 미래 as-of 거부 | PASS | {'status': 'REQUESTED_DATE_NOT_COMPLETE', 'message': '요청 기준일은 공통 완료 구간에 있어야 합니다.', 'details': {'start': '2026-11-17', 'latest_complete': '2027-01-15', 'requested': '2027-01-16'}} |
| 사업자별 완료일 최소 공통 적용 | PASS |  |
| 농가/상품별 완료일 최소 공통 적용 | PASS |  |
| 현재 인증 V4 최신 완료일 | PASS |  |
| 운영용/평가용 모델 경로 분리 | PASS |  |
| 실제 전체 자료 학습 종료 | PASS |  |
| 54 고정 아닌 실제 범위 모델 수 | PASS |  |
| 모든 저장/재로딩 프로브 | PASS |  |
| 재학습 없는 반복 저장 모델 예측 | PASS |  |
| 학습일보다 과거 기준일 모델 거부 | PASS | {'status': 'MODEL_TRAINED_AFTER_BASE', 'message': '모델 학습 종료일 이후가 아닌 요청 기준일에는 이 모델을 사용할 수 없습니다.', 'details': {'training_to': '2026-11-21', 'forecast_base_date': '2026-11-20'}} |
| 신규 상품은 다른 모델 대용 안 함 | PASS | {'status': 'MODEL_RETRAIN_REQUIRED', 'message': '신규 사업자/상품 모델이 없습니다. 다른 상품 모델을 대용하지 않습니다.', 'details': {'missing_pairs': [(1, 1026)]}} |
| 미래 주문/소비 변조와 삭제 전후 예측 불변 | PASS |  |
| 새 완료일에도 코드/재학습 없이 기준일 변경 | PASS |  |
| 일반 예측 모델 파일/포인터 불변 | PASS |  |
| 설명변수 순서/계약 불일치 거부 | PASS | {'status': 'FEATURE_CONTRACT_MISMATCH', 'message': '운영 모델 특징/자료형/기준값 불일치', 'details': {}} |
| Hard 0.5 수식 | PASS |  |
| 예측 NaN/음수/범위/행 수 | PASS |  |
| 농가→사업자상품 합계 독립 대조 | PASS |  |
| 일별→주간 합계 독립 대조 | PASS |  |
| 실제 없는 미래 정확도 미계산 | PASS |  |
| Oracle 날짜 충돌 정직하게 차단 | PASS |  |
| 재실행 버전/기준일별 이전 결과 보존 | PASS |  |
| 모든 기존 입력/평가 모델/OracleCSV/ZIP 보존 | PASS | 565개 파일 |

49개 실행 검증 통과. 일반 predict에서 fit를 강제로 금지한 채 검증했고 평가 모델/원본은 불변이다. Oracle 저장 상태는 BLOCKED_TRAINING_TO_EQUALS_FORECAST_BASE_DATE로 별도 차단했으며 날짜를 허위로 수정하지 않았다. 미래 실제값이 없어 새 정확도는 미계산이다. 날짜 fixture는 메모리 전용이며 새로운 운영 모의 거래를 만들지 않았다.
