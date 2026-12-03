# 60-6 U10 선택 결과 최신성 비교

## 구현

현재 선택한 저장 결과의 지문과 현재 입력 지문을 공통 모듈에서 비교한다. 현재 지문은 기존 WebJobs.signatures와 동일한 입력파일 집합을 공통 data_signatures로 추출하여 재사용한다. 현재 버전은 운영 설정의 ModelManager.info 메타데이터를 읽으며 모델 학습·추론·모델 쌍 로딩은 수행하지 않는다. 지문 수집 중 파일 상태가 바뀌거나 읽을 수 없으면 확인 불가로 처리한다.

- SAME/동일: 같은 전체 파일 집합의 유효 SHA256이 모두 같고 모델 버전도 같다.
- CHANGED/변경: 비교 가능한 입력 지문 중 차이가 있거나 모델 버전이 다르다. 나머지 항목이 확인 불가라면 그 상태도 별도로 표시한다.
- UNKNOWN/확인 불가: 저장 지문 없음, 누락/추가 파일 집합, 잘못된 지문, 현재 자료 읽기 실패, 모델 버전 미기록/확인 실패 등으로 전체 동일을 입증할 수 없다. 단순 data_id 일치나 일부 지문 일치를 전체 동일로 간주하지 않는다.
- 모델 동일은 버전 문자열 비교이며 모든 모델 파일의 무결성 인증과 구분한다. 동일은 선택 결과의 입력/버전 비교이지 모든 기준일·학습 조건·예측 성능의 인증이 아니다.
- 저장 범위 FULL/PARTIAL/UNKNOWN와 현재 조회 범위를 각각 표시한다. 부분 저장 결과 또는 전체 저장 결과의 필터 조회를 전체 최신 결과로 승격하지 않는다. 선택 실행ID·현재 비교 시각과 비교 파일 수도 표시한다.

새 읽기 전용 GET /web-api/freshness는 선택 kind/run_id만 비교한다. ‘마지막 전체 실행’을 고르는 history 호출을 판정에 사용하지 않으며 최신 포인터를 쓰거나 결과를 생성하지 않는다. 수요 예측·재고 분석·분석 이력 및 실행 결과 조회가 같은 FreshnessView/비교 모듈을 사용한다. 성공한 선택 결과가 표시되면 비교를 조회하며 ‘선택 결과 최신성 다시 확인’ 버튼으로 명시적으로 다시 비교할 수 있다. 실패/선택 변경은 이전 표시를 제거하고 오래된 응답은 무시한다. 실행 이력의 늦은 메타데이터 응답이 새 선택의 최신성을 덮지 않도록 세대 번호도 적용했다. 비교 오류는 저장 수치/그래프를 바꾸지 않고 최신성만 확인 불가로 표시한다.

기존 legacy 예측은 입력 지문이 기록되어 있지 않고 legacy 재고는22개Oracle CSV만 기록되어 있어 현재30개 전체 지문과의 동일 여부는 확인 불가다. 메타데이터를 보강한 것처럼 추정하거나 원본에 새 지문을 써넣지 않았다.

## 변경 파일

- `C:\PythonStudy\FeedForecast\api\web_execution_routes.py` (modified)
- `C:\PythonStudy\FeedForecast\feedforecast\web_freshness.py` (new)
- `C:\PythonStudy\FeedForecast\feedforecast\web_jobs.py` (modified)
- `C:\PythonStudy\FeedForecast\tests\stage60_6\test_freshness.mjs` (new)
- `C:\PythonStudy\FeedForecast\tests\stage60_6\test_freshness.py` (new)
- `C:\PythonStudy\FeedForecast\web\static\js\components\freshness.js` (new)
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\history.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\inventory.js` (modified)
- `C:\PythonStudy\FeedForecast\web\templates\layout.html` (modified)

기존6개 파일 수정, 새 공통 모듈2개와 테스트2개 추가. 변경 전 백업은 backup, 정확한SHA256·경로는 change_manifest.csv, 차이는 changes.patch에 기록했다. Oracle 구조·CSV·모델·연구·기존 보고서를 변경하지 않았다.

## 검증

자동 테스트53개 통과:
- 신규 Python6개: 동일 전체/부분·메타데이터 불변, 지문/모델 변경, 지문 누락·부분 기록·잘못된 지문·data_id만 있는 경우, 현재 자료/모델 확인 불가,3개소스 공통 HTTP 및 전체 최신 포인터 불변, legacy 증거 부족·잘못된 소스 거부.
- 신규 JS5개: 선택ID/조회 범위 전달, 오래된 응답 무시, clear 시 이전 표시 제거, 통신 실패를 확인 불가로 구분하고 다시 확인, 늦은 실행 결과가 새 선택을 덮지 않음.
- 기존60-1 상태11개,60-2 조건6개,60-3 ID3개,60-4 그래프6개,60-5 모니터7개/조건5개,53단계 조회·OpenAPI 계약2개/합성 job 보호2개 통과.
- 수정 Python AST/JS 문법 검사 통과. Python 격리 메타데이터와 가상 통신 응답만 바꾸었으며 실제 데이터·모델을 변조하지 않았다. 합성 job은 임시 가짜 자료/서비스를 사용하고 정리한다. jobs.log의 시험 오류는 기존 오류보호 테스트의 의도된 주입이다.

실제 브라우저:
- M07 legacy: 저장전체/조회부분, 데이터0/30 확인 불가·모델동일 → 종합확인불가.
- M07 부분 저장7cb18694d4a04b1d9cbf891acd96cee8: 부분/부분,30/30·모델동일 → 동일.
- M15 legacy: 전체/전체,22/30·모델동일 → 확인불가.
- M15 전체737573912aff4d9ab804d31b959db9cd: 전체/전체,30/30·모델동일 → 동일.
- M15 부분3ed6d5bcc6104eb2a6ae66ea047b7600: 부분/부분,30/30·모델동일 → 동일.
- M19 archive_1: 입력 지문 없음 → 확인불가. archive_2: 입력 지문은 확인불가지만 과거 모델 버전이 현재와달라 종합변경으로 표시.
- 콘솔error/warn0건. 브라우저는 선택 저장 결과 GET만 사용했다. 세부 기록은 browser_validation.json이다. 모든 모델/기기/필터 조합을 재조사하지 않았다.

## 보존과 종료

기존 파일 크기/수정시각 대조에서 허용한6개 소스/레이아웃 외 변경·삭제·예상 밖 새파일0건이다. 신규4개 코드/테스트 및 이 검증폴더만 추가했다. 모델·원본/V2/V3/V4·연구 결과·정정PNG·ZIP·AGENTS·기존보고서·60-1~5의 산출물과 기존 테스트를 보존했다. 전체 대용량 보존 새해시 검사는 아니며, 최신성 판정을 위한 현재 입력 SHA256 읽기와 구분한다.

전체/부분 판정HTTP 시험 전후 실제 전체 최신 포인터2개의 바이트가 동일하다. 부분 결과 선택·비교가 전체 최신 참조를 갱신하지 않았다. 자동 분석 실행·실제 신규 추론·연구 재실행·모델 재학습·Oracle접속·라이브러리설치0회이다. 검증서버는 분석/학습/제출 진입을 차단했으며 정상 종료했다.

U10 기능 수정 완료. 미기록된 과거 메타데이터는 확인 불가 상태로 남는 것이 의도된 결과이며 과거 증거를 복원했다고 주장하지 않는다. 미해결 U09/U11, U04 최초 서버500 원인 미확정, A03~A08/A10은 범위 밖으로 유지한다. 60-6까지만 완료하고 종료한다.
