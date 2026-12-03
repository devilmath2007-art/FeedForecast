# 55단계 AI 연구·검증·이력 웹 완료

작업 범위는55단계까지이다. 원 연구·모델 학습·튜닝을 반복하지 않았으며56단계는 수행하지 않았다. 실행: run_api.py, http://127.0.0.1:8000/ . 검증용 서버는 완료 후 중지한다.

## 구현과 연결

- M08~M14 연구7개 화면, M19 이력·비교·그래프 모아보기, M21 시스템 정보, M07 연구 예측 보충을 연결했다. 목적·가설(근거 없는 사전 가설은 탐색적이라고 명시)·실제 표·원문·해석·한계를 제공한다.
- 16개 원문 모델/5개 지표(MAE,RMSE,MAE_7days,Bias,WAPE), Farm A/B/C, RF-0/A/B/C, HARD/EXPECTED, Hybrid, 상대 재고 대용 모델, 악화 사례, 중요도, 백테스트·워크포워드·부트스트랩·날짜 규칙·월별 안정성을 조회한다.
- 신규 등록263개=CSV122·문서29·그림112. 전체 등록373개={'csv': 171, 'png': 153, 'text': 49}. 전체 그림153개는50단계 원본 목록과 경로가 정확히 같으며 복제하지 않았다. 갤러리는12개씩 지연 요청하고 연구/보존 실행을 구분한다.
- 공통 사전165개(61개 추가). 원어·단어별 의미·정의·수식·근거 있는 예시·활용·해석·한계와 툴팁/클릭·키보드/화면 하단/사전 검색을 연결했다.
- 기존 DataTable, GraphDialog, CSV 다운로드, WebJobs, 결과 저장·실패 보호, AnalysisService.evaluate_forecast를 재사용했다. 임의 경로는 허용하지 않고 식별번호와 NULL·원정밀도 문자열을 보존한다. 비교 차이는Decimal로 계산한다.
- 대용량 상세는 자동 로딩하지 않는다. 모델·과거 평가 기준일 등 명시 조건과 서버 조회 한도를 적용한다. 서버 필터링에 원본 순차 스캔 시간이 들 수 있다.
- 현재 이력17개(과거 스냅샷6+웹11), 실제 원문 상태를 보존하여 성공/실패/중단을 구분한다. 미기록 모델 버전/입력 지문은 확인 불가이다. 조건 차이·부분 범위를 표시하고 오른쪽−왼쪽 차이를 성능 향상으로 단정하지 않는다. 비교CSV는 현재 페이지이며 전체 원문은 개별 표에서 받는다.

## 실행과 검증

- 신규 테스트16건 통과(40.169초), 최종 읽기/메타데이터 테스트15건 통과(7.551초).
- 기존 회귀:51단계32건,52단계26건,54단계16건,53단계 관련12건,기존 API35건 모두 통과. 각 로그를 보존했다.
- 실제 HTTP 333건 예상 상태 통과. 전체153 PNG 헤더/등록 경로/다운로드 헤더,16모델 원문 수치,필터된189예측행,대용량 무조건 조회 차단,기존 API/docs/redoc/openapi 및 실패 보호를 확인했다.
- 실제 브라우저:16개 모델 표·용어 모달·하단 설명·사전 검색·연구 메뉴·이력 비교·CSV·그림 확대/다운로드/분석 이동·시스템 상태 조회를 확인했다. 최종console error0. 상세 범위는 browser_validation_55.json.
- 웹 버튼 실제 실행: 60c127b2e514426785523ad78e8cfa80, 8.104768초. 저장 TWO_STAGE_RF_HARD의2025-11-20 기준일27상품×7일189행을 기존 평가기로 재집계했다. 부분 실험이며 전체360기준일 성능과 구분한다. 모델 버전은 원본에 없어 미기록으로 저장하며 현재 운영 모델 버전을 임의로 넣지 않는다. 신규 예측·학습0회.
- WRONG_MODEL 의도 실패 34862469df764aee9342d76f03d9e2bb를 기록했고 이전 정상 결과의 해시는 유지됐다. 서버 재시작 후 성공 결과를 재조회했다.
- 최종 브라우저에서 발견한 시스템 메뉴의 직전 연구 출처 잔류를 초기화하도록 수정했고 재접속 후 확인했다.

## 34개 체크리스트와 제한

web_catalog_status_55.csv에34개 항목을 모두 대조했다. 분석 주제 저장 조회는34/34 연결되어 있으나, 이를 모든 원문 파일의 직접 등록이나 모든 재학습 기능 구현으로 해석하지 않는다. 55단계 대상 연구 원문은 모두 등록했다. 이전 단계에서 요약/최신 실행 스냅샷을 사용하여50단계의 특정 원문 경로를 직접 등록하지 않은 항목: A001, A008, A009, A010, A026, A027, A028, A029, A030, A031, A033. 정확한 원문 경로 목록을 체크리스트에 별도 열로 남겼다. 예: 원본 월별 두수 대신 기존 정리된 두수 자료, 재고 루트 결과 대신 최신 보존 실행 스냅샷이다. 이 범위를 새 연구나 이전 화면 일괄 재구현으로 확대하지 않았다.

일반 실행에 안전하게 추가 연결한 것은 저장 예측의 지표 재집계이다. 회귀 재적합·모델 학습·튜닝·부트스트랩 재실험·월별 재학습 연구는 별도 승인 대상으로 안내한다. 신규 웹 실행에 PNG가 없으면 저장 표 조회 그래프를 사용하며 다른 연구 그림을 그 실행 결과로 붙이지 않는다.

HARD의 모든 지표 우월성이나 통계적 확정성을 주장하지 않는다. HARD−RF-B MAE95%구간은−0.4679248506~0.0213412895kg으로0을 포함한다. 고정 주문 주기 모의 자료, 반복 탐색 평가 구간, 보조 두수 자료 의존, 농가 초기/실제 잔량·수령일 미확인 및 상대 재고의 운영 한계를 원문과 함께 표시한다. 현재 화면 조회는 연구를 다시 검증한 새 통계 실험이 아니다.

모든 그래프를 눈으로 개별 검수하거나 모바일 기기 전체를 실측하지 않았다. 기존10개 API/OpenAPI를 유지하며 분석 UI의 정적 자원은 로컬이다. 기존 Swagger의 외부 CDN 의존은 별도 사항으로 남긴다.

## 보존과 파일

기존2828개 파일의 size·mtime_ns, 코드/AGENTS 167개 SHA256을 비교했다. 삭제0, 허용 밖 변경0. 원본/V2/V3/V4 Oracle CSV·기존 모델·연구 결과·보고서·ZIP·AGENTS는 보존했다. 대용량 기존 데이터 전체 해시 재계산을 했다고 주장하지 않는다. 기존 소스는 웹 연결17개 파일만 수정했다. 신규 성공/의도 실패 실행은별도 ID로 저장했다.

수정 목적: 등록 조회·연구 필터·무학습 평가 실행·조건 비교·공통 UI 및 용어 연결. 기존 JS 공통 모듈의 일부는 캐시 버전55 변경이다. 정확한 수정/신규 실행 파일:

- `C:\PythonStudy\FeedForecast\api\web_execution_routes.py`
- `C:\PythonStudy\FeedForecast\api\web_routes.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_jobs.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py`
- `C:\PythonStudy\FeedForecast\web\catalog\datasets.json`
- `C:\PythonStudy\FeedForecast\web\catalog\menus.json`
- `C:\PythonStudy\FeedForecast\web\glossary\terms_ko.json`
- `C:\PythonStudy\FeedForecast\web\templates\layout.html`
- `C:\PythonStudy\FeedForecast\web\static\css\app.css`
- `C:\PythonStudy\FeedForecast\web\static\js\app.js`
- `C:\PythonStudy\FeedForecast\web\static\js\basic.js`
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js`
- `C:\PythonStudy\FeedForecast\web\static\js\inventory.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\common.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\glossary.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\graph.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\table.js`
- `C:\PythonStudy\FeedForecast\feedforecast\web_research.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_history.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_research_evaluation.py`
- `C:\PythonStudy\FeedForecast\api\web_research_routes.py`
- `C:\PythonStudy\FeedForecast\web\static\js\research.js`
- `C:\PythonStudy\FeedForecast\web\static\js\history.js`
- `C:\PythonStudy\FeedForecast\web\catalog\research_pages.json`
- `C:\PythonStudy\FeedForecast\web\catalog\graph_gallery.json`
- `C:\PythonStudy\FeedForecast\web\catalog\archive_runs.json`
- `C:\PythonStudy\FeedForecast\web\catalog\research_evaluation.json`

완료 증거·체크리스트·보존 결과는본 폴더, 신규 검증 스크립트는 tests/stage55, 전체 경로·용량·SHA256은 output_manifest_55.csv에 기록한다. 모델 재학습,Oracle접속,56단계 작업은 수행하지 않았다.
