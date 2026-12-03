# Oracle V3 초기 데이터

원본 `data/original`, `data/integrated`, `data/reference`, 기존 `analysis` 파일은 읽기만 한다. HWP 22개 테이블 명세를 기준으로 CSV를 구성했으며 실제 Oracle 접속·DDL 생성·적재는 수행하지 않았다. 최종 실행 결과는 `reports/validation_report.md`와 `validation_summary.json`을 기준으로 확인한다.

## 실행

프로젝트 루트의 PowerShell에서 기존 condamin 환경으로 실행한다.

```powershell
& 'C:\Users\User\.conda\envs\condamin\python.exe' etl/build_oracle_v3.py
# 이미 생성된 CSV만 다시 검증
& 'C:\Users\User\.conda\envs\condamin\python.exe' etl/validate_oracle_v3.py --strict
```

전체 실행은 CSV를 새로 작성하며 행을 추가하지 않는다. 기존 `businesses.csv`는 기존 ETL과 동일한 값인지 검증하고 그대로 재사용한다. 원본 SHA-256 기준이 달라지면 중단한다. Python 표준 라이브러리와 기존 설치된 pandas·networkx만 사용하며 추가 설치하지 않는다.

## 승인 정책과 생성 기준

- 날짜는 공통 `SHIFT_DAYS=1421`을 한 번 적용한다. V2 2018-01-01~2022-12-31을 V3 2021-11-22~2026-11-21로 이동한다. 기간은 1,826일, 요일은 동일하다. 최초 공급 상태 변경일은 V3 시작일, LOT 품질 상태 변경일은 이동한 입고일로 초기화한다. 시스템 등록 시각은 Oracle 기본값을 사용한다.
- 공급업체는 S001/S002→B001, S003/S004→B002, S005/S006→B003의 6개를 유지한다. 사용자 추가 승인에 따라 업체별 3종을 공급하는 18관계를 생성한다. 기존 홀수/짝수 업체(1차/2차)를 해당 사업자의 홀수/짝수 업체로 재배정한다. 상품별 납기 3/5일·2/4일·4/6일, 발주 배수 1000/2000/2000kg는 유지한다. 발주 배수는 설계 컬럼이 없어 `reports/supplier_product_policy.csv`에서 보존한다.
- 상품은 실제 3종 × 사업자 3곳 = 9행이다. 축종은 원본 한우 자료에 따라 `한우`, 사육 단계는 사용자 승인 `ALL`이다. 포장 중량은 사용자 승인 모의값 P001=20.00, P002=25.00, P003=500.00kg이다. 기존 kg 거래에는 포장 중량을 적용하지 않는다.
- 농가명은 `가상 농가 F001` 형식의 테스트 표시명이다. 연락처·주소는 NULL이다. 농가 기본 납품 소요일은 Oracle 기본값 0을 사용하고 기존 주문의 요청일 간격은 주문별로 보존한다. 기존 주문별 0~2일 간격을 농가의 고정 소요일로 오해하지 않는다.
- 제조일은 근거가 없어 NULL이다. 기존 LOT는 제조 단위가 아닌 입고 단위의 모의 LOT라는 한계를 유지한다. 원본에 유통기한이 없어 입고일 기준 볏짚 365일·배합사료 180일·사일리지 365일의 모의 보관기한을 부여한다. 실측·법정 유통기한이 아니며 실제 제품/보관조건 확인이 필요하다. 기존 정상 품질 가정에 따라 AVAILABLE로 초기화한다. 보관기한은 현재 재고 확보를 위해 늘리지 않는다.
- 유통기한 당일은 유효한 것으로 계산한다. 2026-11-26/2026-12-03 결과는 2026-11-21 마감 수량을 고정한 시나리오이며 이후 입고·소비를 임의 생성하지 않는다. 운영 당일 만료 기준은 팀 협의 사항이다.
- 원본 SHIPPED/PARTIAL/OPEN 및 RECEIVED/PARTIAL/OPEN은 이행 정도다. Oracle의 DRAFT/CONFIRMED/CANCELLED와 구분하여 실제 발생한 모의 거래는 CONFIRMED로 기록하고 미이행량은 상세 합계로 계산한다.
- 원본 0.001kg와 Oracle 0.01kg를 동시에 정확하게 유지할 수는 없다. 소비량은 사업자/상품별 합계의 반올림값을 보존하는 최대 잔여 배분을 적용한다. 출고 상세는 원값의 절사/올림 범위 내에서 정수 센트 흐름을 배분하고, 소진 LOT는 0을 유지한다. 주문량은 배분 출고량과 원본 미출고량의 2자리 표현값을 합산하여 완료 주문을 완료 상태로 보존한다. 초기/입고량과 LOT 기말잔량은 HALF_UP으로 변환한다. 차이는 행별·전체·사업자/상품별로 공개한다. 재고 조정 행을 추가해 맞추지 않는다.
- 입출고 원장은 원본 행 순서대로 숫자 ID를 부여한다. 원본 source_ref를 통해 입출고 상세의 movement_id를 연결한다. 초기 원장에는 사유를 기록하고 입출고와 동시에 연결하지 않는다. idempotency_key는 원동작·LOT·원참조로 결정하므로 재실행 시 동일하다.
- 계정은 비밀번호 정책/해시 미확정, 대체상품은 검증 관계 없음, 농가 보고잔량은 자료 없음으로 빈 CSV다. 예측 실행/결과도 실제 모델 실행 전이므로 빈 CSV다. 예측 설정만 9상품×2모델=18행, horizon_days=7로 생성한다.

## 산출물

- 루트의 22개 CSV: 테이블과 동일한 파일명/컬럼명, UTF-8-SIG, 인덱스 없음.
- `reports/table_summary.csv`: 테이블별 실제 행 수와 검증 결과.
- `reports/validation_checks.csv`, `validation_report.md`, `validation_summary.json`: 실제 검증 항목·결과와 제약 범위.
- `reports/column_mapping.csv`: 전체 컬럼 대응/자료형/기본값 처리.
- `reports/id_mapping.csv`, `consumption_id_mapping.csv`: 숫자 ID와 원본 ID/행/자연키 대응.
- `reports/source_profiles.csv`: 원본 CSV별 컬럼/추론 자료형/행수/결측/중복/수량합계. 추론 자료형은 Oracle 검증 자료형과 구분한다.
- `reports/supplier_reassignment.csv`, `supplier_product_policy.csv`: 업체 배정 전후와 납기·발주배수·입고·LOT 연결.
- `reports/v2_v3_comparison.csv`, `rounding_differences.csv`: 원본 수량과 변환 수량 및 차이.
- `reports/date_checks.csv`: 원본 날짜별 이동/요일/일별 건수/월 변경 검증.
- `reports/lot_inventory_status.csv`, `inventory_summary.csv`: LOT별 및 사업자·상품별 전체/가용/만료 재고와 안전재고 부족량.
- `reports/pending_receipts.csv`, `pending_shipments.csv`: 기존 기말 이후 약속일까지 동일 이동한 미이행 잔량. 약속일을 임의 재조정하지 않는다.
- `reports/protected_hashes.json`: V2·원본·참고자료·분석 코드·HWP·기존 사업자 ETL의 보존 검증 기준.
- `audit_shifted`: 날짜만 이동하고 비날짜 값은 그대로 보존한 V2/원본 감사 사본. Oracle 적재 대상이 아니다. 월 집계 파일은 월 문자열을 직접 이동하지 않는다. 월별 보고는 이동한 일별 자료에서 다시 집계해야 한다.
- `etl/build_oracle_v3.py`, `v3_common.py`, `validate_oracle_v3.py`, `oracle_v3_schema.json`: 변환/공통설정/검증/설계 명세.
- `etl/extract_hwp_design.py`, `design_extracted.txt`: 표준 라이브러리로 추출한 HWP 전체 본문(22테이블, 1~12장).

## 적재 전 확인

실제 Oracle 검증, 최종 DDL, IDENTITY 이후 자동 채번, NULL/기본값 처리, 만료 당일 기준은 팀에서 확인한다. 입출고 헤더·상세와 원장을 포함한 모든 CSV를 하나의 일관된 집합으로 사용한다. 수량 정밀도 차이를 숨기지 않는다. 데이터 입력 순서는 `reports/oracle_load_order.md`를 따른다.
