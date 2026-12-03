# 60-1 공통 조회 상태 수정 및 검증

U01·U02·U07·U12를 수정했다. 기준은 기존59단계 통합 보고서의 해당 재현이며 전체 문제 조사는 반복하지 않았다. 다른11개 문제는 수정하지 않았다.

## 변경

- DataTable은 자료ID·조회조건의 불변 스냅샷과 확정 검색어를 사용한다. 정렬·페이지·표 검색·CSV가 상단 미적용 입력이나 Enter 전 검색어를 읽지 않는다.
- QueryState는 입력 미적용/조회중/적용완료/EMPTY/FAILED 및 요청 세대를 관리한다. 새 조회/실패/메뉴 전환 때 이전 그래프·확대·표·메타정보·CSV를 정리하고 오래된 응답/오류는 무시한다.
- 이력 비교는 좌우 실행·표·페이지 스냅샷과 요청 순서를 검사한다. 새로 조회도 비교를 무효화하며 CSV 내보내기 직전에 현재 조건을 재검사한다.
- 정상 빈 그래프 응답은 기존404를 유지하고 EMPTY_RESULT/state=EMPTY를 추가한다. UI는 자료 없음으로 표시한다. 역전기간/미등록 자료/미지원필터/서버 장애는 FAILED로 유지한다. 기존 분석 API10개/OpenAPI는 동일하다.
- 대시보드 요약의7일/사업자·상품 범위, 상세 농가/기간 및 검색·페이지 범위, 고정 연구표/PNG 생성 당시 범위는 유지하고 표시한다. 수량을 재생성하거나 모델을 적합하지 않았다.

## 기존 재현 경로별 기대값과 실제 결과

|ID/경로|수정 전 기대값|수정 후 실제 검증|
|---|---|---|
|U01 M03 필터 변경→정렬|명시 조회 전에는 마지막 적용 범위 또는 명확한 미적용 표시|상품1 입력 후 정렬해도 전체49,302행·전체 그래프·전체CSV 유지, 입력 미적용 안내. 조회를 누르면상품1의1,826행으로 모두 적용|
|U01 검색·페이지·CSV|상단/검색창의 미확정 값을 다음 페이지가 몰래 적용하지 않음|상품1 적용 후 입력만상품2로 바꿔도검색CSV는상품1. 확정검색2026-11은21행, 다음페이지1행. 검색창을2025로 바꾸되Enter 전에는페이지2/2·CSV q=2026-11 유지|
|U01 M07 농가 변경→정렬|농가4 적용 후 미적용 농가1이 표/CSV에 섞이지 않음|요약234.48kg·상세7행·CSV farm_id=4 유지, 미적용 안내|
|U01 M15 사업자/상품 변경→정렬|전체 그래프와 표/CSV 범위 일치|전체189행과scenario=BASE 유지. 사업자2/상품10은 입력 미적용으로 표시|
|U01 연구 모델 변경→정렬|마지막 적용 모델과 그래프/CSV 일치|HARD 적용 뒤RF-C 입력만 바꿔도HARD 그래프·CSV 유지|
|U02 M03 정상→역전기간|이전 그래프·확대·CSV를 현재 실패 결과로 표시하지 않음|그래프0개·확대disabled·CSV href없음·FAILED. 정상 월 재조회는1행/1점으로복구|
|U02 M07 범위 밖 농가|이전 예측량·메타정보·그림/다운로드 제거|수량—·메타 현재결과없음·그래프0·확대disabled·CSV없음|
|U02 M15 미저장 시나리오|이전 재고 표/메타정보/CSV도 제거|메타/범위현재결과없음·그래프0·표페이지빈값·CSV없음. 미지원 시나리오 선택 문제U14 자체는 미수정|
|U02 연구 상세 필수 모델 누락|이전 그래프 잔류 방지|413 안내 후그래프0·확대disabled·CSV없음. 미지원 기능과 실제조회실패를구분|
|U07 비교 중오른쪽 변경|늦은 이전 응답을 무시|LOT8,475행 비교 요청 중archive_2로바꾸자차이표/페이지빈값·CSVdisabled 유지|
|U07 이력 새로조회|선택 초기화와 비교 캐시/CSV를 함께 무효화|좌우빈값·차이표0·페이지빈값·CSVdisabled|
|U07 정상 비교|정밀도/페이지별CSV 보호|동일 재고일별표1,323행 정상비교. 실제다운로드20행의차이모두0. 캐시/현재조건불일치내보내기는단위테스트로차단확인|
|U12 정상 빈 월선택|빈자료를 서버장애/0kg성공으로표시하지않음|월시작일범위밖2026-11-10~20→표0행·그래프자료없음·EMPTY/오류숨김. 역전기간은FAILED 유지|

실제 브라우저는127.0.0.1:8160에서 M01/M03/M07/M08/M15/M19를 사용했다. 자동화 로케이터의 중복 링크는 #nav로 좁혀 검증했고 제품 오류로 세지 않았다. 최신 코드 재로딩 후 검색/페이지·이력 초기 상태·콘솔error/warn0을 확인했다. 모든기기/모든조합 전수 검증은 아니다.

## 테스트

- 기존51단계 관련 회귀: 32개 통과(2.126초).
- 기존52단계 관련 회귀: 26개 통과(5.126초).
- 기존54단계 관련 회귀: 10개 통과(1.411초).
- 기존55단계 관련 회귀: 15개 통과(12.438초).
- 기존42단계 관련 회귀: 35개 통과(38.002초).
- 신규 Node 상태/순서역전/스냅샷/내보내기 테스트11개 통과. 작은 DOM/fetch 대역으로 지연·실패 순서를 결정적으로 검사했으며 브라우저 검증을 대체하지 않았다.
- 신규 HTTP 빈결과/실패 구분/OpenAPI 계약 테스트1개 통과(복수 입력 사례 포함).
- 합계 기존118개+신규12개 통과. JS11케이스와 Python119메서드를 합친 수치이다.
- 변경JS 및 새JS테스트 node --check, 변경/새Python AST 검사를 통과했다. 이전 연구·모델 학습은 재실행하지 않았다.

## 변경 파일

- `C:\PythonStudy\FeedForecast\api\web_research_routes.py`
- `C:\PythonStudy\FeedForecast\api\web_routes.py`
- `C:\PythonStudy\FeedForecast\feedforecast\basic_web_analysis.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_research.py`
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py`
- `C:\PythonStudy\FeedForecast\web\static\js\app.js`
- `C:\PythonStudy\FeedForecast\web\static\js\basic.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\common.js`
- `C:\PythonStudy\FeedForecast\web\static\js\components\table.js`
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js`
- `C:\PythonStudy\FeedForecast\web\static\js\history.js`
- `C:\PythonStudy\FeedForecast\web\static\js\inventory.js`
- `C:\PythonStudy\FeedForecast\web\static\js\research.js`

신규 테스트:
- `C:\PythonStudy\FeedForecast\tests\stage60_1\test_empty.py`
- `C:\PythonStudy\FeedForecast\tests\stage60_1\test_query_state.mjs`

정확한 이전/이후 소스SHA256은change_manifest.csv, 변경내용은changes.patch, 원본코드백업은backup에 보존했다. 기존59단계 통합 보고서는 수정하지 않았다.

## 보호·미해결·종료

- 기존2,998개 파일 중허용한소스13개만변경했다. 허용밖변경/삭제/예상밖새파일0건, 신규테스트2개와이폴더의점검자료만추가했다. 원본/V2/V3/V4·모델·연구결과·기존보고서·ZIP·AGENTS는크기/수정시각기준동일하다. 전대용량파일의새해시검사는아니다.
- 검증서버는새분석POST/예측/재고계산/학습진입을메모리에서차단했다. API회귀의정상/오류계약과작은합성평가지표검사는연구재실행이아니다. 실제운영추론·원연구·모델재학습·Oracle연결·라이브러리설치는하지않았다.
- 미해결은U03/U04/U05/U06/U08/U09/U10/U11/U13/U14/U15이다. 특히실행상태poll의최초서버예외U04는수정하지않았다. 기본값/연구ID/원본PNG범례/용어BASE문구/새연구그래프·최신성계약등을이번수정에섞지않았다.
- 검증용서버를정상종료했다. 60-1완료,다음단계는진행하지않는다.
