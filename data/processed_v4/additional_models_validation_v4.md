# 37-2~37-4 검증 결과

| check | status | detail |
| --- | --- | --- |
| 예측 기준일 이후 주문 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 예측 기준일 이후 소비 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 미래 사육 두수 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 미래 실제 출고/수령 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 학습 종료 이후 정답 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 미래 변조/삭제 특징·예측 불변 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| Hybrid 학습 기준일 잔차 순서 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 분류에서 미래 실제 발생 미사용 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 추정 상대 재고와 관측값 구분 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 기존 평가 날짜/키/실제량 일치 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 예측 결측/음수/중복 없음 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 평가 지표 독립 재계산 | PASS | 학습·예측 함수 경계 검사 및 저장 결과 대조. 상세 단계별 validation JSON 참조. |
| 기존 파일 해시 보존 | PASS | 309개 파일 |
| 절대 농가 재고/소진일 확인 | NOT_IDENTIFIABLE | 초기 보유량/실제 수령일/보고 잔량 없음: 조건부 상대 기준점 시나리오와 구분 |

실제 모델/상대 시나리오의 검증과 식별 불가능한 절대 재고를 구분했다. 명시한 가정 아래 평가하며 실제 Oracle 적재는 수행하지 않았다.

## 추가 독립 재검산

| check | status | detail |
| --- | --- | --- |
| two_stage_rf 지표 독립 재계산 | PASS | 54개 사업자/상품/모형 지표 |
| hybrid 지표 독립 재계산 | PASS | 27개 사업자/상품/모형 지표 |
| farm_stock_depletion 지표 독립 재계산 | PASS | 27개 사업자/상품/모형 지표 |
| 분류 혼동행렬 독립 재계산 | PASS |  |
| 분류 Brier 독립 재계산 | PASS |  |
| 0.5 hard gate/expected 식 | PASS |  |
| TWO_STAGE_RF_HARD 농가 합계 독립 대조 | PASS |  |
| TWO_STAGE_RF_EXPECTED 농가 합계 독립 대조 | PASS |  |
| Hybrid 최종식 | PASS |  |
| Hybrid 농가 합계 독립 대조 | PASS |  |
| 신규 모델 수 및 기존 RF 재학습 없음 | PASS | [27, 27, 27] |
| two_stage_rf_training_runs_v4.csv 고정 설정 | PASS |  |
| hybrid_training_runs_v4.csv 고정 설정 | PASS |  |
| 기존 파일 SHA-256 | PASS | 309개 원본/분석/OracleCSV/ZIP 보존 |
