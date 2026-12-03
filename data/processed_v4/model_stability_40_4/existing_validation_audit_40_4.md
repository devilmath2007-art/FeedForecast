# 기존 검증 조사 (신규 학습 전)

37-2 고정 모델은 train_demand_v4.csv 기준 2021-11-22~2025-11-20, 재학습 없이 평가 기준일360개(2025-11-20~2026-11-14), 대상2025-11-21~2026-11-21에서 향후7일 직접 예측했다. 최초 동일일 기준일은 엄격 규칙에 맞지 않지만 이번 여름/가을74개 기준일은 모두 학습 종료일보다 뒤다. 16_3_two_stage_rf_forecast.py, 16_additional_common.py, 16_1_extended_rf_forecast.py의 train_origins+7<=train_end 및 기존 검증 JSON을 확인했다.

고정 예측 원본 C:\PythonStudy\FeedForecast\data\processed_v4\two_stage_rf_farm_predictions_v4.csv, 상품 원본 C:\PythonStudy\FeedForecast\data\processed_v4\two_stage_rf_forecast_results_v4.csv, 모델 C:\PythonStudy\FeedForecast\data\processed_v4\additional_models_work_v4\two_stage_models. 과거 보존 해시와 개별 모델 설정/21변수/0.5를 대조했고 선택한 농가 합계가 원 상품 결과와 일치했다. A농가 139860행, 상품 13986행을 그대로 재사용한다. 이번 비교는 기존 평가 구간의 재분석이며 새로운 독립 평가가 아니다.

39-1 비교 시점은2025-12-15,2026-03-18,2026-06-19,2026-09-20(A 기준일까지/B 이전)이다. 이번 월초 학습 종료일들과 다르므로 중복이 아니다. 기존 모델 인벤토리의 정확히 같은 학습 범위/설정 모델은0개, 신규162개 필요. 운영용54개는 이번 과거 평가에 재대입하지 않는다. 기존 model_selection_report_v4.md, model_comparison_validation_v4.md, date_rule_revision_report_39_1.md도 보존한다.

평가월별 기준일수: [('2026-08', 25), ('2026-09', 24), ('2026-10', 25)]. 가설은 preregistered_plan_40_4.json에 학습/지표 계산 전에 기록했다. 고정모델 재학습은0회다.
