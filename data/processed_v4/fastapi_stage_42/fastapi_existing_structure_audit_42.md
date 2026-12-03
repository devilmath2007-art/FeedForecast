# 기존 구조·환경 조사 — 42단계
작업 전 파일 2431개 SHA256 기록. 41단계 보고서/함수 참조/계약/구조/검증 문서 및 실제 서비스 소스를 확인했다. 기존 feedforecast 17개 파일은 수정하지 않았다.

## 환경
```json
{
  "fastapi": "0.163.1",
  "uvicorn": "0.54.0",
  "pydantic": "2.14.3",
  "pandas": "3.1.1",
  "numpy": "2.5.5",
  "scikit-learn": "1.9.1",
  "httpx": "0.28.1",
  "starlette": "1.10.0"
}
```
추가 설치/버전 변경 없음. 실행 Python: C:\Users\User\.conda\envs\condamin\python.exe.

## 실제 공개 함수
생성자 AnalysisService(settings=None, model_manager=None).
- `analyze_inventory_risk(self, projection)`
- `evaluate_forecast(self, predictions, actuals, *, actual_complete_through, actual_confirmed=False)`
- `forecast_demand(self, data=None, metadata=None, *, as_of=None)`
- `get_model_info(self, *, version=None, verify_files=True, load=False)`
- `project_inventory(self, data=None, metadata=None, *, forecast=None, as_of=None)`
- `recommend_purchase(self, risk)`
- `resolve_forecast_base_date(self, data=None, metadata=None, *, as_of=None)`
- `run_full_analysis(self, data=None, metadata=None, *, forecast=None, as_of=None)`
- `train_candidate(self, data=None, metadata=None, *, output_root=None, as_of=None, trainer=None)`
- `validate_input_data(self, data=None, metadata=None, *, inventory=False)`

서비스 입력은 InputData/테이블별 DataFrame/records/None이며 CSV 기본값을 None으로 읽는다. 모델 관리는 ModelManager가 54개 객체를 root/version/business/product/해시 키로 캐시한다. normalize/choose_origin/training_window와 엄격한 학습일 규칙을 재사용한다. 결과는 AnalysisResult, JSON은 to_dict. 오류는 AnalysisError/기존 ForecastError를 상태로 변환한다. 내부 _runtime은 Python에서만 재고→위험→발주를 연결하고 JSON에는 포함되지 않는다.

기존 데이터 로더는 같은 자료를 서비스 요청마다 읽을 수 있으므로 API Resources에서 22표 및 인증/날짜/정책 참고 파일의 byte 해시로 스냅샷을 재사용한다. 변경 감지 시 인증 로더를 다시 호출하고 실패 시 오래된 자료로 처리하지 않는다. 마감 메타데이터 자동 생성/자동 동기화는 없다. 서비스는 요청별 표를 복사하며 모델 리소스만 공유한다. API는 RLock으로 고비용 분석을 하나씩 수행한다. /health는 이 잠금을 잡거나 데이터/모델을 읽지 않는다.

41단계 단위 테스트 74개를 그대로 재실행해 통과했다. 알고리즘/날짜/모델/코드의 중대한 결함은 발견하지 않았다. HTTP 계층에서 필요한 필터/응답 요약/검증/오류 비노출만 신규 구현했다. 기존 학습 기능은 보존하되 endpoint로 노출하지 않는다.
