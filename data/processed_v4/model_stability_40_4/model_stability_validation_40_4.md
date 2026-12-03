# 40-4 검증

| check | status |
| --- | --- |
| 74개 자동 기준일과2방식 상품행수 | PASS |
| 동일키 중복없음 | PASS |
| 월경계 안의7일/기준일 이후 | PASS |
| 예측 음수/NaN/inf 없음 | PASS |
| A/B동일키 실제값 | PASS |
| 독립 sklearn 지표 2026-08 A | PASS |
| 독립 sklearn 지표 2026-08 B | PASS |
| 독립 sklearn 지표 2026-09 A | PASS |
| 독립 sklearn 지표 2026-09 B | PASS |
| 독립 sklearn 지표 2026-10 A | PASS |
| 독립 sklearn 지표 2026-10 B | PASS |
| 기존V4 실제일수요 일치 | PASS |
| 농가 HARD0.5 | PASS |
| 농가→상품합계 | PASS |
| 미래삭제변조/동일최신특징/고정원본재현 | PASS |
| 실제학습상한/월중모델고정 2026-08 | PASS |
| 기존설정유지 2026-08 | PASS |
| 실제학습상한/월중모델고정 2026-09 | PASS |
| 기존설정유지 2026-09 | PASS |
| 실제학습상한/월중모델고정 2026-10 | PASS |
| 기존설정유지 2026-10 | PASS |
| 운영/검증 모델 경로 분리 | PASS |
| 기존파일 SHA 보존 | PASS |
| 독립 텐서 pooled 상품평균5지표 A | PASS |
| 월별 단순평균과 pooled 구분 A simple_mean_3_months_product_macro_mean | PASS |
| 월별 단순평균과 pooled 구분 A simple_mean_3_months_all_product_cases_micro | PASS |
| 독립 텐서 pooled 상품평균5지표 B | PASS |
| 월별 단순평균과 pooled 구분 B simple_mean_3_months_product_macro_mean | PASS |
| 월별 단순평균과 pooled 구분 B simple_mean_3_months_all_product_cases_micro | PASS |
| 상위 합산 후 지표 독립 대조 A business 1 | PASS |
| 상위 합산 후 지표 독립 대조 A business 2 | PASS |
| 상위 합산 후 지표 독립 대조 A business 3 | PASS |
| 상위 합산 후 지표 독립 대조 B business 1 | PASS |
| 상위 합산 후 지표 독립 대조 B business 2 | PASS |
| 상위 합산 후 지표 독립 대조 B business 3 | PASS |
| 상위 합산 후 지표 독립 대조 A feed_type 배합사료 | PASS |
| 상위 합산 후 지표 독립 대조 A feed_type 볏짚 | PASS |
| 상위 합산 후 지표 독립 대조 A feed_type 옥수수 사일리지 | PASS |
| 상위 합산 후 지표 독립 대조 B feed_type 배합사료 | PASS |
| 상위 합산 후 지표 독립 대조 B feed_type 볏짚 | PASS |
| 상위 합산 후 지표 독립 대조 B feed_type 옥수수 사일리지 | PASS |
| 상위 합산 후 지표 독립 대조 A stage EARLY_FATTENING | PASS |
| 상위 합산 후 지표 독립 대조 A stage GROWING | PASS |
| 상위 합산 후 지표 독립 대조 A stage LATE_FATTENING | PASS |
| 상위 합산 후 지표 독립 대조 B stage EARLY_FATTENING | PASS |
| 상위 합산 후 지표 독립 대조 B stage GROWING | PASS |
| 상위 합산 후 지표 독립 대조 B stage LATE_FATTENING | PASS |
| 분류 혼동행렬/확률독립계산 A | PASS |
| 동일 양수 표본 수량회귀 독립계산 A | PASS |
| 분류 혼동행렬/확률독립계산 B | PASS |
| 동일 양수 표본 수량회귀 독립계산 B | PASS |
| WAPE분모0정의불가 | PASS |
| 층화 부트스트랩 설정/40개 구간 | PASS |
| 요구17개 산출물 존재 | PASS |
| 신규162모델 파일 | PASS |
| 17그래프 존재 | PASS |
| PNG무결성/흰배경 40_4_01_expanding_windows.png | PASS |
| PNG무결성/흰배경 40_4_02_MAE.png | PASS |
| PNG무결성/흰배경 40_4_03_RMSE.png | PASS |
| PNG무결성/흰배경 40_4_04_MAE_7days.png | PASS |
| PNG무결성/흰배경 40_4_05_Bias.png | PASS |
| PNG무결성/흰배경 40_4_06_WAPE.png | PASS |
| PNG무결성/흰배경 40_4_07_temporal_errors.png | PASS |
| PNG무결성/흰배경 40_4_08_business.png | PASS |
| PNG무결성/흰배경 40_4_09_feed_type.png | PASS |
| PNG무결성/흰배경 40_4_10_stage.png | PASS |
| PNG무결성/흰배경 40_4_11_product_effects.png | PASS |
| PNG무결성/흰배경 40_4_12_classification.png | PASS |
| PNG무결성/흰배경 40_4_13_conditional_regression.png | PASS |
| PNG무결성/흰배경 40_4_14_importance.png | PASS |
| PNG무결성/흰배경 40_4_15_bootstrap.png | PASS |
| PNG무결성/흰배경 40_4_16_examples.png | PASS |
| PNG무결성/흰배경 40_4_17_execution.png | PASS |
| CSV UTF-8 BOM/한글 대체문자 없음 | PASS |
| 기존2003파일 최종보존 | PASS |

{
  "status": "PASS",
  "checks": 75,
  "failed": 0,
  "protected_files": 2003,
  "product_rows": 27972,
  "farm_rows": 279720,
  "new_models": 162,
  "operating_models_changed": false,
  "monthly_prediction_fits": 0,
  "additional_independent_check_seconds": 5.016
}

통계구간은 기존 탐색자료의 조건부 결과이며 실제 드리프트나 운영 효과를 검증한 것이 아니다.
