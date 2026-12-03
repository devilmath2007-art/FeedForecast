# FeedForecast — 51단계 공통 웹·대시보드 구현

기존 FastAPI 한 서버에서 `/` 웹 화면을 제공한다.51단계의 공통 모듈, 저장 결과 기반 종합 대시보드와 주요 용어 사전까지 구현했다. 실제 신규 분석/일괄 분석/이력 저장과19개 나머지 메뉴의 전용 화면은 준비 중으로 표시한다.52단계 이후는 진행하지 않았다.

## 실행과 구현 파일

프로젝트 폴더에서 기존 Python 환경으로 `python -B -X utf8 run_api.py`를 실행하면 `http://127.0.0.1:8000/`에 접속한다. 다른 작업 디렉터리에서는 인터프리터와 run_api.py의 본인 복사본 전체 경로를 지정할 수 있다. 별도 프런트 서버·Spring·React·CDN·새 라이브러리는 도입하지 않았다. 검증용 서버(PID27104)는 확인 후 종료했으므로 직접 실행하면 된다. 종료는 자신이 실행한 콘솔의 Ctrl+C다.

기존 코드 수정은 api/main.py의 웹 연결2줄뿐이다. 신규 구현 및 공통 모듈:

- `C:\PythonStudy\FeedForecast\api\main.py`
- `C:\PythonStudy\FeedForecast\api\web_routes.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py`
- `C:\PythonStudy\FeedForecast\web\catalog\datasets.json`
- `C:\PythonStudy\FeedForecast\web\catalog\menus.json`
- `C:\PythonStudy\FeedForecast\web\glossary\terms_ko.json`
- `C:\PythonStudy\FeedForecast\web\static\css\app.css`
- `C:\PythonStudy\FeedForecast\web\static\js\app.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\common.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\glossary.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\graph.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\table.js`
- `C:\PythonStudy\FeedForecast\web\templates\layout.html`

화면은 왼쪽21메뉴·그룹 접기, 상단 저장 자료 버전/기준일/모델/분석 상태, 중앙 조건/7개 카드/그래프/상세 표/해석, 하단 용어로 구성한다. 흰색·연한 회색과 남색·파란색을 사용한다. 좁은 화면은 메뉴 서랍과 단일 열로 전환하고 표만 내부 가로 스크롤한다.

## 실제 저장 값과 조회 계약

다음은 실제HTTP 응답의 원정밀도 값이며 화면은 표시용으로 반올림한다. 수치를 화면 코드에 넣지 않았다.

| 항목 | 저장 CSV 합계/값 |
|---|---|
| predicted_7d_kg | 282379.0894902978267 |
| available_stock_kg | 261997.7299999999987 |
| safety_breach_products | 14 |
| shortage_products | 8 |
| unmet_demand_kg | 28193.779097204320805 |
| first_shortage_date | 2026-11-23 |
| partial_purchase_kg | 44663.497239890555568 |

기준일 `2026-11-21`, 예측 `2026-11-22~2026-11-28`, 학습 종료 `2026-11-20`. 동일 버전·기준일과 상품 범위를 확인하고 BASE 행만 집계한다. Decimal로 저장 문자열을 합산하며 화면량을 재계산 입력으로 쓰지 않는다. 비교는 기존 latest_run의 수량과1e-7kg 이내, 위험표의 미달/부족 개수·최초일은 원문과 일치했다. 부동소수 CSV 원문의 끝자리와 표시2자리의 차이는 보존한다.

사업자/상품은 요약·그래프·표에 적용한다. 농가/기간은 지원하는 상세 표에만 적용하고 화면에 범위를 명시한다. 전체7일 예측에서 하루를 필터링해도 요약의7일 정의를 바꾸지 않는다. 자료 기준일 다음 날과 실제 달력 내일(KST)을 따로 표시한다. 현재 입력 전체 해시를 재검증하지 않았으므로 최신성은 확인 불가로 표시하고 활성 모델 버전 동일/변경만 작은 포인터로 비교한다.

신규 웹 GET은 `/web-api/config`, `/web-api/dashboard`, `/web-api/table/{dataset_id}`, `/web-api/download/{dataset_id}`, `/web-api/graph/{graph_id}`다. 기존 API10개·Swagger·ReDoc·OpenAPI를 보존하고 웹 경로는 분석 OpenAPI에서 제외했다. dataset/graph ID는 등록 목록만 허용한다. 현재 registry는 대시보드/필터용9CSV+1PNG에 한정한다. 임의 파일 경로, 상위 경로/Windows 절대경로, 프로젝트 밖 symlink 결과를 거부하며 파일 누락 때 원본 프로젝트로 우회하지 않는다. 과거 pointer의 절대경로는 현재 root의 runs/version/base/run명으로만 재해석한다.

등록 CSV는 사용자가 해당 표를 요청할 때만 읽고 서버에서 검색·정렬·필터·페이지 처리한다. 페이지는 최대100행이다. 서버 메모리 보호를 위해 등록 자료20MiB/5만행 제한을 둔다. 미래의 대용량 연구 상세표는 전용 streaming/index reader를 연결해야 하며 현재 등록/노출하지 않았다. 제한을 넘으면413 안내하며 축소 샘플을 전체 결과처럼 반환하지 않는다. 브라우저에 전체 연구 CSV나 모델/npy를 전달하지 않는다.

정수 ID·사업자번호는 JSON/JS에서 문자열로 유지하고 ID 정렬은 서버 Decimal을 사용한다. NULL은 —, 실제0은0.00으로 구분한다. CSV는 필터 결과 전체와 원정밀도/원문 문자열을 UTF-8 BOM으로 다운로드한다. Excel의 자동 숫자 추론은 별도이므로 텍스트 열 가져오기를 안내한다. 등록 원본 데이터의 수식 같은 문자열을 Excel이 실행할 수 있는 정책은 외부 실자료 연결 전에 별도 안전 다운로드 규약 검토가 필요하며 원본을 수정하지 않았다.

공통 그래프는 실제 저장 주간 CSV에서 사업자별 SVG를 만들고 축/단위/범례·확대 모달·배율을 제공한다. 등록된 기존 PNG도 원본 조건/현재 필터 미반영을 명시하고 확대한다. 공통 표는 컬럼별 정렬·검색·페이지·사업자/상품/농가/기간·CSV·누락/오류 처리를 제공한다. 신규 실행 선택 화면은 준비 중 설명과 비활성 개별/일괄 버튼만 제공하고 가짜 성공/진행률을 반환하지 않는다. 진행 상태·경과 시간·완료/실패 모듈은 현재 실제 저장 조회에 사용하며 실제 분석 작업 연결은 후속 범위다.

## 공통 용어

단일 terms_ko.json의18개 용어를 tooltip·클릭/키보드 모달·화면 하단·전체 검색에서 재사용한다. 영어 원어·단어별 뜻·한글·정의·수식·계산예시·활용·해석·한계·근거를 관리한다. 대시보드 수요/가용/안전/미충족/부분발주/기준일/kg, MA7/14/30·MAE/RMSE/Bias/WAPE·Random Forest·TWO_STAGE_RF_HARD·NULL을 연결했다. 계산 설명 예시는 기존38단계 보고서의 수식 예시를 인용해 프로젝트 실측값과 구분했다. 표 제목/모델 정보에도 도움말을 연결하며 이후 화면의 나머지 용어는 추가해야 한다.

## 실제 검증 결과

- 신규 웹 단위/경계32개 PASS:7개 분석 메서드와 _legacy.operational을 호출 차단한 상태에서 웹 조회 전 경로를 검사했다. 해당 호출0, 모델 로딩0, 기존 Resources의 데이터 bundle 미로딩을 확인했다.
- 기존 API 회귀35개 PASS. 기존 OpenAPI JSON 완전 동일. 기존 전체 연구/15표 분석 재실행은 하지 않았다.
- 실제 run_api.py 소켓HTTP22개 PASS: 웹/표/CSV/PNG/상태/Swagger/ReDoc/OpenAPI와 미등록 자료 거부. 기존4개 GET 정상, 기존6개 POST는 body 미제공422로 경로/계약만 확인했다. 성공 수요 예측/통합 분석은 호출하지 않았다. 기존46·47의 양수 분석 회귀 근거를 재사용한다.
- Node JS 문법 검사와19자리 ID/앞자리0/NULL/0 표시 검증 PASS.
- 실제 브라우저19개 관찰 PASS: 표 검색9행/2페이지7행, 사업자2의9행과 막대1개, 농가/상품/하루 조합1행, CSV 실제 다운로드, SVG125% 확대/원본PNG, 메뉴21개/접기/준비 중 안내, 용어 클릭·키보드 tooltip/모달·하단·MAE 검색, 작은 viewport375px에서 전체 pageWidth375px, 신규실행 비활성, 오류/복구. 초기 모바일 가로 넘침을 공통 CSS에서 보완해 재확인했다.

실제 마우스 hover 조작과 물리 터치 장비는 별도 미검증이며 동일 tooltip 표시 함수의 focus/click은 실제 확인했다. 브라우저 성공 동작·의도한 오류/복구 후 error 로그는0이었다. UI의 JS/CSS·글꼴·PNG·수식은 로컬/기본 자원이고 CSP도 self로 제한한다. OS 인터넷을 실제 끊는 시험은 하지 않았으므로 완전한 네트워크 단절 실증과 구분한다. 기존 Swagger/ReDoc는 프레임워크의 외부CDN 자원이 있어 해당 문서 UI의 완전 오프라인은 이번 공통 웹 보증에 포함하지 않는다. 이들 기능의 기존 경로는 유지한다.

## 보존·체크리스트·남은 범위

기존2613개 파일 중 승인된 api/main.py 하나만 변경됐다. 나머지2612개는 크기/mtime 동일, 누락0이다. 운영 코드·AGENTS.md의 SHA256도 승인된 main.py 외에는 동일하다. 데이터·모델·과거 보고서·ZIP·50단계 체크리스트를 수정하지 않았다. 대용량 데이터/모델 전체 해시를 이번에 다시 계산한 보증은 아니다.

50단계34개 분석 항목의 ID를 유지한 **web_catalog_status_51.csv**에서 대시보드 저장 조회, 주요 용어 사전과 나머지 미구현을 구분했다. 다른19개 메뉴는 이동/준비 중 안내만 구현했으며 연구 상세 화면이 완료됐다고 표시하지 않았다. 원래50단계 CSV는 보존했다.

52단계 연결을 위한 공통 기반은 준비됐다. 이후 분석별 상세표/그래프·용어 추가, 대용량 reader, 실제 개별/일괄 분석 실행 조정, 새 이력 저장·조회/작업 상태가 남아 있다.52단계를 실행하거나 외부 Oracle·인증/권한·운영 모델 학습을 추가하지 않았다. 다음 작업은 별도 사용자 지시에 따른다.
