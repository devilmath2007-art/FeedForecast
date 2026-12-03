# V3 → V4 변경 사항

- 사업자별 3개 상품에서 성장 단계별 9개 상품, 전체 9→27상품으로 확장했다.
- 상품 코드는 P001/P002/P003에 -G/-E/-L을 붙이고 feeding_stage ALL을 GROWING/EARLY_FATTENING/LATE_FATTENING으로 바꿨다.
- 공급업체는 6개를 유지하고 공급 관계만 18→54로 확장했다.
- 소비·거래·LOT·원장을 단계별로 분할했으며 원 거래 수량과 날짜를 변경하지 않았다. 원거래/신규 상세 ID 대응은 transaction_id_mapping.csv에 기록한다.
- 소비량 164340→493020행, 일별 수요 16434→49302행, 예측 설정 18→54행이다.
- 사업자/농가/공급업체 및 거래 헤더와 빈 5개 테이블은 기존 파일을 그대로 재사용했다. 실제 행 수는 validation_report.md 참조.
- Oracle 22개 테이블과 HWP에 정의된 6개 View의 구조를 변경하지 않았다. 별도 최종 DDL 파일은 제공되지 않아 실제 최종 DDL과의 대조·Oracle 적재 검증은 미실시다.
- 기존 analysis 및 data/processed의 V3 결과는 보존하고 analysis_v4, data/processed_v4, V4 전용 etl 파일만 추가했다. 원본 분석 01~03은 원본 분석이므로 재작성하지 않았고 03은 현재 빈 파일이다. 04~15 V4 사본을 실행해 Random Forest까지 재검증했으며 37단계 이후는 수행하지 않았다.

