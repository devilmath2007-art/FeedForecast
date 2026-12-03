# 60-7 기간별 조회·집계 및 중요도 구현 완료

해결: **U09·U11, A03·A04·A05·A06·A07·A08·A10**. 지정 순서대로 기능 계약을 검증하고 다음 연결을 진행했다. 단계별 로그와 최종 회귀 로그를 이 폴더에 보존한다.

## 구현과 검증

|순서|구현|검증 결과|
|---|---|---|
|1 공통 기간 집계|web_period의 한 계산 경로를 표·그래프·CSV에서 재사용. 등록된8개 period67 조회 자료만 허용|기간·소속·버전 검증, 관측 일수·ddof=1·NULL/0 경계 통과|
|2 M01 기간 분리/A03|과거 관측 필터·집계표·그래프를 별도 패널로 제공. 기존 미래 예측 상세 기간을 명시|과거2021-12-20~2022-01-05 조회 후 미래2026-11-22~28와 예측합계282379.0894902978267kg 유지|
|3 M02/A04|V2·V3·V4별 실제 마스터·날짜·주문/소비 현황 조회|V2 B001/P001/F001·2018-01-01~09 조회, V3상품9개, V4상품27개. 버전 전환 시 날짜/ID 혼용 방지|
|4 M03/A05|일별 관측을 선택기간으로 먼저 자른 후 월·연 집계. 실제 포함 시작/종료와 관측 일수 제공|부분월12일/4371.46kg와5일/722.31kg, 부분연17일·합계·표/CSV/그래프 일치|
|5 M04/A06·A07|평균·표본분산·표준편차·CV·합계·중앙값·최소/최대·관측/무주문 일수·비율 및 통계항목별 비교 그래프|7일합계2225.88kg, CV표시115.41%. kg/kg²/%/일 단위 분리. 하루 표본의 분산/표준편차NULL, 평균0 CV NULL, 전체 미관측 합계NULL|
|6 M05/U09|기간별 짝 관측 상관·산점도·CSV 연결. 이동평균은 이전 관측을 포함해 계산한 뒤 표시기간 절단|2026-11-01~07:7짝/r=0.8985135435664033. 하루 상관NULL. 2021-11-29 MA7=215.74285714285716, MA30=NULL|
|7 M06/A10|기간 내 농가/상품 주문 사건·주기·주문량·소비량 및 관계 그래프. 두수는 기간 내 기록된 월 참고값|21일 소비관측, 주문3사건/평균간격9일, 소비564.63kg. 같은날 복수주문을 일별1사건으로 합산. 짧은 기간 간격NULL 유지|
|8 중요도/U11|저장 중요도 필터를 그대로 사용하고 모델·분류/회귀·월별로 계열 분리. 복수상품은 같은 조건의 동등비중 평균|RF-A/사업자1/상품1의17변수와 원문 표/CSV 수치 일치. 축·범례·확대 확인. 인과효과/모델 성능 우열로 해석하지 않음|
|9 명칭/A08|버전별 실제 사업자명·상품명·농가명과 원문ID 병기. 조회 CSV에도 버전·조회기간·해당 식별정보 포함|V2 앞자리0/B/F/P 원문과 V3/V4의 서로 다른 상품 의미 보존. 기존19자리ID/1.0 대응 회귀 통과|

기존 일별 수요표·마스터·확정 주문/상세·일별 소비·월별 두수·저장 중요도를 재사용했다. 운영 실행기에 묶여 있는 모델 준비/학습 경로를 호출하지 않고 버전별 조회를 공통화했다. 원연구 전체 기간 결과·회귀 계수·저장PNG는 갱신하지 않았다. 기존 저장 표도 계속 선택할 수 있으며 기간 집계와 기존 연구 설명을 구분했다.

## 변경 파일

- `C:\PythonStudy\FeedForecast\api\web_routes.py` (modified)
- `C:\PythonStudy\FeedForecast\feedforecast\web_period.py` (new)
- `C:\PythonStudy\FeedForecast\feedforecast\web_research.py` (modified)
- `C:\PythonStudy\FeedForecast\feedforecast\web_result_store.py` (modified)
- `C:\PythonStudy\FeedForecast\tests\stage52\test_basic_web.py` (modified)
- `C:\PythonStudy\FeedForecast\tests\stage60_7\test_period.py` (new)
- `C:\PythonStudy\FeedForecast\tests\stage60_7\test_period_state.mjs` (new)
- `C:\PythonStudy\FeedForecast\web\catalog\basic_pages.json` (modified)
- `C:\PythonStudy\FeedForecast\web\catalog\datasets.json` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\app.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\basic.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\components\graph.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\components\table.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\period_panel.js` (new)
- `C:\PythonStudy\FeedForecast\web\static\js\research.js` (modified)
- `C:\PythonStudy\FeedForecast\web\templates\layout.html` (modified)

기존12개 파일(기존 테스트1개 포함) 수정, 새 공통 모듈2개·테스트2개 추가. 정확한SHA256·경로는 change_manifest.csv, 변경 전 소스는 backup, 차이는 changes.patch에 있다.8개 period67 항목은 조회용 가상 자료이며 Oracle 테이블/컬럼/22개CSV를 추가·변경한 것이 아니다.

## 최종 검증

**136개 통과**: 신규 기간/수량/HTTP10개·조회상태4개, 기존51단계32개·52단계26개·55단계 연구조회15개·60-1 상태11개·60-2 조건6개·60-3 ID3개·60-4 그래프6개·60-5 모니터7개/조건5개·60-6 Python6개/JS5개. 변경 Python AST·JS 문법 검증 통과. 신규 테스트에서 모델 학습/예측/재고/평가 진입을 차단하고 호출0회를 확인했다. 과거 모델 연구 자체는 반복하지 않았다.

브라우저에서 M01~M06과M09의 대표 경로, 기간·버전·농가 조건, 표·단위·NULL·그래프 확대·CSV 링크를 확인했다. 정렬 때 미적용 상품2 대신 마지막 적용 상품1과 기간을 유지했다. V2→V3 전환 후9상품/정수문자열ID로 갱신되고 M03 이동 시V4의27상품을 복원했다. V2/V3 조회를 V4 운영 실행으로 잘못 가져오는 것을 명시적으로 차단했다. 실제 상태 기록은 browser_validation.json에 있다. 모든 기기/조합을 전수 확인한 것은 아니다.

초기 검증에서 발견한 날짜JSON 직렬화, V3 선택목록 결측값NaN, 버전 요청 후 메뉴 이동 경쟁, 짧은 기간에 유효 표가 있어도 그래프 점 부족을 전체 자료 없음으로 표시하는 경계를 수정했다. 마지막 상태 경계는 격리JS 회귀로 확인했다.52단계의 ‘기존61개 자료’ 검사는 신규 가상8개를 원자료 검증에서 분리하도록1줄 수정했으며 기존61개 검증은 그대로 유지했다. 초기 실패 로그도 basic52_initial.log에 보존했다. 최초 서버500(U04)의 과거 원인과 이번 신규 경계 수정은 별개다.

## 해석·보존·미해결

- V2는 원본 날짜/B·F·P ID/공통3상품/통합 모의 SHIPPED·OPEN 주문, V3는1421일 이동/사업자별3종(총9개), V4는사업자별 성장단계9종(총27개)이다. 버전 사이 날짜·ID·상품 의미·원문 정밀도를 자동 혼합하지 않는다.
- 관측 수요표의 확인된 날짜에서 무주문은0으로 계산한다. 소비 미수집은0kg로 채우지 않는다. 관측 일수는 유효 관측 수이며 통계는 표본분산 ddof=1이다. 주기는 선택기간 안의 서로 다른 주문일 사이만 사용하므로 짧은 기간은 충분한 사건이 없을 수 있다.
- 두수는 원본 월+1421일 참고 기록의 기간 내 평균이며 해당 월 기록이 없으면NULL이다. 미래 두수를 입력하거나 새 회귀를 적합하지 않는다. 기존 고정 연구표·회귀 계수·PNG는 생성 당시 범위를 유지한다.
- 표 검색/정렬/페이지는 표 전용 조건이며 그래프의 전체 선택기간 범위를 바꾸지 않는 기존60-1 정책을 유지·명시한다. 계산은 조회용 실수 정밀도, 표시는 반올림, 원본CSV는 불변이다. 신규 CSV에는 버전·조회기간을 기록한다.
- 보존 검사(캐시 제외 기존 파일 크기/수정시각)에서 허용한12개 외 변경·삭제·예상 밖 추가0건. 원본/V2/V3/V4·모델·연구 결과·회귀 계수·정정PNG·기존보고서·ZIP·AGENTS와60-1~6 산출물/정상 기능을 보존했다. 전체 대용량파일의 새해시 검사는 아니다.
- 범위 내 미완료 기능은 없다. 기존U04 최초 서버 내부500 원인은 여전히 미확정이다. 실제 타컴퓨터/실물 모바일 전수검증, 신규 실자료 추가·인증/ETL 갱신, 실제 Oracle 연결은 수행하지 않았다. 저장된 관측표를 넘어서는 미래 날짜는 지원한다고 주장하지 않는다.
- 연구 재실행·실제 신규 모델 추론·모델 재학습·Oracle 접속·라이브러리 설치0회. 검증서버 정상 종료. **60-7까지만 완료하고 종료한다.**
