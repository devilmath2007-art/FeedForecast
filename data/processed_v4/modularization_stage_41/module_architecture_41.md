# 모듈 구조 — 41단계
## 구조와 선택 이유
제안 14개 파일에 내부 연결부 `_legacy.py`, 명시적 출력 `outputs.py`, 실행 진입점 `__main__.py`를 추가해 총 17개 Python 파일로 구성했다. 별도 프레임워크/패키지 설치/HTTP/DB 계층은 만들지 않았다.

| 절대경로 | 책임 |
|---|---|
| `C:\PythonStudy\FeedForecast\feedforecast\__init__.py` | 공개 타입/서비스를 노출하며 실행하지 않음 |
| `C:\PythonStudy\FeedForecast\feedforecast\__main__.py` | 콘솔/IntelliJ 모듈 진입점, 명시적 --save |
| `C:\PythonStudy\FeedForecast\feedforecast\config.py` | 경로·7일·0.5·7개 시나리오 설정 |
| `C:\PythonStudy\FeedForecast\feedforecast\contracts.py` | 요청별 입력/결과 dataclass, 상태, JSON null 변환 |
| `C:\PythonStudy\FeedForecast\feedforecast\exceptions.py` | 기존 ForecastError와 신규 검증 오류를 공통 상태로 변환 |
| `C:\PythonStudy\FeedForecast\feedforecast\_legacy.py` | 기존 함수 연결과 부수 효과 없는 순수 정의 로딩 |
| `C:\PythonStudy\FeedForecast\feedforecast\data_loader.py` | CSV/DataFrame/테이블별 레코드 입력, 자료형, 식별자, 기존 예측 읽기 |
| `C:\PythonStudy\FeedForecast\feedforecast\data_validation.py` | 필수 컬럼/타입/PK/FK/사업자 관계/자료 확정 검증 |
| `C:\PythonStudy\FeedForecast\feedforecast\date_manager.py` | 최신 완료일/엄격한 학습일/7일 기간 |
| `C:\PythonStudy\FeedForecast\feedforecast\model_manager.py` | 모델 메타데이터/해시/리소스 캐시/후보 학습 연결 |
| `C:\PythonStudy\FeedForecast\feedforecast\demand_forecast.py` | 기존 TWO_STAGE_RF_HARD를 호출해 농가·상품·주간 예측 반환 |
| `C:\PythonStudy\FeedForecast\feedforecast\inventory_projection.py` | LOT/가용재고/입고 예정/미출고/FEFO 및 7개 시나리오 |
| `C:\PythonStudy\FeedForecast\feedforecast\inventory_risk.py` | 안전재고 미달과 수요 미충족 구분, 사업자/시나리오 집계 |
| `C:\PythonStudy\FeedForecast\feedforecast\purchase_recommendation.py` | 공급업체 후보/부분 검토량/시점/효과/한계 반환 |
| `C:\PythonStudy\FeedForecast\feedforecast\model_evaluation.py` | 확정 실제값 키 연결, 기존 measures/sum_first, 분류 성능 |
| `C:\PythonStudy\FeedForecast\feedforecast\analysis_service.py` | 독립 호출과 단일 예측 통합 흐름, 공통 오류 경계 |
| `C:\PythonStudy\FeedForecast\feedforecast\outputs.py` | 명시적 CSV/JSON/요약 저장, 선택 renderer 호출 |

## 자료 흐름
입력(CSV/DataFrame/records) → InputData 스냅샷 → 공통 검증/마감일 → ModelManager → 기존 예측 → AnalysisResult → 기존 재고 컨텍스트 → 7시나리오 → 위험 → 부분 발주 검토 → AnalysisResult. 출력 저장은 outputs.export_result를 별도 호출한다.

## 공유 상태와 요청 격리
요청마다 DataFrame/metadata를 복사한다. 원자료·특징·결과를 전역 캐시하지 않는다. 공유하는 것은 원본 순수 함수 정의와 모델 리소스뿐이다. ModelManager 캐시 키는 모델 디렉터리(버전 포함), 사업자, 상품, 분류기/회귀기 SHA256이며 RLock으로 최초 로딩을 보호한다. 파일 해시는 요청 시 다시 확인한다. 데이터 식별자는 모델 버전과 별도이고 재고 거래만 바뀐 요청도 별도 data_id를 가진다. 2스레드 서로 다른 입력의 격리 테스트를 수행했지만 HTTP 동시 부하 검증은 수행하지 않았다.

## 배포 의존성
기존 analysis_v4 Python 소스, etl/oracle_v3_schema.json, 운영 모델과 메타데이터는 외부 리소스로 남긴다. 이 패키지만 복사하는 독립 배포는 아직 지원하지 않는다. Settings로 입력/모델/출력 경로를 전달할 수 있지만 기존 스키마는 `<root>/etl/oracle_v3_schema.json`의 정식 배치를 유지해야 한다. 특징 계산/스키마 계약이 바뀌면 회귀 테스트가 필요하다.

## 42단계에 넘길 경계
AnalysisService 공개 메서드와 AnalysisResult.to_dict를 호출할 준비가 됐다. 요청 인증, Oracle 트랜잭션, HTTP 상태 매핑, 서버 동시성/메모리 관리, 작업 큐는 향후 별도 구현 범위다. 이번 단계는 서버/엔드포인트를 만들지 않았다.
