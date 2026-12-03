# FeedForecast V4 — 44단계 Oracle 연결 형식 보고서

## 1. 조사 범위와 근거
기존 HWP를 읽기 전용으로 직접 추출한 결과가 design_extracted.txt와 일치했다. 설계의 22개 테이블·160개 컬럼을 V4 CSV와 대조했으며, 컬럼 이름·순서·자료형·PK/FK가 일치했다. 설계는 공동 검토안이고 실제 DDL이나 Oracle 적용 상태를 확인한 것은 아니다. 실제 Oracle 접속, INSERT/UPDATE/DELETE, 새 테이블·컬럼 추가, 모델 학습은 수행하지 않았다.

설계와 추출 스키마 사이에는 forecast_runs.error_message의 NULL 정책 차이가 있다. HWP에는 NN이 없지만 기존 oracle_v3_schema.json은 nn=true다. 이번에는 양쪽을 수정하지 않고 차이를 명세에 표시했다. 근거와 줄 번호는 oracle_design_audit_44.md 및 컬럼 매핑 CSV에 기록했다.

## 2. 시스템 역할과 현재 연결 범위
제안하는 방식 A는 Oracle → Spring Boot의 권한 확인·일관된 자료 조회 → 명시적인 전달 계약 → 향후 Python 수신 adapter → AnalysisService → JSON → Spring의 필요한 결과 저장이다. 현재 구현된 것은 Python의 CSV/DataFrame/테이블별 records 입력과, 내부 CSV를 분석하는 HTTP API다. 현재 HTTP 요청에 거래 tables를 넣으면 422이며 외부 Oracle 자료를 직접 받을 수 없다. 평가 API의 predictions/actuals 입력도 거래 입력 기능과 구분한다.

방식 A는 DB 조회·권한·업무 트랜잭션 책임을 Spring에 둘 수 있지만 대량 거래 JSON의 반복 전송 비용이 있다. 방식 B인 Python 직접 Oracle 조회는 전송량을 줄일 수 있으나 DB 계정·driver·네트워크·조회 트랜잭션 책임이 추가된다. B는 구현하지 않았다. 이번 내부 records 직렬화 규모는 140,124,672bytes였으며, 네트워크 부하 시험을 수행한 것은 아니다. 증분 전달에는 중복/upsert·지연 확정·변경/취소·마감·원자성 규칙이 필요하고 단순 watermark만으로 완성되지 않는다. 신규 동기화 시스템은 만들지 않았다.

## 3. 필요한 테이블과 View
수요의 직접 입력은 farms/products/orders/order_items/farm_daily_consumptions 5개다. 사업자·공급업체·LOT·원장·입출고·발주까지 포함한 논리 분석 입력은 16개이며, forecast_configs는 결과 저장 연결을 위한 추가 조회다. 현재 재고 validator는 미사용 표까지 22개 헤더를 요구한다. 계정·비밀번호를 전달하라는 의미가 아니며, 향후 입력 경계에서 빈 placeholder 처리 규칙을 명시해야 한다.

accounts, product_substitutes, farm_feed_profiles는 현재 분석에 사용하지 않는다. forecast_runs/results는 저장 대상이지 현재 수요·재고 계산의 원자료가 아니다. 농가 보고 잔량은 창고 재고와 별개이고, 대체 상품 관계가 존재해도 현재 코드가 대체 출고를 자동 실행하지 않는다.

설계의 6개 View는 목적만 설명돼 있고 SQL·반환 alias·정확한 집계 단위가 제시되지 않았다. oracle_view_mapping_44.csv에는 실제 원본 컬럼에 근거한 연결 해석과 부족 정보를 구분했다. 현재 재고 합계 View만으로 과거 기준일의 LOT 잔고·상태·유통기한·FEFO를 재현할 수 없다. 미입고/미출고 View도 부분 이행과 시점별 확정 상세가 필요하고, 상품별 일별 수요 합계만으로 농가별 주문 주기를 복원할 수 없다.

## 4. 자료형과 날짜 계약
NUMBER(19)의 전체 범위는 Java Long 범위보다 크고 JS 안전정수 범위도 고려해야 한다. 제안 규격은 식별자를 십진 문자열로 전달하고 Java BigInteger 또는 범위를 확인한 Long, Python int로 처리한다. 현재 HTTP 옵션 ID는 StrictInt 숫자이므로 제안 문자열 계약에는 별도 adapter가 필요하다. NUMBER(10)도 Integer 범위 검증 없이 매핑하면 안 된다. 현재 pandas/NumPy 코드의 int64/float64 경유가 설계 전체 ID 범위를 보장한다고 표현하지 않았다.

수량은 Java BigDecimal/전달 Decimal 정밀도와 Python 모델의 실수 계산을 구분한다. 입력 scale 초과는 임의로 반올림하지 않고 거부하며, 예측 저장 경계에서만 농가 합산 후 HALF_UP 2자리를 적용한다. NUMBER(12,2)는 최대 9,999,999,999.99kg이고 평가 지표 NUMBER(12,4)는 최대 99,999,999.9999다. Oracle 빈 문자열은 NULL이다. NN DEFAULT 컬럼도 명시 NULL INSERT와 컬럼 생략이 같지 않다. 입력 NaN/Infinity는 거부하고, 결과의 미정의 값은 null과 사유로 표현하며 0으로 바꾸지 않는다.

Oracle DATE는 시각을 포함할 수 있으나 이 설계의 업무 날짜는 자정이다. 처리 시각 TIMESTAMP(6)은 시각을 보존하고, 시간대 없는 값을 외부에서 해석할 기준은 팀이 확정해야 한다. Asia/Seoul local ISO는 제안 규약이다. 주문/발주/입고/출고/원장 발생 시각과 등록·수정 시각을 혼동하지 않는다.

별도 confirmed_at·전체 변경 이력·자료 마감 컬럼은 없다. coverage/inventory_coverage는 Python 호출 metadata이며 DB 컬럼을 추가한 것이 아니다. 실제 운영에서는 같은 snapshot의 자료와 수집 마감을 Spring/수집기가 보증해야 한다. 현재 CONFIRMED 상태만으로 과거 시점에도 확정됐다고 가정할 수 없다. training_from <= training_to < forecast_base_date 및 기준일 다음 날부터 7일 규칙은 유지한다. 오늘 날짜를 무조건 기준일로 사용하지 않는다.

## 5. 수요 이력과 모델 호환성
30일 연속 자료는 실행의 최소 검사 조건이며 동일 예측을 만드는 충분한 이력이라는 뜻은 아니다. 이동평균·lag·최근 소비뿐 아니라 전체 관측 주문 간격, 최근 5회 주문, 마지막 주문 이후 경과일과 누적 소비를 사용한다. 현재 21개 특징은 거래에서 계산되는 파생값이지 새 DB 필수 컬럼이 아니다. 요약 특징만 전달하는 입력 방식은 구현돼 있지 않다.

현재 TWO_STAGE_RF_HARD는 SIMULATED/SIMULATED 출처 정책으로 학습됐다. ACTUAL 주문/REPORTED 소비를 넣으면 SOURCE_POLICY_REVIEW_REQUIRED로 거부되는 것을 메모리 오류 예제로 확인했다. 구조가 같다고 실제 자료와 모델 출처 정책까지 호환되는 것은 아니다. 실자료를 SIMULATED로 표시하거나 자동 재학습하여 통과시키지 않는다. Oracle PK가 학습 때의 사업자·상품 ID와 다르면 명시적인 대응 정책도 필요하다.

## 6. 재고·위험·발주와 사업자 범위
기준일까지의 LOT 원장 전체, 초기/조정 사유, 입출고 상세의 movement_id 연결과 수량 부호, 부분 입출고, 예정일·지연 상태가 필요하다. 현재 잔고 View를 초기값으로 넣고 같은 전체 원장을 다시 더하면 중복이다. 실제 원장의 음수 금지와 예상 순재고의 음수 부족 표시는 구분한다. 현재 품질/공급 상태만으로 과거 상태를 복원할 수 없으며 기존 시점 검사·가정을 그대로 유지한다.

BASE의 MAX(확정 미출고, AI 총수요) 정책과 기존 비교 시나리오를 유지했다. 주문 발생일과 납품 예정일의 계획 날짜 대응은 단순화이며 출고량을 수요 타깃에 다시 합산하지 않는다. MOQ·운영 발주 배수·검토 주기는 확정 컬럼이 없고, 포장 중량을 발주 배수로 대체하지 않는다. 7일 초과 보호 기간을 모르는 상태에서 최종량을 확정하지 않고 PARTIAL/null을 유지한다.

사업자 소속은 상품·농가·공급업체와 헤더/상세/LOT 참조로 검증한다. 현재 API는 전체 내부 자료 계산 후 출력 필터를 적용하므로 business_id 필터가 사용자 권한이나 원자료 조회 격리를 보장하지 않는다. Spring은 인증 주체로 접근 범위를 결정해야 하며 서비스 간 보호는 향후 실제 연동의 협의 사항이다.

## 7. forecast_configs / forecast_runs / forecast_results
Oracle 설계의 허용 모델 코드는 BASELINE/RANDOM_FOREST/LSTM이다. 현재 구현은 기존 RANDOM_FOREST 설정과 applied_model_version으로 표현할 수 있다. 버전 문자열은 `TWO_STAGE_RF_HARD@tsrfh_20261120_20261127T150105_ffd792f4`이며 57CHAR로 100CHAR 안에 들어간다. 현재 CSV에서 27개 상품별 활성 RF config를 연결했고, 실제 Oracle PK 조회까지 검증한 것은 아니다.

통합 요청 1건은 상품별 forecast_runs 27개 후보와 각 7행, 총 forecast_results 189행에 대응한다. API run_id는 문자열 UUID이고 Oracle run_id는 NUMBER(19) IDENTITY다. Spring이 각 부모 INSERT 반환 PK를 받아 해당 7개 자식 FK에 바인딩해야 하며 하나의 API UUID를 숫자 PK나 모든 상품의 공통 DB run_id로 넣으면 안 된다. 현재 DB에는 별도 배치/외부 요청 UUID 컬럼이 없다. 이번에는 임의 DB 키나 새 컬럼을 만들지 않았다.

DB run_status는 RUNNING/SUCCEEDED/FAILED다. 수요 계산이 정상 완료되면 상품별 SUCCEEDED 후보이고, 통합 API의 PARTIAL이 발주 정책 미확정 때문이라면 수요 실패로 매핑하지 않는다. 실제 날짜·저장·완료 행 검증에 실패한 실행은 성공 처리하면 안 된다. forecast_results는 run_id FK, UK(run_id,forecast_date), 연속 7일·기간·비음수·정밀도를 검증해야 한다.

training_from은 현재 예측 헤더에 없으므로 신뢰된 모델 metadata에서 보완해야 한다. 실행 시작/완료는 실제 업무 경계에서 기록하고 elapsed_seconds만으로 역산하지 않는다. 저장 예시는 이번 Python 검증 실행의 clock를 사용했으며 운영 DB 실행으로 표현하지 않았다. PK/FK 바인딩과 실제 DDL 확인 전이므로 JSON은 NOT_INSERT_READY다.

## 8. 평가 및 저장 가능한 결과
과거 연구 점수, 현재 운영 모델 학습 정보, 현재 실행의 예측, 이후 실제값으로 평가한 오차를 분리했다. 입력은 2026-11-21까지만 있으므로 예측 대상 날짜가 달력상 이미 지났더라도 실제값이 확보됐다고 간주하지 않는다. 저장 예시의 evaluation_from/to와 MAE/RMSE는 NULL이다. 해당 모델·학습·평가 구간의 실제 평가 후에만 MAE/RMSE NUMBER(12,4)를 저장할 수 있다. Bias/WAPE/7일 누적 MAE/분류 지표는 기존 저장 컬럼이 없어 JSON·보고서 범위다.

예상 재고, 최초 부족일, 미충족량, 시나리오, 권장 발주일·후보·부분량·경고를 저장하는 전용 구조는 현재 22표에 없다. forecast_results는 수요, purchase_orders는 실제 승인 발주, stock_movements는 실제 원장이다. 분석 결과를 이들 업무 기록으로 자동 변경하지 않는다. 추가 저장 구조는 향후 검토 사항일 뿐 이번에 설계·추가하지 않았다.

## 9. 실제 검증 결과와 반올림
| 항목 | 기존 구조화 입력을 통한 실제 계산 |
|---|---:|
| 학습 종료/예측 기준일 | 2026-11-20 / 2026-11-21 |
| 농가/상품일/상품주간 | 1890 / 189 / 27행 |
| 원 예측 합계 | 282379.089490297824365kg |
| 원 예측 표시 합계 | 282379.09kg |
| 가용 재고 | 261997.73kg |
| 정상 예정입고 / 지연 제외 | 139000.00 / 28000.00kg |
| 안전재고 미달 / 부족 | 14 / 8개 |
| BASE 미충족 | 28193.779097204322kg |
| 검토 대상 / 부분검토량 | 14개 / 44663.497239890559kg |
| NUMBER(12,2) 일별 저장후 합계 | 282379.14kg |
| 경계반올림 합계 차이 | 0.050509702175635kg |

검사 1051/1051개가 통과했고 기존 결과 15개 표가 행별로 일치했다. 수량은 절대오차 1e-7kg, 날짜·상태는 정확 비교했다. 이는 Python 계약 검증이며 Oracle 제약 실행이나 Java DTO 실행 검증은 아니다. 기존 fit/train을 차단한 상태에서 계산했다.

189개 일별 결과를 DB의 소수 2자리로 각각 반올림하면 합계는282379.14kg이다. 원 예측 합계의 표시값282379.09kg과 0.05kg 차이가 나며 원 계산 변경이 아니라 저장 표현의 차이다. 각 행 오차는0.005kg 이하이고, 합계를 맞추기 위한 임의 잔차 재배분을 하지 않았다. 전체 행의 차이는 forecast_rounding_comparison_44.csv에 기록했다.

추가로 현재 CSV 로더는 문자열 business_number `0000000001`을 정수1로 읽어 앞자리0을 잃는다. 예측 조인은 business_id를 사용하므로 수요 결과에는 영향이 없지만 외부 시스템의 문자열 연동에는 부적합하다. 기존 로더는 고치지 않고 원 CSV를 문자열로 보존한 새 검증 입력으로 전체 행 계약과 15개 결과를 다시 확인했다. 새 입력 예시는 올바른 문자열을 보존한다.

## 10. 충돌·미확정 사항과 후속 준비
총 16건을 oracle_mapping_gaps_44.csv에 근거·영향·후속 조치로 정리했다. error_message NULL 정책 차이, CSV 문자열 추론 손실, 실제 DDL/View 미확인, HTTP 거래 수신, 실자료 출처 정책, 수집 마감/과거 상태, 큰 ID 및 PK 대응, 저장 반올림 합계, 발주 정책, 저장 구조, 보안 경계를 팀과 확정해야 한다.

47단계 대상인 elapsed_seconds 표시, 절대경로 저장 writer, 신구 저장 형식 호환성, 과거 실행 범위의 이동 독립성은 수정하지 않았다. 새 전달 예시는 데이터/모델/요청 식별자와 계약을 사용하고 특정 컴퓨터의 실행 경로를 포함하지 않는다. 기존 자료와 포인터도 변경하지 않았다.

현재 API의 Oracle 연결 관련 범위는 아래와 같다. 정확한 반환 필드와 비저장 정보를 api_oracle_scope_44.csv에 기록했으며, 이는45단계 최종 API 명세서가 아니다.

| 메서드 | 경로 | 저장/연결 의미 |
|---|---|---|
| GET | `/health` | 전용 저장테이블 없음/조회용 |
| GET | `/api/v1/data/status` | 전용 저장테이블 없음/조회용 |
| GET | `/api/v1/models/current` | 전용 저장테이블 없음/조회용 |
| GET | `/api/v1/status` | 전용 저장테이블 없음/조회용 |
| POST | `/api/v1/forecast/demand` | 제품별 forecast_runs/results 후보 |
| POST | `/api/v1/inventory/projection` | 전용 저장테이블 없음/조회용 |
| POST | `/api/v1/inventory/risk` | 전용 저장테이블 없음/조회용 |
| POST | `/api/v1/purchase/recommendation` | 전용 저장테이블 없음/조회용 |
| POST | `/api/v1/analysis/run` | 제품별 forecast_runs/results 후보 |
| POST | `/api/v1/evaluation/forecast` | 동일 실행의 실제 평가일 때 MAE/RMSE만 후보 |

기존 2518개 파일의 SHA256은 변경0/누락0이다. 중지된 이전 요청의 해시 파일도 보존했다. 새 자료는 `C:\PythonStudy\FeedForecast\data\processed_v4\oracle_mapping_stage_44`에만 저장했고 전체 신규 보고서·검증 도구의 절대경로/크기/SHA256은 oracle_mapping_output_manifest_44.csv에 있다. manifest 자체의 자기 해시는 제외한다.

45단계 명세 작성의 근거는 정리했지만 미구현 연결 기능을 완료로 표시하지 않았다. 이번에는45단계 이후 작업을 수행하지 않았다. ERPModuleV2에도 원문 스키마와 실제 구현의 차이 추적, 파생변수와 DB 컬럼 분리, 업무 시각과 자료 마감 구분, Decimal/ID 정밀도, 외부 요청 ID와 DB ID 분리, 버전·출처·부분 상태를 명시하는 원칙을 재사용할 수 있다. 해당 프로젝트는 수정하지 않았다.
