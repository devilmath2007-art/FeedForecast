# V4 37-2~37-4 실제 분석 결과

## 범위와 구조

기존 37-1 RF 108개는 재학습하지 않았다. 새 학습은 분류 27개+양수 조건부 회귀 27개+Hybrid 잔차 회귀 27개다. 사업자/상품마다 농가 10곳 표본을 합쳤고 같은 train/test/360기준일/향후7일/최종27상품을 유지했다. 트리100, max_depth12, min_samples_leaf5, seed42, n_jobs=-1을 고정했다. 분류기는 기본 gini, class_weight=None이며 회귀는 squared_error다. 임계값은 0.5로 고정하고 튜닝하지 않았다.

RF-B의 21개 변수 lag_1, lag_3, lag_7, lag_14, lag_30, ma7, ma14, ma30, std7, std30, day_of_week, horizon_day, order_interval_mean, order_interval_std, days_since_order, recent_5_order_mean, target_cycle_position, consumption_ma7, consumption_ma30, consumption_std30, consumption_since_order를 공통 캐시에 1회 계산했다. 벡터화 어댑터는 기존 정의와 모든 조합의 대표 학습/평가 기준일에서 수치 대조했고 예측용 Farm Cycle B는 기존 저장 예측 전체와 1e-8kg 내 일치했다. 두수 5변수는 넣지 않았다. 이는 이번 고정 비교의 선택이며 두수의 일반적 무용성을 뜻하지 않는다.

분류 학습 총 2691360행, 양수 회귀 총 449142행, Hybrid 총 2691360행이다. 그룹별 행 수/설정/학습초는 각 training_runs CSV에 있다. 분류/조건부 회귀 누적 학습·모델 저장 238.404초, Hybrid 268.706초. 단계 전체 실제 경과초는 validation JSON에 기록했다. 캐시/모델 체크포인트를 저장하여 완료된 모델을 다시 학습하지 않는다.

단계별 실제 경과 시간(마지막 보고서/목록 기록 직전까지):

| stage | elapsed_seconds |
| --- | --- |
| two_stage_rf | 332.703000 |
| hybrid | 301.657000 |
| farm_stock_depletion | 105.750000 |

## 같은 최종 단위 지표(kg, 상품별 동일 비중 평균)

| model | MAE | RMSE | MAE_7days | Bias |
| --- | --- | --- | --- | --- |
| Random Forest | 478.643307 | 622.209224 | 683.351662 | -0.500169 |
| RF-A | 80.460517 | 139.916873 | 307.812984 | -6.352888 |
| RF-B | 63.459437 | 112.097427 | 240.038678 | -2.244639 |
| RF-C | 68.859891 | 118.309375 | 264.826818 | -4.825551 |
| Farm Cycle B | 108.405896 | 170.521814 | 401.903575 | -0.456994 |
| TWO_STAGE_RF_HARD | 63.240507 | 111.309765 | 237.635806 | -2.292473 |
| TWO_STAGE_RF_EXPECTED | 95.355906 | 136.281501 | 240.832530 | -2.763261 |
| HYBRID_FARM_CYCLE_RF | 63.980166 | 110.343646 | 236.275787 | 0.375456 |
| RELATIVE_STOCK_THRESHOLD_PROXY | 1104.810571 | 1443.638499 | 2625.588749 | -344.369068 |

차이=신규−기준이며 음수는 오차 감소다. 성능 변화는 다음과 같고 악화도 그대로 보고한다.

| new_model | reference | MAE_difference | MAE_7days_difference |
| --- | --- | --- | --- |
| TWO_STAGE_RF_HARD | RF-B | -0.218930 | -2.402872 |
| TWO_STAGE_RF_EXPECTED | RF-B | 31.896469 | 0.793853 |
| HYBRID_FARM_CYCLE_RF | Farm Cycle B | -44.425730 | -165.627787 |
| HYBRID_FARM_CYCLE_RF | RF-B | 0.520729 | -3.762890 |

## 37-2 분류와 조건부 회귀

분류 타깃은 농가별 대상일 실제 양수 주문 여부다. 조건부 회귀는 학습 구간 양수량만 학습하되 평가에서는 실제 발생 여부와 관계없이 모든 행에 수량을 산출한다. HARD는 예측확률>=0.5에서 조건부량, EXPECTED는 확률×조건부량이다. 두 방식은 같은 모델을 공유한다.

다음은 최종 사업자/상품 주문 발생률이 아니라 **농가·상품·기준일·예측일의 680400개 평가 사례** 기준이다. 서로 겹치는 7일 및 성장 단계 주문은 독립 사례가 아니다.

| scope | product_id | business_id | rows | Accuracy | Precision | Recall | F1 | Brier | actual_order_rate | always_no_order_Accuracy | TN | FP | FN | TP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_farm_forecast_cases | ALL | ALL | 680400 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.000647 | 0.166865 | 0.833135 | 566865 | 0 | 0 | 113535 |

| component | feature | importance |
| --- | --- | --- |
| classifier | target_cycle_position | 0.893956 |
| classifier | horizon_day | 0.038829 |
| classifier | order_interval_mean | 0.012257 |
| classifier | day_of_week | 0.009977 |
| classifier | days_since_order | 0.007968 |
| classifier | consumption_since_order | 0.005069 |
| positive_regressor | recent_5_order_mean | 0.589421 |
| positive_regressor | consumption_ma7 | 0.183291 |
| positive_regressor | std7 | 0.171368 |
| positive_regressor | order_interval_mean | 0.016396 |
| positive_regressor | consumption_since_order | 0.010876 |
| positive_regressor | std30 | 0.009059 |

발생 분리의 효과는 위 RF-B 대비 HARD/EXPECTED 오차와 paired_block_bootstrap 표에서 판단한다. HARD의 작은 점 추정 차이를 일반적인 개선으로 단정하지 않고 블록 신뢰구간을 함께 본다. EXPECTED는 발생일 확률이 1보다 작을 때 조건부량을 줄이고 무주문일에도 작은 양수 예측을 만들 수 있어 이번에는 HARD보다 MAE가 크다. 높은 분류 정확도는 고정 주문 주기와 주기 위치 변수가 직접 연결된 모의 특성을 반영한다. 무주문 기준 Accuracy도 함께 제공하여 클래스 불균형을 구분한다.

## 37-3 Hybrid

학습 구간의 각 기준일에 그때까지의 주문·소비만으로 Farm Cycle B 7일 예측을 생성하고 actual−baseline 잔차를 정답으로 삼았다. 미래 실제 주문 여부/소비로 기준 예측이나 잔차를 보정하지 않는다. 21변수+기준 예상량+기준 예상 발생 여부(주기 일정)를 쓰며 final=MAX(0,baseline+RF residual)다.

| model | rows | underprediction_cases | overprediction_cases | total_underprediction_kg | total_overprediction_kg | zero_actual_cases | positive_prediction_on_zero_cases | positive_prediction_on_zero_kg |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Farm Cycle B | 680400 | 55763 | 57772 | 5535011.232667 | 5503917.329000 | 566865 | 0 | 0.000000 |
| HYBRID_FARM_CYCLE_RF | 680400 | 53309 | 337583 | 3223466.399884 | 3249012.452533 | 566865 | 277357 | 17322.611641 |

기준 예상량이 0이고 실제 주문도 없는 사례에 새 양수 보정을 도입한 건수 277357, 그 합계 17322.611641kg이다(중복 기준일 사례 합계, 고유 거래량 아님). 음수 최종값을 0으로 제한한 사례 117864개다.

| feature | importance |
| --- | --- |
| consumption_ma7 | 0.264915 |
| consumption_std30 | 0.199347 |
| consumption_ma30 | 0.112954 |
| cycle_b_forecast_kg | 0.107405 |
| ma30 | 0.085785 |
| std30 | 0.063968 |
| recent_5_order_mean | 0.048815 |
| std7 | 0.025683 |

사업자/상품·성장 단계·기존 사료 비교는 grouped_metrics CSV에 있다. 상위 단위는 실제량/예측량을 먼저 합한 뒤 MAE/RMSE/주간합 오차를 재계산했으며 상품 MAE를 더하지 않았다.

## 짝지은 통계적 검토

신규−기준 오차 차이, 음수는 감소다. 360개 기준일의 상품 평균 오차 차이에 7일 원형 이동블록 부트스트랩 1000회, seed42를 적용했다. 겹치는 예측일의 시간 의존성을 일부 반영하고 같은 날짜의 상품 상관을 유지했다. 블록7일 선택과 반복 탐색 구간/모의 생성의 한계로 독립 최종 검증이나 인과 검정으로 해석하지 않는다.

| comparison | MAE_difference | MAE_CI_low | MAE_CI_high | MAE_7days_difference | MAE_7days_CI_low | MAE_7days_CI_high | resamples | origin_block_days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TWO_STAGE_RF_HARD minus RF-B | -0.218930 | -0.467925 | 0.021341 | -2.402872 | -3.781751 | -1.086322 | 1000 | 7 |
| TWO_STAGE_RF_EXPECTED minus RF-B | 31.896469 | 30.114930 | 33.435886 | 0.793853 | -1.497485 | 2.969617 | 1000 | 7 |
| HYBRID_FARM_CYCLE_RF minus Farm Cycle B | -44.425730 | -53.689293 | -35.241536 | -165.627787 | -205.141005 | -129.286964 | 1000 | 7 |
| HYBRID_FARM_CYCLE_RF minus RF-B | 0.520729 | -1.238527 | 2.320390 | -3.762890 | -15.953077 | 7.994029 | 1000 | 7 |
| RELATIVE_STOCK_THRESHOLD_PROXY minus RF-B | 1041.351134 | 1026.199026 | 1056.169035 | 2385.550071 | 2343.346147 | 2424.648202 | 1000 | 7 |

Hybrid는 학습한 잔차로 기준모델을 보정했지만, 어떤 기준보다 나은지는 위 표에서 별도로 비교해야 한다. 무주문일 양수 보정과 과소/과대 오차의 양을 함께 확인하며 잔차 학습 자체가 자동으로 개선을 보장하지 않는다.

## 37-4 및 한계

상대 농가 재고/조건부 기준점 시나리오는 farm_stock_depletion_report_v4.md에 별도 기록했다. 실제 수령일·초기 재고·보고 잔량·실제 기준 재고가 없어 절대 소진일은 확인할 수 없다. 상대값 기준점은 학습 구간에서만 추정했으며 평가 분포가 학습 IQR 한 폭 안에 있는 조합 231/270개다. 안정성은 평가 후 모델 선택에 쓰지 않았다. 현재 모델은 물리적 소진일의 검증 성능이 아니라 명시한 대용/미래 수령 0 가정의 주문 예측 오차다.

모두 고정 주문 주기를 가진 모의 자료이며 같은 평가 구간을 반복 사용한 탐색적 추가 실험이다. 기존보다 나쁜 결과도 그대로 보존했다. 최종 모델을 확정하지 않았고 38/39단계는 수행하지 않았다. 기존 309개 파일과 Oracle22CSV/공유ZIP은 SHA-256이 유지됐다. 오류로 남은 실패는 없으나 절대 농가 재고 소진의 식별 불가능성은 해결되지 않았다.

전체 신규 파일의 절대 경로/크기/SHA는 additional_models_output_manifest_v4.csv를 확인한다. 모델·캐시 보조파일은 additional_models_work_v4에 있으며 팀 공유 ZIP에 추가하지 않았다.

## 최종 독립 재검산

저장된 신규 모델 지표, 분류 혼동행렬/Brier, HARD/EXPECTED 식, Hybrid 최종식, 농가→사업자상품 합계, 고정 모델 수/설정, 기존 파일 해시 재검산 14개가 통과했다.

HARD−RF-B 일별 MAE 차이는 -0.218930kg, 7일 블록 부트스트랩 95% 구간 [-0.467925, 0.021341]로 0을 포함한다. 작은 점 추정 감소를 확정적인 우월성으로 표현하지 않는다. Hybrid−RF-B 일별 MAE 차이도 95% 구간이 0을 포함한다.

Hybrid 무주문 평가 사례의 예측량 평균은 0.03055862kg, 중앙값 0.00000000kg, 95백분위 0.16031480kg다. 양수 사례 수는 1e-8kg 초과를 세므로 작은 보정도 포함한다. 과대예측 사례 수와 보정량 크기를 함께 해석해야 한다. 총량은 중복 기준일을 포함한 평가 사례의 합계이며 실제 고유 거래량이 아니다.
