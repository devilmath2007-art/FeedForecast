# 39-1 실행 검증

| check | status | detail |
| --- | --- | --- |
| 동적 기준일/엄격 학습/7일 2026-11-21 | PASS |  |
| 동적 기준일/엄격 학습/7일 2026-12-01 | PASS |  |
| 동적 기준일/엄격 학습/7일 2026-04-30 | PASS |  |
| 동적 기준일/엄격 학습/7일 2026-12-31 | PASS |  |
| 동적 기준일/엄격 학습/7일 2028-02-28 | PASS |  |
| 동적 기준일/엄격 학습/7일 2028-02-29 | PASS |  |
| 수집 마감과 마지막 주문 사건 구분 | PASS |  |
| 기준일 미확정은 마지막 확정일로 이동 | PASS |  |
| 전날 미확정은 학습에서 제외/연속 완료일 축소 | PASS |  |
| 미확정 뒤 기준일 강제 지정 거부 | PASS | {'status': 'REQUESTED_DATE_NOT_COMPLETE', 'message': '요청 기준일은 공통 완료 구간에 있어야 합니다.', 'details': {'start': '2026-10-03', 'latest_complete': '2026-11-29', 'requested': '2026-12-01'}} |
| 확정 근거 없는 입력 거부 | PASS | {'status': 'COMPLETENESS_UNKNOWN', 'message': 'orders 수집 완료 범위 없음', 'details': {}} |
| 소비 누락을 0으로 간주하지 않음 | PASS |  |
| 확정 무주문일은 실제 0인 조밀 주문 입력 | PASS |  |
| 학습 30일 이력+7일 정답 부족 | PASS | {'status': 'INSUFFICIENT_TRAINING_TARGETS', 'message': '기준일 이전 확정 이력과 7일 학습 정답이 부족합니다.', 'details': {}} |
| 중복 주문 PK 거부 | PASS | {'status': 'DUPLICATE_OR_NULL_ID', 'message': 'orders ID 중복/NULL', 'details': {}} |
| 기준일/예측기간 유지 | PASS |  |
| 실제 학습 범위/목표/메타데이터 일치 | PASS |  |
| 새 54개 모델과 버전 분리 | PASS |  |
| 특징/자료형/설정/임계값 유지 | PASS |  |
| 모든 모델 저장 재로딩 일치 | PASS |  |
| 학습 데이터만 제한/원본 보존 | PASS |  |
| 기준일 자료 변조는 학습 입력에 미반영 | PASS |  |
| 기준일 확정 소비는 예측 특징에 실제 반영 | PASS |  |
| 기준일 주문량은 lag_1에 유지 | PASS |  |
| 재학습 없는 반복 예측 일치 | PASS |  |
| 기존 동일일 학습 모델 사용 차단 | PASS | {'status': 'MODEL_DATE_RULE_VIOLATION', 'message': '운영 모델은 training_to < forecast_base_date를 만족해야 합니다.', 'details': {'training_to': '2026-11-21', 'forecast_base_date': '2026-11-21'}} |
| 신규 모델도 학습 종료일과 같은 기준일 거부 | PASS | {'status': 'MODEL_DATE_RULE_VIOLATION', 'message': '운영 모델은 training_to < forecast_base_date를 만족해야 합니다.', 'details': {'training_to': '2026-11-20', 'forecast_base_date': '2026-11-20'}} |
| 미래 자료 변조/삭제 전후 예측 불변 | PASS |  |
| 12월1일 새 완료일 저장 모델 재사용/12월2~8일 예측 | PASS |  |
| 예측 중 저장 모델/포인터 불변 | PASS |  |
| 농가/상품 행 수 동적 검증 | PASS |  |
| 예측일은 기준일 다음 날부터 연속7일 | PASS |  |
| 미래 실제량 없는 신규 정확도 미계산 | PASS |  |
| 예측 NaN/음수 없음 | PASS |  |
| 중복/연속7일 검증 | PASS |  |
| Hard 임계값 0.5 실제 적용 | PASS |  |
| 농가→상품/일별→주간 합계 | PASS |  |
| 실제 날짜 호환성/실제 적재와 구분 | PASS |  |
| 사전 선정 시점/전체 상품/동일 대상 대응 검증 | PASS |  |
| A/B 동일 실제값 및 대상일 | PASS |  |
| 과거 비교 실제량과 기존 V4 일별 수요 일치 | PASS |  |
| 대응 검증 모델 수/범위 | PASS |  |
| 과거 2025-12-15 A 실제 학습 상한 | PASS |  |
| 과거 2025-12-15 B 실제 학습 상한 | PASS |  |
| 과거 2026-03-18 A 실제 학습 상한 | PASS |  |
| 과거 2026-03-18 B 실제 학습 상한 | PASS |  |
| 과거 2026-06-19 A 실제 학습 상한 | PASS |  |
| 과거 2026-06-19 B 실제 학습 상한 | PASS |  |
| 과거 2026-09-20 A 실제 학습 상한 | PASS |  |
| 과거 2026-09-20 B 실제 학습 상한 | PASS |  |
| 연구용 A 모델의 운영 경로 사용 차단 | PASS | {'status': 'RESEARCH_ONLY', 'message': '검증용 모델은 운영 예측에 사용하지 않습니다.', 'details': {}} |
| 기존 데이터/39모델/결과/보고서/ZIP 해시 보존 | PASS | 758 |
| 비교 그래프8개 생성 | PASS |  |
| 그래프 PNG 무결성 | PASS |  |

실제 Oracle 접속·적재·최종 DDL 검증은 미실시. 모든 날짜 fixture는 메모리 전용. 기존 39단계 결과를 수정하지 않았다.
