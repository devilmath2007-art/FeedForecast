# FeedForecast AI Analysis API — 팀원 연동 명세 (45단계)

## 적용 범위와 읽는 순서
실제 api/routes.py, schemas.py, dependencies.py, error_handlers.py와 현재 app.openapi()를 기준으로 작성했다. 42단계의 실제 HTTP 응답,43단계 이동/성능 증빙,44단계 Oracle 매핑을 재사용했다. 이 문서는 현재 구현의 명세이며 미구현 기능의 완료 선언이 아니다. 기본 서비스는같은 PC의 로컬 내부 분석이며 인증·실제 사용자권한·Oracle연결·외부 공개 운영은 미구현이다.

기계 규격은 [openapi_45.json](openapi_45.json),10개 요약은 [api_endpoint_summary_45.csv](api_endpoint_summary_45.csv),실제/설명 예시는 [api_request_response_examples_45.json](api_request_response_examples_45.json),담당·우선순위는 [api_integration_issues_45.csv](api_integration_issues_45.csv)를 사용한다. OpenAPI의data는자유 object이며 모든 내부 행 스키마를 강제하지 않는다. 아래 명세와 예시의관측 field_catalog가 이를 보완한다. OpenAPI 자동 생성 설명예시의한국어 placeholder를 실제상태코드/실행값으로해석하지 않는다.

## 서버 주소와 실행
기본 Base URL은 `http://127.0.0.1:8000`, Content-Type은 `application/json`이다. Spring과Python이같은컴퓨터일때의주소다. 다른 호스트·컨테이너에서 localhost는각자자신이므로 별도 주소/네트워크/서비스간보호 합의가 필요하다. 이번명세는외부공개설정을만들지 않는다.

다음은각자환경에맞춰자리표시자를바꾸는일반예시다. 특정사용자명/가상환경명/원프로젝트경로가필수조건이아니다.
```powershell
Set-Location -LiteralPath '<본인 프로젝트 폴더>'
& '<본인 Python 인터프리터 전체 경로>' -B -X utf8 run_api.py
# 외부 작업 디렉터리/다른 포트에서는 아래 대안을 사용한다.
& '<본인 Python 인터프리터 전체 경로>' -I -B -X utf8 -m uvicorn api.main:app --app-dir '<본인 프로젝트 폴더>' --host 127.0.0.1 --port 8001
```
IntelliJ Script path는본인복사본의run_api.py, Python interpreter는호환환경, Working directory는프로젝트root로설정한다. `run_api.py`는기본8000에서앱을실행한다. 중복실행하지않고 포트충돌시다른프로그램을종료하지말고빈포트를선택한다. 종료는자신이시작한콘솔의Ctrl+C다. reload/다중worker/0.0.0.0을기본명령에추가하지않는다.

Swagger `/docs`, ReDoc `/redoc`, 원 OpenAPI `/openapi.json`. Swagger에서Try it out→body입력→Execute로호출한다. 표준UI의외부JS자원때문에완전오프라인브라우저화면까지검증한것은아니며JSON명세자체와API는구분한다.

검증환경은Python3.12.16, FastAPI0.163.1/Uvicorn0.54.0/Pydantic2.14.3/NumPy2.5.5/pandas3.1.1/scikit-learn1.9.1/joblib1.6.0이다. 직접·간접/선택프로토콜 버전후보는 [43단계requirements](../standalone_stage_43/standalone_requirements_43.txt), 파일구성은 [43단계실행안내](../standalone_stage_43/standalone_execution_guide_43.md)를참조한다. 필요한자료는기본110파일163.50MiB, 선택기능포함117파일164.04MiB였다. api/feedforecast/analysis순수정의4파일/스키마/OracleCSV22표와증빙/현재모델metadata·54가중치가필요하다. 저장예측재사용옵션은pointer/실행JSON/3CSV도필요하다. 같은PC·다른공백경로·외부cwd는검증했고,새가상환경설치/다른PC/다른OS는미검증이다.

## API 목록
| Method | 경로 | 이름 | 정상 업무 상태 |
|---|---|---|---|
| GET | `/api/v1/data/status` | 데이터 상태 | OK 또는 오류 |
| GET | `/api/v1/models/current` | 운영 모델 조회 | OK 또는 오류 |
| GET | `/api/v1/status` | 분석 준비 상태 | OK 또는 오류 |
| GET | `/health` | 서버 상태 | OK |
| POST | `/api/v1/analysis/run` | 통합 분석 | PARTIAL |
| POST | `/api/v1/evaluation/forecast` | 성능 평가 | OK; WAPE 미정의는 null+경고 |
| POST | `/api/v1/forecast/demand` | 수요 예측 | OK |
| POST | `/api/v1/inventory/projection` | 예상 재고 | WARNING |
| POST | `/api/v1/inventory/risk` | 재고 부족 위험 | WARNING |
| POST | `/api/v1/purchase/recommendation` | 부분 발주 검토 | PARTIAL |

문서UI3주소는업무API10개개수에포함하지않는다. 현재모델명은TWO_STAGE_RF_HARD, 활성버전은`tsrfh_20261120_20261127T150105_ffd792f4`다. 이값은현재snapshot 정보이며 모델버전요청필드는없다. 새환경에서는models/current 응답을확인한다. 모델학습/교체/거래등록/Oracle연결endpoint는없다.

## 분석 POST 공통 요청 — 5개 경로
forecast/demand, inventory/projection, inventory/risk, purchase/recommendation, analysis/run은모두AnalysisRequest를사용한다. **body 자체는필수이고 `{}`는유효**하다. 지원하지않는필드를보내면422다. 선택필드가null일때base/ID는생략과같지만 horizon/detail/scenarios/reuse에는임의null을넣지않는다.

| 필드 | JSON 자료형 | 필수 | 기본값 | 허용 범위/의미 |
|---|---|---|---|---|
| `forecast_base_date` | date string 또는 null | 선택 | `null` | ISO YYYY-MM-DD, 학습 종료일보다 뒤/확보완료 범위 안 |
| `horizon_days` | integer | 선택 | `7` | 정수7만(7.0/true 거부) |
| `business_id` | 양의 integer 또는 null | 선택 | `null` | >0, 실재ID/소속 검증; null=필터 없음 |
| `product_id` | 양의 integer 또는 null | 선택 | `null` | >0, 실재ID/소속 검증; null=필터 없음 |
| `detail` | string | 선택 | `"product"` | summary/product/farm |
| `scenarios` | array[string] | 선택 | `["BASE"] (default_factory)` | BASE, RECEIPT_DELAY_1D, NO_FUTURE_RECEIPTS, OVERDUE_RECEIPTS_NEXT_DAY, OVERDUE_SHIPMENTS_UNSCHEDULED, SUM_INDEPENDENT, SUM_EMPIRICAL_DELIVERY;1~7개,중복금지 |
| `reuse_saved_forecast` | boolean | 선택 | `false` | true/false만(문자열거부) |

필터는business/product 소속을검사하고출력범위를제한한다. 상품만지정할수있고알수없는ID는404, 서로다른사업자/상품조합은400이다. 없는상품을정상0kg로처리하지않는다. 필터가인증을보장하지않고현재분석입력자체를테넌트별로조회하는기능도아니다. `model_version`, `model_path`, `tables`는요청필드가아니다.

`detail=summary/product/farm`은반환상세범위이며새로운알고리즘을고르지않는다. scenarios는기존7시나리오중반환범위를선택하고발생확률을뜻하지않는다. 계산코어는기존시나리오를유지한다. `reuse_saved_forecast=true`는인증된같은입력/기준일/현재모델의저장39-1결과를읽는다. 다른날짜/버전충돌은409이며자동재학습/모델자동선택/과거원본경로우회로맞추지않는다. false는기본새계산이며결과캐시를조회하는것이아니다.

예시(실제지원스키마이나45단계분석은실행하지않음):
```json
{"business_id":1,"product_id":1,"horizon_days":7,"detail":"product","scenarios":["BASE"],"reuse_saved_forecast":false}
```
예측기준일을생략하면필요한자료가모든농가·상품에연속확보된최신공통완료일을선택한다. 최소30일은실행하한이며전체주기이력의충분조건이아니다. training_from<=training_to<base, 예측은base+1..7이다. 현재snapshot은학습종료2026-11-20,base2026-11-21,대상11-22~11-28이다. 오늘날짜를무조건base로보내지않는다. 현재모델학습종료일과같거나그이전base,완료범위밖base는409이며다른검증모델을자동으로찾지않는다.

## 평가 POST 요청
`predictions`, `actuals`, `actual_complete_through`, `actual_confirmed`4필드는필수다. predictions/actuals는각1~100000행의배열이고추가필드는거부한다. 날짜는ISO,사업자/상품/farm/horizon식별은JSON정수다. 요청은예시JSON의해당endpoint에실제로평가했던7일전체형식으로제공했다.

| 행 필드 | 자료형 | 필수/기본 | 의미 |
|---|---|---|---|
| business_id/product_id | 양의 integer | 필수 | 평가 식별 키;DB존재/권한을이API가증명하지는않음 |
| origin_date/forecast_date | ISO date string | 필수 | 기준일과예측일 |
| horizon_day | integer1..7 | 필수 | forecast-origin의일수와정확일치 |
| farm_id | 양의 integer 또는null | 선택/null | 농가단위는양쪽모든행에제공, 아니면모두생략 |
| predicted_kg | 유한 number ≥0 | predictions 필수 | 제공된예측수량 |
| model | string | predictions 선택/MODEL | 평가그룹라벨;모델선택/버전지정아님 |
| order_probability | number0..1 또는null | predictions 선택/null | 제공할때모든관련행에유한확률필요 |
| actual_kg | 유한 number ≥0 | actuals 필수 | 확정실제량 |

actual_confirmed는엄격boolean 필수이고false는503 자료미확정이다. 문자열true는422다. actual_complete_through는확정자료마감날짜이고예측대상실제값이이를넘으면평가거부다. 현재코드는마감이서울기준오늘보다미래이면409를반환한다. 각모델/사업자/상품/기준일(+농가)에7일전체가필요하며키불일치는400,7일미완성은503이다. 모델별중복은거부하고여러모델이같은실제값을공유할수있다. 빈/없는배열은HTTP스키마단계에서422이며Python직접호출의자료없음상태와구분한다. 외부행의출처·확정진위는caller의책임이다.

## 공통 응답과 Java 자료형
/health를제외하면AnalysisResult 필드를재사용한다. APIResponse가필수로요구하는것은status/operation/run_id/data이고warnings/error/api_version/data_version/data_type에는기본값이있다. 나머지는추가필드허용이므로서버정보/평가에서null이거나없을수있다. 조건부필드는아래와예시field_catalog를참조한다.

| 필드/유형 | 권장 Java 처리 | 의미/단위 |
|---|---|---|
| status/operation/run_id | String | run_id는불투명문자열UUID,숫자PK아님 |
| data_id/model_name/model_version | nullable String | 데이터식별자와모델버전은별도;모든응답에값이있는것아님 |
| forecast_base_date/start/end, training_to | nullable LocalDate 또는ISO String | 업무날짜; training_from은모델조회/metadata에서확인 |
| business_id/product_id/farm_id 등 | Long/필요범위BigInteger | 현재HTTP요청은integer. Oracle전체NUMBER19/문자열제안과구분 |
| *_kg, MAE/RMSE/MAE_7days/Bias | nullable BigDecimal/용도확인Double | kg;DB경계정밀도와모델실수를구분 |
| WAPE | nullable BigDecimal/Double | %,실제합0이면null |
| probability/importance/Accuracy 등 | nullable Double | 발생확률/지표;정의에따름 |
| 일수/행수/horizon | Integer 또는Long | 일/개수,기간7 |
| supply_restricted/urgent 등 | nullable Boolean | JSON boolean, DB Y/N문자와다름 |
| data | DTO/Map/JsonNode 등 선택 | 객체/배열,라이브러리를강제하지않음 |
| warnings/missing | List<String> | 가정/부분산정/자료부족설명 |
| error | nullable object | code/message/details;스택·내부경로없음 |

JSON null을숫자0/빈문자열로치환하지않고Java primitive 대신nullable wrapper를고려한다. quantity를float로불필요축소하지않는다. 현재모의자료의문자열사업자번호추론손실과NUMBER19범위문제는44문제목록에있으며API필드의미를임의확대해숨기지않는다. 응답의data_type=SIMULATED는현재서비스범위라벨이며평가요청수치의진위를검증했다는증거가아니다.

## Endpoint별 상세
### GET /api/v1/data/status — 데이터 상태
현재 V4 모의 자료의 확보 기간·공통 완료일·사업자/상품 수. GET: body/query/path parameter 없음.

반환 필드: `data.coverage/history_from/latest_completed_date/base_date_selectable/business_count/product_count/confirmed`. 정상 업무 상태: **OK 또는 오류**. 전제조건: CSV22표·스키마·인증/범위/정책 참고 자료 필요.

coverage.orders/consumption은 확보 시작/종료와 incomplete_dates를 포함한다. confirmed는 인증된 자료 snapshot 의미이며 모든 헤더의 상태가CONFIRMED라는 뜻이 아니다. 전체 거래 행은 보내지 않는다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/data/status` 항목이다. 기록 출처: `stage45_minimal_TestClient_GET`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### GET /api/v1/models/current — 운영 모델 조회
현재 활성 모델 metadata와 파일 해시 조회; 요청으로 버전 선택 불가. GET: body/query/path parameter 없음.

반환 필드: `data.model_name/version/model_count/training_from/training_to/threshold/trained_horizon/is_simulated/features/feature_dtype/model_available`. 정상 업무 상태: **OK 또는 오류**. 전제조건: 활성 포인터와 COMPLETE metadata 및 매핑 파일 해시 필요.

data.training_from도 여기서 얻을 수 있다. 모델54개는 현재 metadata 기준이며 앱이 항상54개를 하드코딩한 것은 아니다. 파일을 deserialize하거나 학습하는 API가 아니다. GET query/body의 model_version 선택 기능도 없다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/models/current` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### GET /api/v1/status — 분석 준비 상태
내부 자료 마감과 현재 모델 정보의 준비 여부. GET: body/query/path parameter 없음.

반환 필드: `data.ready/data_available/model_available/latest_completed_date/active_model_version/missing`. 정상 업무 상태: **OK 또는 오류**. 전제조건: 인증된 CSV 및 마감 증빙·모델 metadata/해시 필요.

ready는 현재 자료 마감과 모델 metadata/해시 준비 확인이다. 모든 명시 날짜/상품 요청이 성공한다는 보장은 아니다. 실패 시503/409/500과 error를 확인한다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/status` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### GET /health — 서버 상태
서버 생존 정보만 반환하며 데이터·모델·분석을 읽지 않음. GET: body/query/path parameter 없음.

반환 필드: `status/application/api_version`. 정상 업무 상태: **OK**. 전제조건: 특별한 데이터 전제 없음.

공통 AnalysisResult 객체가 아니다. run_id/data/error는 없고 status/application/api_version의 간단한 응답이다. 빠른 생존 확인에 사용한다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/health` 항목이다. 기록 출처: `stage45_minimal_TestClient_GET`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/analysis/run — 통합 분석
동일 자료·기준일·모델로 예측1회→재고→위험→부분 발주. POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.

반환 필드: `data.forecast/inventory/risk/purchase/stages`. 정상 업무 상태: **PARTIAL**. 전제조건: 수요와 재고/발주 전제조건 모두 필요.

data에 forecast/inventory/risk/purchase/stages를 묶는다. 수요 계산은한 번이다. stages에는각 단계 operation/status/elapsed_seconds/error가 있지만 실행시간 표시 결함은별도 주의한다. PARTIAL은 현재 발주 정책 제약이며 전 단계 실패를 의미하지 않는다. HTTP 오류 응답에서는 data가비워지므로 실패한 단계의 일부 계산값을 정상 결과로 소비하지 않는다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/analysis/run` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/evaluation/forecast — 성능 평가
요청으로 제공한 확정 실제값과 예측값을 동일 키로 평가. POST: 아래 EvaluationRequest 4필드 모두 필수.

반환 필드: `data.overall/product/business/classification`. 정상 업무 상태: **OK; WAPE 미정의는 null+경고**. 전제조건: 동일 모델별 7일 전체 키/확정 실제값/완료 범위 필요.

서버가 새 예측을 만들거나 모델을 선택/학습하는 API가 아니다. caller가예측/확정 실제값을 제공한다. data.overall은product_macro_mean과all_product_cases_micro, data.business는상품합산후지표, data.product는상품별지표다. MAE/RMSE/MAE_7days/Bias 단위kg, Bias=예측-실제, WAPE는%다. 실제합0이면WAPE=null+warning. 확률입력이있을때Accuracy/Precision/Recall/F1/Brier/FP/FN/actual_order_rate가classification에 나온다. source data_type 기본라벨은입력 수치의진위·출처를증명하지 않는다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/evaluation/forecast` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/forecast/demand — 수요 예측
기존 HARD 모델로 농가 예측 후 사업자·상품 단위 집계. POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.

반환 필드: `data.total_predicted_kg/business/product/weekly/farm_rows/product_daily_rows/weekly_rows/farm`. 정상 업무 상태: **OK**. 전제조건: 공통 완료 이력≥30일, 출처정책/모델 매핑/학습일 규칙 일치.

기본 detail=product는 product/weekly를 제공하고 farm은 제외한다. summary는 합계/행수/business만 반환한다. farm은 농가별 상세도 반환한다. product.predicted_kg, weekly.predicted_weekly_kg, business.predicted_kg가 수량이다. 표의 business_id/product_id/farm_id는 식별자다. 저장결과 재사용이면 operation은 saved_forecast가 될 수 있다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/forecast/demand` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/inventory/projection — 예상 재고
동일 기준일의 LOT/가용/입고예정/미출고와 일별 예상 재고. POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.

반환 필드: `data.available/expected_receipts/pending_shipments/expiry/summary/daily/lot_balance/shipping_conversion`. 정상 업무 상태: **WARNING**. 전제조건: 22표 정식 헤더·재고 마감·원장/상세 연결·같은 기준일 예측 필요.

available의 book_stock_kg/available_stock_kg/unavailable_stock_kg를 구분한다. daily의 physical_stock_kg는 물리 잔고, net_stock_kg는 미충족 이월을 반영한 순재고이며 음수 부족 표시가 가능하다. 상세 원 컬럼은 예제 field_catalog에 있다. summary는 book_stock_kg/available_stock_kg/normal_scheduled_receipts_kg/overdue_receipts_excluded_kg/pending_confirmed_orders_kg를 포함한다. daily는summary에서 제외, lot_balance/shipping_conversion은farm에서만 제공한다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/inventory/projection` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/inventory/risk — 재고 부족 위험
안전재고 미달과 수요 미충족을 구분해 상품/사업자/시나리오별 반환. POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.

반환 필드: `data.scenarios/business/product`. 정상 업무 상태: **WARNING**. 전제조건: 예상 재고 및 공급 가능 업체/상품 관계 검증 필요.

안전재고 미달(first_safety_breach)과 실제 수요 미충족(first_shortage_date/unmet_at_due_kg)은 다르다. product의 inventory_risk는 정상/주의/부족, supply_restricted는공급제한, data_status는자료 가정 설명이다. summary 상세에서는 product가scenario/business_id/product_id/inventory_risk/supply_restricted/data_status로 축약된다. 사업자/상품 필터 뒤 집계한다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/inventory/risk` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.

### POST /api/v1/purchase/recommendation — 부분 발주 검토
공급업체 후보·7일 부분 필요량·목표/가능 발주일·효과 반환. POST: JSON body 필수. 분석 옵션은 query가 아니라 body로 전달한다.

반환 필드: `data.recommendations/candidates/summary/projection_with_recommendation/comparison`. 정상 업무 상태: **PARTIAL**. 전제조건: 재고/위험 체인. MOQ·발주단위·운영 검토주기 미확정은 유지.

recommendations의 pure_required_7d_kg/recommended_7d_kg는 부분 검토량이다. final_recommended_qty_kg는미확정 null, full_protection_calculable은false다. selected_supplier_id/lead_time_days/earliest_receipt_date/target_receipt_date/safety_order_date/shortage_last_order_date/feasible_order_date/past_order_deadline/normal_lead_can_prevent_first_shortage를 참고한다. 상태는 PARTIAL_7DAY_ONLY 등 행별 업무 설명이고 DB run_status가 아니다. comparison/projection_with_recommendation은farm에서만 제공한다. 과거 기준일의 모의 검토를 오늘 발주 지시로 사용하지 않는다.

해당 요청/응답 예시는 api_request_response_examples_45.json의 endpoint=`/api/v1/purchase/recommendation` 항목이다. 기록 출처: `historical_actual_Uvicorn_HTTP_stage42`. 전체 표 행 수와 발췌 여부는응답 바깥 메타데이터에 기록했고 실제 응답 객체의필드로 추가하지 않았다.


## HTTP 오류와 업무 상태
HTTP200을전체업무정책확정으로해석하지않는다. OK는정상,WARNING은가정을포함한완료,PARTIAL은유효한일부산정이다. 현재권장발주PARTIAL/최종량null은구매발주가아니다. DATA_INSUFFICIENT/MODEL_UNAVAILABLE/INVALID_INPUT/FAILED는HTTP오류와함께확인한다. health만예외적으로간단한OK객체다. ERROR내용에없는정상수량을0으로추정하지않는다.

| HTTP | 대표 code/조건 | 클라이언트 조치 |
|---|---|---|
| 400 | BUSINESS_PRODUCT_MISMATCH / 평가키·수량·기간업무오류 | 소속·키·자료수정 |
| 404 | BUSINESS_NOT_FOUND / PRODUCT_NOT_FOUND / HTTP_ERROR(경로) | 대상·URL확인 |
| 405 | HTTP_ERROR(메서드) | 정확한GET/POST사용 |
| 409 | MODEL_DATE_RULE_VIOLATION / REQUESTED_DATE_NOT_COMPLETE / INPUT_VERSION_MISMATCH / MODEL_VERSION_MISMATCH | 날짜·현재모델·저장결과버전확인 |
| 422 | REQUEST_SCHEMA_INVALID | 필드·자료형·body·허용범위확인;불필요필드제거 |
| 503 | DATA_INSUFFICIENT/MODEL_UNAVAILABLE에매핑되는오류 | 자료/마감/파일/모델준비·정책확인 |
| 500 | INTERNAL_ERROR 또는 실행실패 | run_id와개발로그로조사 |

SOURCE_POLICY_REVIEW_REQUIRED는현재Python정책오류코드이고HTTP로매핑되면503이다. error_handlers에명시된SOURCE_POLICY_MISMATCH(409)와이름만보고혼동하지않는다. 현재HTTP는외부거래입력이없어새ACTUAL자료를직접전달하는사용법자체가미구현이다. 공통예외처리가JSONResponse를직접반환하므로오류본문에정상응답의추가메타데이터가항상있다고가정하지않는다. OpenAPI에선언한HTTP오류placeholder와예시파일의실제응답을구분한다.

## Spring Boot 호출 책임과 timeout
클라이언트종류는강제하지않는다. Base URL을설정으로분리하고JSON body를직렬화해POST, HTTP코드와업무status를차례로확인한뒤DTO/Map등으로소비한다. Content-Type/Accept application/json을사용할수있다. 오류본문과warnings/missing을로그·화면정책에따라다루며실제권한은인증된Spring주체로검사한다. request business_id만신뢰하거나Python의필터를권한검사로간주하지않는다. 현재로그인/서비스간인증/CORS전체허용은구현돼있지않다.

43단계실측은새프로세스첫통합HTTP22.816초,두번째15.070초,후속수요6.511초였다. 상세farm/7시나리오/같은PC조건이며서버startup/OS캐시/파일IO/응답량/동시대기에따라달라진다.41단계11.781초와42단계warm22.865/22.321초는측정범위가달라속도비율로비교하지않는다. 현재계산은동기threadpool과프로세스내잠금으로직렬화돼queue대기가가능하고다중워커/분산큐/부하시험은없다.

연결timeout과전체/read timeout을구분하고cold모델준비·계산·queue·JSON변환/전송까지여유를둔다. 예를들어개발환경에서전체120초부터검토할수있지만이는예시설정이지보장SLA가아니다. 자동retry는동일계산을다시실행하고queue를늘릴수있다. 요청중단/timeout이서버계산취소를보장하지않으며현재idempotency키/작업취소API도없다. 향후DB저장중복방지는별도규약이필요하다.

elapsed_seconds가0으로초기화되는표시결함은47단계대상이다. 0초계산으로해석하지말고외부HTTP실측과api_timing의측정범위를확인한다. api_timing.analysis_and_input_seconds는입력/계산/render까지이며최종인코딩/전송전체가아니다. json_conversion_seconds도필터/to_dict범위다. 문서에인용한43단계실측은기존증빙이며45단계에서재측정하지않았다.

## Oracle 연결 요약과 현재 사용할 수 없는 기능
현재바로사용가능한것은내부V4 CSV+현재모델의조회/수요/재고/위험/부분발주/JSON반환,프로세스내DF/records,제공된과거예측/실제값의평가다. Oracle실제접속·저장,외부거래JSON수신,실제수집마감의자동확인,실자료모델출처정책,사용자/서비스권한은미구현이다. [44단계입력예시](../oracle_mapping_stage_44/oracle_input_example_44.json)는미래제안이며현재요청body에복사하면안된다. Spring조회→명시입력adapter/DTO→Python과마감/ID/출처계약이추가로필요하다.

기존RANDOM_FOREST config와`TWO_STAGE_RF_HARD@버전`을applied_model_version에연결한다. 한상품당DB실행1건/7일결과,전체27상품이면27실행/189결과다. API UUID는NUMBER19 OraclePK가아니며각부모PK발급값을자식run_id에바인딩해야한다. API PARTIAL을DBFAILED로직접매핑하지않는다. 현재미래예측실제값은입력에없으므로evaluation기간/MAE/RMSE는NULL이고과거38/40-4점수를복사하지않는다. 현재달력상대상날짜가과거여도실제값확보를가정하지않는다.

DB MAE/RMSE는해당실행평가후NUMBER(12,4),수요는농가합산후NUMBER(12,2)HALF_UP이다. 원합표시282379.09kg과189일별저장행합282379.14kg의차이는서로다른반올림경계이며임의재배분하지않는다. 원예측은그대로다. 재고/위험/부분발주전용저장표는없고구매발주/원장에자동등록하면안된다. 실제DB제약·DDL/SQL·저장은미검증이다. 컬럼160개를복제하지않고 [44상세보고서](../oracle_mapping_stage_44/oracle_mapping_report_44.md),[컬럼매핑](../oracle_mapping_stage_44/oracle_python_input_mapping_44.csv),[저장예시](../oracle_mapping_stage_44/oracle_forecast_storage_example_44.json)를참조한다.

## 이슈 분류·47단계 검토 후보
44단계16개항목을정확히16행으로보존해원인/현재영향/미래영향/담당영역/우선순위/협의/47가능성을분류했다. 주분류와보조분류는중복될수있지만이슈개수는늘리지않았다. 우선순위P1/P2는이번검토제안이며팀업무할당이아니다.

| 이슈 | 주분류 | 우선순위 | 47단계 가능성/제한 |
|---|---|---|---|
| `SCHEMA_NN_forecast_runs.error_message` | 데이터베이스 설계 담당자 협의 필요 | P1: Oracle 연동 전 | 조건부 가능: 실제 DDL/NULL 정책 합의 후 스키마·검증 정리 |
| `HTTP_INPUT` | 외부 연동 구현 필요 | P1: Oracle 연동 전 | 새 기능 범위이므로 별도 협의; 47단계 자동 포함 아님 |
| `SOURCE_POLICY` | 향후 실제 운영 정책 결정 필요 | P1: 실자료 사용 전 | 단순 우회 수정 불가; 실제 자료/모델 정책과 평가 계획 승인 필요 |
| `COLLECTION_CLOSURE` | 향후 실제 운영 정책 결정 필요 | P1: 실자료 사용 전 | metadata 검증 보완은 후보; 없는 과거 이력은 코드로 복원 불가 |
| `VIEW_SQL` | 데이터베이스 설계 담당자 협의 필요 | P1: View 기반 연동 전 | 우선 정의 확인; Python 코드만으로 확정 불가 |
| `UNUSED_22_HEADERS` | Python 운영 코드 수정 필요 | P1: 외부 자료 입력 전 | 가능 후보: 입력계약·빈 헤더/이전22표 호환성 회귀 필수 |
| `IDENTIFIER_WIDTH` | Python 운영 코드 수정 필요 | P1: 운영 ID 범위 확정 전 | 가능 후보: 허용 범위/전송형식 확정 후 정수 보존·범위 검증 |
| `VARCHAR_CSV_INFERENCE` | Python 운영 코드 수정 필요 | P1: 문자열 정보 사용 전 | 가능 후보: 명시 dtype와 문자열 보존; 기존 예측 회귀 필요 |
| `PK_MODEL_ALIGNMENT` | 외부 연동 구현 필요 | P1: 실자료 모델 연결 전 | 대응 규칙 합의 후 검토; 묵시적 재학습으로 해결하지 않음 |
| `ROUNDING_SUM` | 향후 실제 운영 정책 결정 필요 | P2: 저장/화면 합계 정의 시 | 합의 후 표시·저장 규칙 보완 후보; 임의 잔차 재배분 금지 |
| `STORAGE_SCOPE` | 데이터베이스 설계 담당자 협의 필요 | P2: 분석 이력 영속화 전 | 신규 저장 설계/승인 영역; Python 오류 수정만으로 해결 불가 |
| `MOQ_REVIEW` | 향후 실제 운영 정책 결정 필요 | P1: 실제 발주 판단 전 | 정책 승인 후만 반영 가능; 포장중량으로 대체 금지 |
| `HISTORY_RANGE` | 기존 명세서 보완 필요 | P1: 입력 조회 범위 확정 전 | 명세·추출 계약 보완 가능; 요약 상태 입력 기능은 별도 범위 |
| `SECURITY_BOUNDARY` | 외부 연동 구현 필요 | P1: 다른 시스템/사용자 접근 전 | 새 보안 기능은 별도 합의; 필터를 인증으로 문구 변경만 해서는 안 됨 |
| `TIME_DISPLAY_47` | Python 운영 코드 수정 필요 | P1: 관측 정보 신뢰성 | 47단계 수정 후보로 명시 유지; 현재는 기존 실측/api_timing 사용 |
| `PATH_47` | Python 운영 코드 수정 필요 | P1: 이동/전달 범위 확정 전 | 47단계 후보: 식별자/상대참조·신구호환·선택기능 이동 검증; 전체 범위 승인 필요 |

43단계관련항목의별도대응목록은아래와같다. 기존16건에추가합산하지않는다.

| 43단계 항목 | 현재 상태 | 44/45의 연결 ID |
|---|---|---|
| 저장예측 로더의 원PC절대경로 직접읽기 | 43에서현재root기준으로부분수정. 원문포인터는불변 | PATH_47의역사/부분완료 |
| elapsed_seconds 표시 | 미수정 | TIME_DISPLAY_47 |
| 신규결과writer의절대경로 저장 | 미수정 | PATH_47 |
| 기존/신규저장형식호환 | 추가정의·검증필요 | PATH_47 |
| 운영필요범위의이동독립성/과거도구 | API시험범위밖잔존 | PATH_47 |

47후보는시간헤더보존,문자열원문보존,정수정밀도/입력경계,저장참조·신구호환·선택기능검증등이다. DB NULL정책/View/PK/마감/실자료정책/MOQ/보안/저장범위는팀협의가우선이며코드만으로누락정책을만들수없다. 새adapter/Oracle/보안/저장설계는별도승인범위이고47에자동포함시키지않는다. 이번45단계는어느항목도실제로수정하지않았다.

## 검증과 다음 단계 경계
현재OpenAPI/라우터/DTO/요약표/예시의일치를검사했다. 과거전체응답은수치·상태·날짜를변경하지않고테이블앞2행을발췌했으며전체행수를별도로기록했다. 실제HTTP과거응답과45단계최소TestClient조회/스키마오류확인,설명용유효요청을구분했다.45단계에서Uvicorn/전체분석/15표재계산/44단계1051검사/학습을다시실행하지않았다.

46단계통합검증에사용할현재명세/OpenAPI/예시/이슈근거는준비됐다. 미구현Oracle연동이나다른PC배포까지준비완료라는뜻은아니다.46단계이후작업은진행하지않았다. 전체신규파일절대경로·용량·SHA256은 [manifest](api_documentation_output_manifest_45.csv)에있고자기파일은해시순환때문에제외한다.
