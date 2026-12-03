# 52단계 기초 통계·농가 분석 웹 구현

M02~M06 5개 화면, 50단계 체크리스트 A002~A011 10개 항목의 저장 결과 조회를 구현했다. 52단계에서 종료한다.

## 연결 범위

|메뉴|실제 연결 내용|
|---|---|
|M02|V2 원본 안내·V3/V4 설명서, 검증·빈 테이블·상품 대응·배분/발주 정책|
|M03|V4 일별 확정 주문 및 월별·연도별 합계·요일 패턴|
|M04|평균·표본분산·표준편차·변동계수·무주문일|
|M05|동일 사업자 상품간 상관·산점도·MA7/14/30, 기존 연구 그림|
|M06|농가별 전체/성장단계 두수·주문 주기/수량·소비량·기존 회귀 결과와 한계|

등록 자료는 CSV18개(기존8+새 조회표10), 기존 원문15개, 기존PNG28개다. 기존 파일51개와 새 조회표10개를 연결했다. 원그림을 재생성하지 않았다. 기존 로그에 없는 분산 등은 별도 경량 조회표로만 보완했다. 조회표 생성 코드는 tests/stage52/build_views.py이며 서버 진입 시 실행되지 않는다. 기존 연구 실행기·모델 학습은 호출하지 않았다. 연결별 정확한 경로는 web/catalog/basic_pages.json, datasets.json 및 view_lineage_52.json에 기록했다.

## 공통 기능과 정확성

51단계 DataTable에 선택적 prefix를 추가해 표·검색·정렬·페이지·필터·CSV를 재사용했다. GraphViewer 확대와 실제 SVG 선/산점도, 공통 용어 모듈·상태 모듈을 재사용했다. 추가43개·전체61개 용어를 단일 사전에서 관리한다. 표 머리글·화면 제목·본문·원문에 용어를 연결하고 마우스/키보드/클릭·터치, 하단 상세, 전체 사전 검색을 제공한다. 원문은 text node로 안전하게 표시한다.

식별자는 문자열, NULL은 —, 계산값과 표시 반올림을 구분한다. CSV는 원정밀도다. 로그 추출 회귀값은 원로그4자리 정밀도이며 재추정값이 아니다. V3/V4 버전 배지·자료 경로를 구분한다. 전체기간 기술통계와 학습기간 전용 계수는 별도 자료다. 분산은 ddof=1, 소비 누락일은0으로 넣지 않으며 MA 초기기간은NULL이다. 두수는 원본월 시작일+1421일, 보수적 이용가능일은 다음 원본월 시작일+1421일이라는 가정이다. 실제 공개일을 확인한 것은 아니다. 월·연 정적 표 날짜 필터는 버킷 시작일 기준이며 부분 달/해를 명시했다. 정적 전체기간 요약의 미지원 기간 필터는 비활성/400 처리한다.

등록 자료만 읽는 GET 화면/원문/조회 그래프 경로를 추가했다. 표는 최대100행 페이지, 그래프는 최대2000점으로 제한하며 대용량 전체를 브라우저에 전달하지 않는다. 현재 입력 전체 해시를 매번 대조하지 않으므로 저장표의 최신성을 확인 불가로 표시한다. JS 모듈 갱신 시 이전 브라우저 캐시가 남는 현상을 확인해 버전 쿼리와 static no-cache를 적용했다.

## 대시보드 2740.29kg 조사

현재 저장 이력에서 사업자1·상품1 필터로 2740.29kg이 재현된다. 사업자1 전체9상품은99798.28kg, 전체3사업자27상품은282379.09kg이다. 기존 합산 계산은 유지했다. 과거 사용자 화면의 실제 필터·확장 상태는 확인할 수 없어 원인을 단정하지 않는다. 적용 범위·미적용 조건·기준일·예측/재고 실행ID를 화면과 확대 그래프 캡션에 표시했다. 예측 실행ID는 forecast_20261127T150809_457c7484, 재고 실행ID는20261127T160036_1cf964b2, 기준일은2026-11-21이다. 정상 브라우저에서 흰 배경과 어두운 글자가 읽히고 전체3개 막대가 표시된다. 확장 프로그램 영향은 확인 불가다.

## 실제 검증

- 신규26개, 기존 공통웹32개, 기존 API35개 테스트 통과.
- run_api.py 실제 서버에 HTTP89건 전부 통과. 기존 OpenAPI 계약과 Swagger/ReDoc 유지.
- 실제 브라우저에서 메뉴·표·검색·복합 필터·CSV 다운로드·실제 그래프·확대·기존 PNG 대표 그림·3가지 용어 기능·전체/부분 대시보드 확인. 콘솔 오류 없음.
- 신규 분석·학습 진입을 테스트에서 차단해 조회 경로의 미실행 확인. 별도 연구 전체 재실행 없음.
- 기존 파일 보존 비교 통과. 크기·mtime_ns와 대상 코드 SHA256 방식이며 모든 대용량 파일의 내용 해시를 다시 계산한 것은 아니다. 기존 데이터·모델·보고서·ZIP 및 AGENTS는 변경 없음.
- 검증용 서버는 종료했다. 사용자는 기존 run_api.py로 http://127.0.0.1:8000/ 에 접속할 수 있다.

## 미연결 및 제한

신규 분석·일괄 실행·임의 기간 재집계/새 이력 저장은53단계 연결 대상으로 명시하고 비활성 상태를 유지한다. 자동 재학습이나 가짜 성공 응답은 없다. 과거 회귀/모의 고정 주문 주기 결과는 인과관계·현장 성능을 보장하지 않는다. 별도 학습 승인 없이 회귀 재적합을 실행하지 않았다. 다른 예측·재고 상세 메뉴는51단계 상태를 유지한다. 53단계 작업은 수행하지 않았다.

## 변경 파일

- `C:\PythonStudy\FeedForecast\api\web_routes.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py`
- `C:\PythonStudy\FeedForecast\tests\stage51\test_web.py`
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

신규 실행 모듈:
- `C:\PythonStudy\FeedForecast\feedforecast\basic_web_analysis.py`
- `C:\PythonStudy\FeedForecast\web\static\js\basic.js`
- `C:\PythonStudy\FeedForecast\web\catalog\basic_pages.json`

web_result_store는 조회 범위/자료 메타데이터, web_routes는 허용목록 GET/캐시, basic 모듈·카탈로그는 화면 연결, 공통JS/CSS/HTML은 재사용·가독성·용어 연결을 위한 수정이다. stage51 테스트는 사전18개 고정 개수 대신 기존18개 필수ID 보존을 검증하도록 변경했다. 신규 도구/검증 스크립트는 tests/stage52에 있다. 산출물은 본 보고서와 같은 폴더의 manifest로 확인한다.
