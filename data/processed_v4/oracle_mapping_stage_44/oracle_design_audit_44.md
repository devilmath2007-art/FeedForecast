# Oracle 설계 조사 — 44단계
## 근거와 검증 범위
원문 `C:\PythonStudy\FeedForecast\data\기말 프로젝트 1차 데이터베이스 설계.hwp`를 기존 읽기 전용 extract 함수로 메모리에서 추출했고 `C:\PythonStudy\FeedForecast\etl\design_extracted.txt`와 정확히 일치했다. 원문22 TABLE/160컬럼과 `C:\PythonStudy\FeedForecast\etl\oracle_v3_schema.json` 및 Oracle V4 CSV22개 컬럼/순서를 대조했다. 원문은2026-11-23수정 공동설계 검토안이며 마지막에 최종DDL을 후속작성한다고 명시한다. 프로젝트 .sql/.ddl 파일과 실제Oracle접속/적용 제약은 확인하지 못했다. 실제 DB에 설계대로 만들어졌다고 주장하지 않는다.

설계서2장(식별자/DATE/TIMESTAMP/IDENTITY/NULL),4장22표,5장참조,6장View/제약,7장확정·잠금,8장예측/재고,11~12장미확정범위를 근거로 삼았다. 각컬럼 추출문줄번호는 input mapping CSV의 design_line이다.

## 테이블·키·상태
독립PK NUMBER(19) IDENTITY, FK는설계참조, 사업자→상품/농가/공급업체, 상품모델설정→실행→일별결과다. 농가보고잔량은 창고재고가 아니고 accounts는 분석입력에서 제외한다. 거래상태 DRAFT/CONFIRMED/CANCELLED, 공급·품질 AVAILABLE/BLOCKED, Y/N과선택NULL을 구분한다. 수량·상태·행날짜는DB CHECK 대상설계, 서로다른테이블의 사업자일치/초과이행/원장연결/잔고음수는서비스트랜잭션 검증사항이다. 현재Python이모든DB제약을대신한다고가정하지 않는다.

## 발견한 추출스키마 차이
HWP `forecast_runs.error_message: VARCHAR2(1000 CHAR)`에는 NN이 없다. 별도표기없는선택컬럼은NULL허용이라는2장규칙에 따라 NULL허용이다. 하지만 기존 oracle_v3_schema.json은 nn=true다. 현재재고validator는이JSON을읽으므로, 이컬럼이NULL인실행행을입력하면원문과다르게거부한다. 현재forecast_runs가0행이어서기존CSV검증에서는드러나지않았다. 원문/추출스키마/실제DDL을팀이대조해야하며이번에는어느파일도수정하지않았다. 불일치이외159컬럼의NULL정책은일치했다.

## 공통 주의
V4 CSV created_at 공란은기존적재안에서Oracle기본값으로생성하도록남겨둔상태다. 명시NULL INSERT는NN/DEFAULT를자동만족하지않는다. 실제Oracle SELECT자료의created_at이NULL일수있다는뜻이아니다. 실제DDL과공란처리/생략정책은별도적재검증필요. CSV양과표상태만확인했으며 V4원본은불변이다.
