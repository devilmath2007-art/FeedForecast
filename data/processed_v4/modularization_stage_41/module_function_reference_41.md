# 함수 참조 및 실행 방법 — 41단계
## 향후 API에서 호출할 서비스
- `AnalysisService.analyze_inventory_risk(self, projection)`
- `AnalysisService.evaluate_forecast(self, predictions, actuals, *, actual_complete_through, actual_confirmed=False)`
- `AnalysisService.forecast_demand(self, data=None, metadata=None, *, as_of=None)`
- `AnalysisService.get_model_info(self, *, version=None, verify_files=True, load=False)`
- `AnalysisService.project_inventory(self, data=None, metadata=None, *, forecast=None, as_of=None)`
- `AnalysisService.recommend_purchase(self, risk)`
- `AnalysisService.resolve_forecast_base_date(self, data=None, metadata=None, *, as_of=None)`
- `AnalysisService.run_full_analysis(self, data=None, metadata=None, *, forecast=None, as_of=None)`
- `AnalysisService.train_candidate(self, data=None, metadata=None, *, output_root=None, as_of=None, trainer=None)`
- `AnalysisService.validate_input_data(self, data=None, metadata=None, *, inventory=False)`

생성자: `AnalysisService(settings=None, model_manager=None)`. 데이터 인자는 None(인증 CSV 읽기), InputData, 테이블명→DataFrame/records 사전을 받는다. 사전 입력은 metadata를 함께 전달한다. 모든 공개 메서드는 공통 AnalysisResult를 반환하고 정상/부분/오류 상태를 구분한다.

`get_model_info`: 메타데이터/버전/파일 해시 조회, load=True에서만 54개 모델 객체까지 로딩.
`validate_input_data`: inventory=False는 수요5표, True는 스키마22표 검증.
`resolve_forecast_base_date`: as_of 미지정 시 자료 확보 최신 완료일. 명시일도 완료 범위 내에서만 허용.
`forecast_demand`: 기존 특징/예측 함수 호출, farm/product/weekly DataFrame.
`project_inventory`: forecast가 주어지면 재예측하지 않음. 없을 때 한 번 예측. LOT/가용/예정/미출고/daily/expiry 반환.
`analyze_inventory_risk`: projection의 동일 요청 내부 컨텍스트를 이용하며 상품/사업자/시나리오 위험 반환.
`recommend_purchase`: risk 컨텍스트를 사용해 recommendations/candidates/projection_with_recommendation/comparison 반환.
`run_full_analysis`: 하나의 입력 스냅샷, 한 번의 예측, 단계별 상태/경과시간. 성공한 중간 결과는 실패 시에도 completed에 남김.
`evaluate_forecast`: 별도로 전달한 확정 실제값만 평가, overall/product/business/classification/matched 표.
`train_candidate`: 명시 호출 전용 후보 모델 학습 연결. staging 외 경로 금지. 실제 학습은 이번에 실행하지 않았으며 대역만 검증했다. 활성화 자동 실행 없음.

## 하위 모듈 규약
`data_loader.load_csv(settings=None, directory=None, metadata=None)` → InputData. 파일 읽기 실패는 AnalysisError.
`from_frames(frames, metadata, settings=None, source=None)` → 복사·자료형 변환 InputData.
`load_saved_forecast(bundle, settings=None, directory=None)` → 인증 원 입력과 같은 자료의 39-1 저장 예측 AnalysisResult. 과거 결과에 입력 fingerprint가 없어 정식 CSV5표 해시 및 현재 표와 직접 대조한다. 다른 자료에는 재사용을 거부한다.
`date_manager.training_window(normalized, as_of=None)` → 기존39-1 학습일 검증 tuple.
`model_manager.ModelManager.info/verify/load_pair/train_candidate/activation_plan` → 메타데이터/객체/후보 계획. activation_plan은 계획만 반환하고 포인터를 쓰지 않는다.
계산 모듈 `compute(...)`는 검증된 자료 및 서비스가 주입한 settings/manager/result를 받는다. 예외를 던질 수 있으므로 외부 연동은 공통 오류 경계가 있는 AnalysisService를 사용한다.
`outputs.export_result(result, settings=None, directory=None, renderer=None)` → 새 실행 디렉터리 Path. renderer는 선택 콜백이다. 그래프를 기본 생성하지 않으며 이번 검증은 대역 콜백만 사용했다.


```python
from feedforecast import AnalysisService, Settings
from feedforecast.data_loader import load_csv, from_frames, load_saved_forecast
service = AnalysisService(Settings())
bundle = load_csv()  # CSV 22개를 한 번 읽는다.
forecast = service.forecast_demand(bundle)
projection = service.project_inventory(bundle, forecast=forecast)
risk = service.analyze_inventory_risk(projection)
purchase = service.recommend_purchase(risk)
full = service.run_full_analysis(bundle, forecast=forecast)  # 예측 재실행 없음
payload = full.to_dict()  # DataFrame → records, NaN → null, HTTP와 무관

# 외부 DB/다른 프로그램에서 이미 읽은 표나 테이블별 list[dict]도 동일 계약이다.
external = from_frames(bundle.frames, bundle.metadata)
result = service.run_full_analysis(external)

# 이미 저장된 39-1 예측을 사용하고 모델 가중치는 로딩하지 않는다.
saved = load_saved_forecast(bundle)
inventory_only = service.project_inventory(bundle, forecast=saved)

# predictions/actuals는 business_id, product_id, origin_date, forecast_date,
# horizon_day와 각각 predicted_kg/actual_kg를 갖는 DataFrame이다.
# 농가 단위이면 양쪽 모두 farm_id를 추가한다. 모델 비교는 model 컬럼 사용.
evaluation = service.evaluate_forecast(
    predictions, actuals,
    actual_complete_through='2026-11-21', actual_confirmed=True,
)
```

오류 결과는 `result.succeeded`, `result.status`, `result.error`를 확인한 뒤 사용한다. PARTIAL은 계산 실패가 아니라 일부 발주 검토량만 산정 가능한 상태다. 예시의 predictions/actuals는 호출자가 확보한 확정 평가 자료이며 이번 단계에서 미래 실제값을 생성하지 않는다.

## 실행 명령

PowerShell 작업 디렉터리: `C:\PythonStudy\FeedForecast`

```powershell
Set-Location -LiteralPath 'C:\PythonStudy\FeedForecast'
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m feedforecast model-info
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m feedforecast forecast
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m feedforecast inventory --reuse-forecast
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m feedforecast full
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m feedforecast full --reuse-forecast
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m unittest discover -s tests/stage41 -v
```

`--save`를 명시하면 stage41/exports/실행ID에만 새 결과를 저장한다. 기본 실행은 결과를 콘솔/메모리로 반환한다. 기존 보고서를 덮어쓰지 않는다. 전체 검증 증빙 재생성은 `& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 'C:\PythonStudy\FeedForecast\tests\stage41\run_validation.py'`이다.

IntelliJ: Python 인터프리터를 위 condamin으로 지정하고 실행 구성을 **Module name: feedforecast**, Parameters: `full` 또는 `model-info`, Working directory: `C:\PythonStudy\FeedForecast`, Interpreter options: `-B -X utf8`로 설정한다. 진입 파일은 `C:\PythonStudy\FeedForecast\feedforecast\__main__.py`이나 상대 import 때문에 파일 직접 실행보다 모듈 실행을 사용한다. 기존 analysis_v4 진입 파일은 모두 보존했다.
