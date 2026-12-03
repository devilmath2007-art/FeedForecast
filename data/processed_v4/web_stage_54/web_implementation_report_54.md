# 54단계 재고·위험·발주·시나리오 웹 연결 완료

M15 현재/예상 재고, M16 재고 위험, M17 부분 권장 발주·공급업체, M18 시나리오 비교를 구현했다. 50단계 체크리스트 A026~A031 6항목의 지정 자료를 모두 연결했다. 기존 CSV22개·연구 원문5개·PNG12개(총39자료)를 등록했고 새 그림이나 연구 결과를 재생성하지 않았다. 용어35개를 추가하여 전체104개이며 기존69개는 유지했다. 실제 프로젝트 자료에서 가져온 예시·정의·수식·해석·한계를 단일 사전에서 관리한다.

## 화면과 재사용

현재 장부/가용/제외 LOT 재고, 정상 예정/기한 경과 미입고, 확정 미출고,7일 물리 재고·순재고·안전재고, 안전재고 미달/최초 부족일/미충족, 순수 부분 발주량·시점, 후보 공급업체·조달 소요일, 권장 입고 전후 효과를 조회한다. 각 화면에 목적·실제 수치·출처·기준일·모델·저장 범위/현재 조회 범위·입력 예측 실행ID·해석과 한계를 표시한다.

기존 DataTable/GraphDialog/plotGraph/Glossary·검색/정렬/페이지/필터/원정밀도 CSV/상태/저장을 재사용했다. 기존 그림의 축·범례·단위와 현재 필터 미반영을 설명한다. 툴팁/클릭·키보드 상세, 하단 설명, 전체 사전에 연결했다. 그림 내부의 래스터 글자 자체는 별도DOM 요소가 아니므로 확대 캡션·용어 사전으로 설명한다. 동일 범위의 전체 합계는 상품 대체 가능량이 아니며 개별 위험은 상품 표로 확인한다.

시나리오는 기존7개 코드(BASE, RECEIPT_DELAY_1D, NO_FUTURE_RECEIPTS, OVERDUE_RECEIPTS_NEXT_DAY, OVERDUE_SHIPMENTS_UNSCHEDULED, SUM_INDEPENDENT, SUM_EMPIRICAL_DELIVERY)만 사용한다. 등록된 정상 예정 입고와 선택 시나리오에서 반영한 입고를 별도 표시한다. 입고 미확보 시 등록 예정139000kg이 있더라도 반영 입고는0kg이다. 시나리오는 발생 확률이 아니다.

## 명시 실행·일관성·보호

기존 AnalysisService.project_inventory→analyze_inventory_risk→recommend_purchase를 같은 예측 객체·컨텍스트로 호출한다. 53단계 WebJobs 실행기·실제 경과 시간·상태·불변 이력·outputs.export_result를 재사용한다. 기본 입력은 검증된39-1 전체 저장 예측이며53단계 portable v2 전체 예측도 선택할 수 있다. 사용자가 명시한 경우에만 현재 모델 예측1회를 계산하는 선택지도 제공한다. 일반 조회는 예측·재고 계산·학습을 실행하지 않는다.

같은 예측을 하위 단계마다 다시 계산하지 않는다. 모델·기준일·입력 identity·저장 해시를 기존 로더/서비스로 확인한다. 부분 농가/상품 예측은 사업자 전체 재고의 입력으로 거부한다. 재고 계산은 전체 수요/거래로 처리한 뒤 사업자·상품·시나리오 범위를 저장/표시한다. 부분 상품의 사업자/시나리오 위험 요약도 선택 상품에서 다시 집계한다. 농가/관측기간 필터는 재고 실행 입력으로 지원하지 않으며 명확히 거부한다. 상세 표의 미지원 필터는 오류로 안내하고 메뉴 전환 시 지원 표를 선택한다.

새 실행은 공통 이력 경로 `C:\PythonStudy\FeedForecast\data\processed_v4\web_runs_stage_53`에 별도 UUID 폴더로 저장한다. 기존53단계 이력·원본40단계·최신 전체 포인터를 변경하지 않는다. CSV의 NULL과0 및 식별번호 문자열을 보존하고 실행 경로는 현재 프로젝트/manifest 기준 상대경로다. 절대경로는 기존 감사 자료로만 남기며 원본 PC로 우회하지 않는다.

동시 검증용 앱 초기화가 살아 있는 RUNNING 작업을 중단 상태로 일시 오인하는53단계 공통 실행기 문제를 실제 검증에서 발견했다. 해당 실제 작업은 정상 완료됐으며 데이터를 변경한 문제는 아니었다. OS 파일 잠금(RunLease)으로 활성 작업을 구별하고 다른 실행기의 중복 요청을409로 거부하도록 보완했다. 프로세스 종료 시 잠금이 자동 해제된 경우에만 중단 이력을FAILED로 복구한다. 살아 있는 작업의 상태 보호·중복 거부·중단 복구 테스트가 통과했다. 분석 알고리즘은 변경하지 않았다.

## 날짜 지원 확인

날짜를 웹에 고정하지 않았다. 현재 인증 자료의 공통 완료일은2026-11-21, 운영 모델 학습 종료일은2026-11-20이다. 따라서 `training_to < forecast_base_date` 및 최소30일 이력을 만족하는 현재 범위는2026-11-21 한 날짜다. 한계는 현재 자료/모델 범위 때문이다. 지원 하한은 학습 종료일 다음 날과 연속 이력30일째 중 늦은 날, 상한은 실제 공통 완료일이다. 선택한 과거 기준일을 상한으로 잘못 축소하지 않도록 메타데이터 연결도 보완했다. 기존 날짜 검증을 다시 구현하거나 날짜를 임의 이동하지 않았다. 모의 메타데이터 단위 검사로 향후 여러 허용 날짜에서 상한이 고정되지 않음을 확인했다.

## 실제 실행 및 검증

|구분|결과|
|---|---|
|실제 웹 전체 재고·위험·발주·시나리오|103.464초 · 737573912aff4d9ab804d31b959db9cd|
|53단계 저장 예측 재사용·부분2시나리오|35.092초 · 3ed6d5bcc6104eb2a6ae66ea047b7600|
|예측 추가 실행/모델 재학습|두 실제 실행 모두 없음|
|기존 실제 결과와 신규 결과|14종 표 대조 통과(LOT8475·가용27·일별1323·위험189·발주189·공급후보54행 등)|
|실제 HTTP|75건 + 마지막 재시작 후8건 통과|
|신규 테스트|16개 통과|
|기존 테스트|공통웹32·기초26·실행기17·API35개 통과|
|마지막 변경 필수 검증|신규16·실행기 관련12·공통웹32·기초26개 통과; 기존 연구/모델 검증 반복 없음|

전체 실행의 서비스 단계 시간은 재고13.844초, 위험2.062초, 발주10.953초다. 총 시간에는 입력 읽기/인증·저장 예측 검증·내보내기가 포함되므로 단계 합계와 다르다. 당시 실제값을 그대로 기록했으며 시간을 줄이기 위해 설정을 축소하지 않았다.

BASE 가용 재고261997.73kg, 안전미달14상품, 부족8상품, 최초 부족2026-11-23, 미충족28193.7790972043kg, 부분 발주44663.4972398906kg이며 기존 결과와 일치한다. 입고 미확보는 부족18상품/미충족49261.9828270642kg이다. 최종 발주량은NULL이다. 화면은 표시용 반올림이며 CSV는 저장 정밀도다.

실제 브라우저에서4개 메뉴·신규 웹 실행·저장 이력 재조회·사업자/상품 필터·시나리오 비교·검색/정렬·CSV 다운로드·기존 그림/실제SVG 확대·원문·3가지 용어 기능을 확인했다. 최종 콘솔 오류 없음.12개 PNG의 HTTP/서명은 전부 확인했으나 각 그림 전체를 개별 육안 검사한 것은 아니다. 모바일 터치 하드웨어·OS 네트워크 차단 실험은 이번에 반복하지 않았다.

## 보존 및 제한

기존 2755개 파일의 크기/mtime_ns와 비수정 기존 코드·AGENTS SHA256에서 승인 범위 외 변경/누락 없음. 원본/V2/V3/V4 데이터·모델·기존 분석/보고서·ZIP·이전 웹 이력을 보존했다. 전체 대용량 연구 파일을 다시 해시한 검사는 아니며 운영 입력/모델 해시 검증은 기존 서비스를 활용했다. AGENTS.md는 변경하지 않았다.

운영 검토주기·단계 상품별 발주배수·MOQ·전체 보호기간 수요는 여전히 팀 협의/승인 사항이다. 부분 권장량과 가상 입고 효과는 실제 발주·입고·개선 실적이 아니다. DB 접속·테이블 변경·실제 거래·라이브러리 설치·학습·55단계는 수행하지 않았다. 검증 서버는 종료하고 기존 run_api.py로 http://127.0.0.1:8000/ 에서 실행한다.

## 파일과 산출물

기존 수정 파일(허용목록/필터/동적 날짜/공통 실행·잠금/화면 연결·용어·확대 목적):
- `C:\PythonStudy\FeedForecast\api\web_execution_routes.py`
- `C:\PythonStudy\FeedForecast\api\web_routes.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_jobs.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py`
- `C:\PythonStudy\FeedForecast\web\catalog\datasets.json`
- `C:\PythonStudy\FeedForecast\web\catalog\menus.json`
- `C:\PythonStudy\FeedForecast\web\glossary\terms_ko.json`
- `C:\PythonStudy\FeedForecast\web\templates\layout.html`
- `C:\PythonStudy\FeedForecast\web\static\js\app.js`
- `C:\PythonStudy\FeedForecast\web\static\js\basic.js`
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\common.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\glossary.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\graph.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\table.js`

신규 실행 파일:
- `C:\PythonStudy\FeedForecast\feedforecast\web_inventory.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_inventory_execution.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_run_lease.py`
- `C:\PythonStudy\FeedForecast\web\static\js\inventory.js`
- `C:\PythonStudy\FeedForecast\web\catalog\inventory_pages.json`

검증 스크립트는 tests/stage54, 완료 보고서/체크리스트/자료 연결 수/실제 실행 이력/HTTP·브라우저·보존 증거는 본 폴더에 있다. output_manifest_54.csv에 정확한 경로·용량·SHA256을 기록한다. 기존 보고서와 연구 자료는 수정하지 않았다.
