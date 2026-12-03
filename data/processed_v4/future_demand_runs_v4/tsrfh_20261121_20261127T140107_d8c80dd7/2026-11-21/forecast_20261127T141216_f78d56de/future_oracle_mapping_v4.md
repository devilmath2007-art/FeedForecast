# Oracle 연동 대응 검토 (실제 적재 미실시)

기존 model_code RANDOM_FOREST와 세부 구현명 TWO_STAGE_RF_HARD를 구분한다. forecast_runs.applied_model_version은 TWO_STAGE_RF_HARD@tsrfh_20261121_20261127T140107_d8c80dd7, config_id는 상품의 기존 RANDOM_FOREST 설정을 참조한다. forecast_base_date=2026-11-21, training_from=2021-11-22, training_to=2026-11-21, applied_horizon_days=7다. 원본 테이블/컬럼/설정을 바꾸지 않았다.

상태: **BLOCKED_TRAINING_TO_EQUALS_FORECAST_BASE_DATE**.

HWP는 학습 종료일이 예측 기준일보다 이전(training_to < forecast_base_date)이어야 한다. 이번 최초 운영 학습은 승인대로 기준일까지 전체 정답을 사용하므로 두 날짜가 같다. Python 직접 예측에서는 미래 목표값을 사용한 것이 아니지만, 기존 Oracle 날짜 규칙에는 충돌한다. 날짜를 하루 앞/뒤로 허위 조정하지 않았고 INSERT용 실행을 하지 않는다.

대응안: (1) 최초 결과를 외부 CSV로 유지하고 Oracle run 저장은 보류한다. (2) 실제 새 완료일이 추가된 후 이 저장 모델로 예측하면 training_to가 새 기준일보다 자연히 과거가 된다. (3) 동일 기준일 적재가 반드시 필요하면 학습을 전날까지만 한 별도 버전을 승인받아 만들거나 팀이 규칙을 재검토해야 한다. 이번에는 대체 재학습/규칙 변경을 하지 않는다.

forecast_results는 각 product/config의 실제 run_id가 생긴 뒤 날짜와 합산 수량을 대응한다. run_id를 임의 생성하지 않는다. 최종 저장 정밀도는 NUMBER(12,2)에 맞춰 HALF_UP 2자리로 변환하되 내부 예측·집계는 반올림하지 않는다. 운영 버전의 미래 실제량이 없으므로 evaluation_mae/rmse는 NULL이며 과거 평가 모델 점수를 운영 버전의 독립 평가처럼 입력하지 않는다.
