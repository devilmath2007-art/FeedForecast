# 60-8 신규 데이터 승인 및 동적 기준일 확장 완료

작성 시각: 2026-12-02T14:54:11.087127+09:00

## 변경 파일과 목적

기존 6개 파일 수정, 신규 3개 파일. 기존 분석 알고리즘·모델 설정은 변경하지 않았다. 정확한 변경 및 전후 SHA256은 change_manifest.csv, 차이는 changes.patch에 기록했다.

- `C:\PythonStudy\FeedForecast\api\dependencies.py`
- `C:\PythonStudy\FeedForecast\feedforecast\data_loader.py`
- `C:\PythonStudy\FeedForecast\feedforecast\data_versions.py`
- `C:\PythonStudy\FeedForecast\feedforecast\demand_forecast.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_freshness.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_jobs.py`
- `C:\PythonStudy\FeedForecast\tests\stage60_8\test_acceptance.py`
- `C:\PythonStudy\FeedForecast\tests\stage60_8\test_closure.py`
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js`

- data_versions.py: 명시적인 로컬 승인/활성화, 불변 버전 스냅샷, 해시·마감·소속·추가 행 검증.
- data_loader.py / api/dependencies.py: 활성 승인 버전이 있을 때 운영 입력으로 사용. 명시적인 대체 입력 경로/기존 구조화 입력의 라이브러리 계약은 유지한다. HTTP 운영 입력은 Resources를 통해 인증 원본 또는 활성 승인본만 사용한다.
- web_freshness.py: 실제 읽는 승인 파일을 동일 논리 파일 키로 비교. 경로가 달라져도 수량 추가를 변경으로 판정한다. 확인할 수 없으면 UNKNOWN을 유지하며 전체/부분 참조 승격을 하지 않는다.
- web_jobs.py / execution.js: 입력 버전, 동적 기준일, 실행 이력 표시를 연결한다. 기존 날짜 입력의 동적 min/max와 사용자 명시 실행을 유지한다.
- demand_forecast.py: 계산 변경 없이 결과 policies에 input_version을 기록한다.
- 테스트 2개 파일: 격리된 전체 연결, 거부 사례 및 작은 경계 입력 검증.

## 데이터 승인 방식

1. 담당자가 별도 후보 폴더에 22개 CSV와 별도 마감 JSON을 준비한다. JSON 최상위 필드는 coverage와 data_policy만 허용한다. coverage에는 orders와 consumption의 complete_from, complete_through, incomplete_dates를 작성한다. 사업자별 또는 농가·상품별 예외는 by_business/by_farm_product를 사용하며 ID·소속·중복을 검증한다. 날짜는 YYYY-MM-DD이며 미래 완료 선언을 거부한다.
2. 원본 인증 구조를 거쳐 현재 부모 입력을 읽는다. 후보를 승인 저장소의 임시 스냅샷으로 복사하여 검사한다. 22개 테이블의 정확한 헤더/순서, ID 범위·PK/FK, 필수 값, 문자열 길이, 수량 정밀도·양수/비음수, 주문 상태·출처, 사업자 소속을 검증한다. DB 기본값을 허용하던 기존 CSV 규약을 유지한다.
3. 모든 기존 행의 원문·순서를 보존해야 한다. 사업자·상품·농가·공급업체·재고 등 마스터와 나머지 테이블은 동결하며 orders/order_items/farm_daily_consumptions의 새 행만 허용한다. 신규 주문·소비 날짜는 부모 공통 완료일 이후여야 한다. 새 확정 주문과 상세의 상호 연결을 검사한다. 기존 주문에 상세를 덧붙이는 방식은 거부한다. 정수 ID를 float로 검증하지 않으며 원본 문자열·앞자리 0을 파일에 보존한다.
4. 기존 normalize/choose_origin을 재사용하여 모든 농가·상품의 연속 소비 관측과 주문/소비 마감을 확인한다. 선언 범위의 결측·미완료를 거부하고 기존 공통 시작일을 유지한다. 소비 0은 관측값이며 NULL은 0으로 채우지 않는다. 무주문일을 0으로 해석하려면 검토자의 주문 수집 마감 증빙이 필요하다. 행 부재만으로 실제 업무 마감의 진위를 자동 증명할 수는 없다.
5. 현 모델의 출처 정책·무결성·training_to < forecast_base_date를 검사한 뒤 APPROVED 승인서를 저장한다. 버전 ID와 22개 CSV 해시, 스키마 해시, 부모 data_id, 검토자·마감 증빙, 이전/신규 완료일, 모델 버전이 기록된다. 이미 존재하는 버전은 덮어쓰지 않는다.
6. 승인은 활성화와 별개다. 명시 activate 명령에서 부모 데이터와 모델이 승인 이후 바뀌지 않았는지 재확인한 뒤 active.json을 원자적으로 교체한다. 승인/활성화 잠금을 사용한다. 자동 승인·자동 재학습·Oracle 적재·외부 수신 Adapter는 구현하지 않는다.
7. 실행 시 활성 승인서와 각 CSV 해시·스키마 해시를 다시 확인한다. Resources 캐시 서명에는 활성 포인터와 승인서도 포함한다. 실행 중 변경 검사는 기존 기능을 재사용한다. 저장 결과와 부분/전체 선택은 기존 이력 기능으로 조회하며 최신 참조를 임의 변경하지 않는다.

실행 예(실제로 운영 활성화하지 않았음):

```powershell
python -m feedforecast.data_versions approve --directory "incoming/candidate" --metadata "incoming/closure.json" --version V4_NEXT_001 --reviewer "검토 담당자" --evidence "주문 무발생일 포함 수집 완료 및 소비 관측 확인 근거"
python -m feedforecast.data_versions activate --version V4_NEXT_001 --reviewer "활성화 담당자"
```

프로젝트는 Settings.project_root에서 결정한다. `data/approved_versions/<버전>/`에 22개 CSV와 approval.json, 저장소에 active.json을 사용한다. 실행용 고정 PC 절대경로를 저장하지 않는다. 예측 저장 형식의 감사용 absolute_directory는 기존 규약대로 실행 참조와 분리된다. 위 CLI는 신뢰하는 로컬 운영자의 명시 동작이며 로그인·권한 인증 기능은 아니다.

## 기준일 확장 및 실제 신규 예측 검증

운영 원본을 복사한 공백 포함 별도 시험 프로젝트에서만 시행했다. 테스트는 2026-11-22~23의 모든 농가·상품 소비 관측과 신규 확정 주문을 추가했다. 시험 자료는 실제 신규 수집 자료가 아닌 모의 시험값이다.

| 항목 | 실제 확인 결과 |
|---|---|
| 기존 공통 완료일 | 2026-11-21 |
| 승인 활성화 후 공통 완료일 | 2026-11-23 |
| 실제 예측 대상일 | 2026-11-24 ~ 2026-11-30 |
| 기존 모델 | tsrfh_20261120_20261127T150105_ffd792f4 |
| 학습 종료일 | 2026-11-20 (엄격한 < 규칙 유지) |
| 결과 행 | 상품·일 189행, 농가·상품·일 1890행 |
| 마지막 실제 웹 실행기 소요 시간 | 14.128초 |
| 자동 재학습 호출 | 0회 |
| 승인만 하고 활성화 전 최신성 | SAME |
| 활성화 후 이전 데이터 결과 최신성 | CHANGED |
| 신규 저장 결과 최신성 | SAME |

특정 날짜를 제품 코드에 고정하지 않았다. 하한은 학습 종료 다음 날과 연속30일 확보 조건 중 늦은 날짜, 상한은 모든 대상·두 자료의 공통 완료일이다. 완료일 이후 및 학습 종료일 기준 예측 요청은 거부했다.

기존 모델로 실추론한 결과를 실행ID별로 저장하고 WebJobs/Resources 재생성 및 TestClient 앱 재시작 뒤 HTTP 조회했다. /web-api/execution/check의 상한, /web-api/forecast/view의 새 날짜·입력 버전, /web-api/freshness의 SAME을 확인했다. GET에서는 예측 메서드를 차단해 자동 실행이 없음을 확인했다. 승인 전후 legacy 저장 결과의 일별 수량/합계는 동일했다. portable_v2 저장 결과를 실제 load_saved_forecast로 다시 읽고 CSV 수량을 대조했다. 활성 스냅샷 변조 시 읽기 거부도 확인했다. 원본 프로젝트의 data 접근을 차단한 상태에서 복사본 자료와 모델로 모두 수행했다.

시험 임시 입력/모델 복사본은 자동 정리됐다. 운영 active.json은 만들지 않았다. 마지막 실제 시험 예측 파일은 `test_saved_forecasts/e7972cd7efe74c39b76e66be1cd770fb/`에 검증 증빙으로 보존했다. web_job_evidence.json 안의 경로는 당시 시험 프로젝트 기준 이력이며 운영 이력에 등록하지 않았다. 별도 test_approval.json은 당시 승인 증빙이며 운영 승인서가 아니다.

## 검증 결과

- Python 기존 회귀 33개 통과: 53단계 실행/저장/API 계약, 60-6 최신성, 60-7 기간 통계. regression_tests.log 참조.
- 신규 Python 5개 통과(고유 테스트 기준): 거부 행렬1 + 실제 승인/활성화/예측/저장/재조회1 + 완료 메타데이터/경로/NULL·0·일 중복 경계3. rejection_tests.log, integration_final.log, closure_final.log 참조. 완료 메타데이터 추가 검사 연결 후 최종 통합을 다시 통과했다.
- 거부 행렬: 스키마 오류, 중복 ID, NULL 주문량, 잘못된 소속, 존재하지 않는 ID, 과거 원문 변경, 소비 관측 결측, 음수 주문량, 완료일 역전, 미완료 날짜. 추가 경계 검증으로 완료 범위의 미등록/중복/소속 오류, 미래 날짜, 소비 일 중복·NULL, 0소비 허용과 0주문 거부를 확인했다.
- 공통 JS 7개 테스트 파일의 44개 검증 통과: 60-1 상태, 60-2 초기화, 60-4 그래프, 60-5 실행/조건 가져오기, 60-6 최신성, 60-7 기간 상태. js_regression_tests_pass.log 참조. 합계 고유 검증 82개.
- 변경 Python AST 및 JavaScript 구문 검사 통과. OpenAPI 기존 계약 일치 검증은 기존 회귀에 포함된다.
- 초기 승인 시험에서 VARCHAR2(20 CHAR) 길이 파싱 오류를 발견하여 숫자 길이만 파싱하도록 수정했다. 아주 긴 임시 경로의 Windows 복사 실패는 공백 포함 짧은 격리 경로에서 재검증했다. JS 최초 명령의 vm 모듈 플래그 누락은 --experimental-vm-modules를 사용해 바로잡았다. 초기 실패 로그는 삭제하지 않았다.
- 기존 3182개 파일 목록의 크기/수정시각 보존 검사: 허용 6개 수정 외 변경·누락 0, 신규 소스/테스트 3개 외 예기치 않은 추가 0. 원본 Oracle22CSV는 기존 인증 SHA256과 전부 일치, 원본 운영 모델 54개 파일의 기존 해시도 검증했다. 원본/V2/V3/V4·이전 연구·보고서·ZIP·AGENTS 및 기존 60-1~7 산출물을 수정하지 않았다. preservation_after.json 참조.

## 남은 제한

- 현 승인 범위는 기존 마스터/모델/출처 계약을 유지하는 주문·소비의 과거 완료일 이후 추가다. ACTUAL 자료, 신규 사업자/상품/농가, 과거 거래 정정, 스키마/정책 변경은 거부하며 별도 검토가 필요하다. 승인 절차가 재학습 승인을 대신하지 않는다.
- 현 운영 모델의 출처는 SIMULATED다. 성능을 실제 농가의 독립 검증으로 해석하지 않는다. 데이터 추가 후 성능 유지나 재학습 필요성을 이번 작업에서 새로 연구하지 않았다.
- **재고 완료일은 2026-11-21 그대로다.** 이번에는 입출고/원장 새 자료와 재고 마감을 승인하지 않았다. 새 예측 기준일을 오래된 재고 마감으로 계산하지 않도록 기존 불일치 거부를 유지한다. 재고/위험/발주 확장은 관련 거래 전체와 별도 마감 검증이 필요하다.
- 기존 기간별 연구/등록된 고정 자료는 기존 V4 스냅샷이다. 운영 승인 입력을 연구 CSV에 섞거나 기존 전체 기간 결과를 자동 갱신하지 않는다. 신규 통계 실행은 기존 실행기의 승인 입력을 사용한다.
- 마감 증빙의 실제 업무 진위 및 검토자 권한은 조직 절차로 확인해야 한다. 로컬 해시는 무결성 증거이며 전자서명/계정 인증이 아니다.
- 실제 다른 컴퓨터/OS, 매우 긴 Windows 경로 및 실제 브라우저 화면은 이번 단계에서 검증하지 않았다. 공백 포함 복사 경로·원본 자료 차단·HTTP 앱 재시작은 검증했다.

60-8까지만 완료하고 종료한다. 모델 연구·재학습·실제 Oracle 연결/적재는 하지 않았다.
