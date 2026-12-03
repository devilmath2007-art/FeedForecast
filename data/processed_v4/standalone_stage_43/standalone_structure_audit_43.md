# 구조 조사 — 43단계
실행 진입점 run_api.py → uvicorn.run('api.main:app') → api/main.py/create_app/lifespan → api/routes.py → Resources → AnalysisService → 기존 운영 함수. IntelliJ 설정은 어느 단계에도 호출되지 않는다.

feedforecast/_legacy.py는 자신의 __file__을 기준으로 analysis_v4를 찾는다. operational_forecast_v4 전체 모듈과 16_additional_common의 rolling/compute_base, inventory_analysis_v4의 순수 함수, model_stability_stats_40_4의 measures/sum_first가 필요하다. 뒤3개는 원본 AST 함수 정의만 사용하므로 해당 파일의 연구 import를 따라 다른 연구 코드를 복사할 필요는 없다. 실제 HTTP 계산과 evaluation이 이4개 파일만으로 통과한 것으로 확인했다.

Settings 기본 root는 패키지 부모이고 CSV는 data/oracle_v4, 모델은 data/operational_models_v4_39_1/latest.json과 그 version 폴더, 스키마는 etl/oracle_v3_schema.json이다. 마감 검증을 위해 V4 reports/reproducibility.json, V3 reports/date_checks.csv, 두 정책 참고CSV도 필요하다. V2/V3 전체 데이터를 복사한 것이 아니라 현재 로더가 읽는 증빙파일만 포함했다. 사육두수/계수CSV는 이 운영모델의 실시간 입력이 아니어서 제외해도 동작했다.

기본10 API 실행용 110파일/171,444,240bytes, 선택 지원 7파일 포함 실제 복사 117파일/172,013,117bytes. CLI 및 명시 출력 모듈과 저장예측5개 파일은 선택이다. 정확한 파일/이유/해시는 required/optional/copy manifest CSV. 전체 연구 자료/그래프/검증 모델/이전 모델/IDE 설정/테스트를 실행 복사본에 포함하지 않았다. 최소 목록은 현재 지원 기능/패키지 책임에 따른 실행 세트이며 바이트 단위로 source를 축소한 배포물이 아니다.

모델 메타데이터의 source_metadata/input_directory와 과거 provenance의 원 PC 경로는 감사 정보로 남아 있다. 이를 실행 파일 경로로 사용하지 않는 것은 파일 접근 감사로 구분했다. 원본 파일이나 원 환경을 이동/삭제/이름변경하지 않았다.
