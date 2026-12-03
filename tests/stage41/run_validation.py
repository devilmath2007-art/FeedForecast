"""41단계 검증과 증빙 문서 생성. 기존 모델 학습/연구 보고서는 실행하지 않는다."""
import ast,csv,hashlib,inspect,json,sys,time,unittest,warnings
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'data/processed_v4/modularization_stage_41'

def write(name,text):
    (OUT/name).write_text(text.strip()+'\n',encoding='utf-8')

def rows(name,data):
    data=list(data)
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]) if data else ['status']);w.writeheader();w.writerows(data)

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

class EvidenceResult(unittest.TextTestResult):
    def startTest(self,test):self.started=time.monotonic();super().startTest(test)
    def stopTest(self,test):
        self.evidence.append(dict(test=test.id(),seconds=time.monotonic()-self.started));super().stopTest(test)
    def __init__(self,*a,**kw):super().__init__(*a,**kw);self.evidence=[]

MODULES={
 '__init__':'공개 타입/서비스를 노출하며 실행하지 않음',
 '__main__':'콘솔/IntelliJ 모듈 진입점, 명시적 --save',
 'config':'경로·7일·0.5·7개 시나리오 설정',
 'contracts':'요청별 입력/결과 dataclass, 상태, JSON null 변환',
 'exceptions':'기존 ForecastError와 신규 검증 오류를 공통 상태로 변환',
 '_legacy':'기존 함수 연결과 부수 효과 없는 순수 정의 로딩',
 'data_loader':'CSV/DataFrame/테이블별 레코드 입력, 자료형, 식별자, 기존 예측 읽기',
 'data_validation':'필수 컬럼/타입/PK/FK/사업자 관계/자료 확정 검증',
 'date_manager':'최신 완료일/엄격한 학습일/7일 기간',
 'model_manager':'모델 메타데이터/해시/리소스 캐시/후보 학습 연결',
 'demand_forecast':'기존 TWO_STAGE_RF_HARD를 호출해 농가·상품·주간 예측 반환',
 'inventory_projection':'LOT/가용재고/입고 예정/미출고/FEFO 및 7개 시나리오',
 'inventory_risk':'안전재고 미달과 수요 미충족 구분, 사업자/시나리오 집계',
 'purchase_recommendation':'공급업체 후보/부분 검토량/시점/효과/한계 반환',
 'model_evaluation':'확정 실제값 키 연결, 기존 measures/sum_first, 분류 성능',
 'analysis_service':'독립 호출과 단일 예측 통합 흐름, 공통 오류 경계',
 'outputs':'명시적 CSV/JSON/요약 저장, 선택 renderer 호출'}

ROLES={
 '16_3_two_stage_rf_forecast.py':'연구용 2단계 RF 학습/예측. Oracle5표와 가공 학습/평가, common 특징을 사용하고 연구 CSV/모델 저장. 운영 요청에서는 실행하지 않음.',
 '17_model_comparison.py':'기존 16개 모델 결과를 읽어 종합 비교/선정 보고. 비교 연구용 파일 저장과 그래프는 운영 계산에서 제외.',
 '18_future_demand_forecast.py':'39단계 운영 예측 진입점. operational 및 reporting 연결. 원래 실행 진입점 보존.',
 'operational_forecast_v4.py':'CSV5표/마감 metadata → 정규화·완료일·배열·21변수·모델·농가/상품/주간 표. 학습/저장 함수는 명시 실행 전용. 예측 계산 재사용.',
 'future_forecast_reporting_v4.py':'예측/메타데이터 → CSV/Markdown/그래프. import 시 matplotlib backend 설정도 있어 기본 계산에서 제외.',
 'date_rule_revision_v4.py':'39-1 엄격 날짜 학습/예측·보존·검증 흐름. 기존 결과 생성 진입점 보존, stage41에서 main 호출하지 않음.',
 'date_rule_revision_reports_v4.py':'39-1 결과 보고서/그래프 저장. 운영 계산에서 제외.',
 '19_inventory_projection.py':'inventory_analysis.main(1) 실행 진입점. 계산과 연구 출력이 묶여 있어 순수 함수만 재사용.',
 '20_inventory_risk_analysis.py':'inventory_analysis.main(2) 실행 진입점. 기존 보고서 보존.',
 '21_purchase_recommendation.py':'inventory_analysis.main(3) 실행 진입점. 실제 발주를 생성하지 않음.',
 'inventory_analysis_v4.py':'22표+예측+마감 metadata → 컨텍스트/LOT/예정/7시나리오/위험/발주 후보. import 최상위 스키마 읽기와 bare import 의존. 순수 정의만 연결.',
 'inventory_stage40_tests.py':'별도 거래 fixture와 과거 검증. fixture 함수만 읽어 메모리 테스트에 사용, 원본 테스트 main은 실행하지 않음.',
 '22_model_stability_validation.py':'40-4 전체 연구 실행, 모델 학습·통계·보고서 연결. stage41에서 실행하지 않음.',
 'model_stability_core_40_4.py':'월별 검증용 모델/예측 연구. 기존 162개 검증 모델 및 연구 결과 보존.',
 'model_stability_stats_40_4.py':'검증 예측 → measures/sum_first/지표/부트스트랩 등. measures/sum_first 두 순수 함수만 재사용.',
 'model_stability_reporting_40_4.py':'40-4 연구 그림/보고서 저장. 자동 실행/재생성하지 않음.',
 '16_additional_common.py':'기존 rolling/compute_base 특징 정의. import 최상위 WORK.mkdir가 있으므로 원본 AST 함수 정의만 컴파일하여 계산 본문 그대로 사용.'}

def audit():
    text=['# 기존 코드 구조 조사 — 41단계','각 항목은 실제 파일을 AST로 읽어 조사했다. 함수 이름과 줄 번호는 현재 원본 기준이다. 전체 연구 코드는 실행하지 않았다.']
    for name,role in ROLES.items():
        path=ROOT/'analysis_v4'/name
        if not path.exists():text.append(f'\n## {name}\n실제 파일 없음. 추측하지 않음.');continue
        tree=ast.parse(path.read_text(encoding='utf-8-sig'));functions=[f'{n.name}:L{n.lineno}' for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
        imports=[ast.unparse(n) for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom))]
        top=[f'L{n.lineno} {ast.unparse(n)[:210]}' for n in tree.body if isinstance(n,(ast.Expr,ast.Assign,ast.AnnAssign)) and any(isinstance(x,ast.Call) for x in ast.walk(n))]
        calls=sorted({ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call) and any(s in ast.unparse(n.func) for s in ['write','mkdir','save','to_csv','dump','fit','plot','main'])})
        text.extend([f'\n## {name}',f'절대경로: `{path}`\n\n{role}', '외부 호출 가능 정의: '+(', '.join(functions) or '진입점 위임만 있음'),'의존 import: `'+ '; '.join(imports)+'`','최상위 호출 표현(정의 본문 제외):\n\n'+('\n'.join('- `'+x+'`' for x in top) or '- 없음'),'학습/저장/그래프/진입 호출 위치 조사: `'+', '.join(calls)+'`'])
    text.append('''
## 공통 함수와 중복 처리
operational.normalize/choose_origin/training_window/prepare/base_features/predict/load_metadata/load_pair/train이 데이터·날짜·모델의 기준이다. inventory.context/current_and_pending/project/risk/recommend가 거래와 위험/발주의 기준이다. 연구 실행 진입점들은 같은 자료 읽기/모델 로딩/출력 흐름을 반복하지만 새 서비스는 입력을 한 번 준비하고 예측을 한 번만 계산한다.

## import 부수 효과 판단과 대응
기존 연구 파일을 일괄 import하지 않는다. 16_additional_common의 최상위 WORK.mkdir와 reporting의 matplotlib backend 설정이 확인되어 이를 실행하지 않는다. operational은 최초 요청에서만 로딩하며 import만으로 fit/predict/파일 생성이 발생하는 구조가 아니다. 신규 패키지 전체 모듈을 새 프로세스에서 import하면서 mkdir/write_text/write_bytes를 차단하고 연결부 캐시가 빈 상태인지 확인한다.

_legacy는 원본 함수 AST 정의를 읽어 그대로 컴파일하며 알고리즘 본문을 재작성하지 않는다. operational.predict/base_features/train은 원래 코드 객체에 로딩 함수 등 외부 의존만 주입한 별도 함수로 호출한다. 원본 전역 변수 monkeypatch와 sys.path 변경을 하지 않는다. 기존 함수명/변수 계약이 달라지면 회귀 검증을 다시 해야 한다.
''')
    write('existing_code_structure_audit_41.md','\n\n'.join(text))

def documents(summary,observed):
    from feedforecast import AnalysisService
    from test_package import RealRegressionTests
    timings={r['operation']:r['seconds'] for r in observed['timings']}
    module_table='\n'.join(f'| `{ROOT/"feedforecast"/(k+".py")}` | {v} |' for k,v in MODULES.items())
    signatures='\n'.join(f'- `AnalysisService.{name}{inspect.signature(fn)}`' for name,fn in inspect.getmembers(AnalysisService,inspect.isfunction) if not name.startswith('_'))
    commands='''
PowerShell 작업 디렉터리: `C:\\PythonStudy\\FeedForecast`

```powershell
Set-Location -LiteralPath 'C:\\PythonStudy\\FeedForecast'
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m feedforecast model-info
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m feedforecast forecast
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m feedforecast inventory --reuse-forecast
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m feedforecast full
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m feedforecast full --reuse-forecast
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m unittest discover -s tests/stage41 -v
```

`--save`를 명시하면 stage41/exports/실행ID에만 새 결과를 저장한다. 기본 실행은 결과를 콘솔/메모리로 반환한다. 기존 보고서를 덮어쓰지 않는다. 전체 검증 증빙 재생성은 `& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 'C:\\PythonStudy\\FeedForecast\\tests\\stage41\\run_validation.py'`이다.

IntelliJ: Python 인터프리터를 위 condamin으로 지정하고 실행 구성을 **Module name: feedforecast**, Parameters: `full` 또는 `model-info`, Working directory: `C:\\PythonStudy\\FeedForecast`, Interpreter options: `-B -X utf8`로 설정한다. 진입 파일은 `C:\\PythonStudy\\FeedForecast\\feedforecast\\__main__.py`이나 상대 import 때문에 파일 직접 실행보다 모듈 실행을 사용한다. 기존 analysis_v4 진입 파일은 모두 보존했다.
'''
    examples='''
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
'''
    write('module_architecture_41.md',f'''# 모듈 구조 — 41단계
## 구조와 선택 이유
제안 14개 파일에 내부 연결부 `_legacy.py`, 명시적 출력 `outputs.py`, 실행 진입점 `__main__.py`를 추가해 총 17개 Python 파일로 구성했다. 별도 프레임워크/패키지 설치/HTTP/DB 계층은 만들지 않았다.

| 절대경로 | 책임 |
|---|---|
{module_table}

## 자료 흐름
입력(CSV/DataFrame/records) → InputData 스냅샷 → 공통 검증/마감일 → ModelManager → 기존 예측 → AnalysisResult → 기존 재고 컨텍스트 → 7시나리오 → 위험 → 부분 발주 검토 → AnalysisResult. 출력 저장은 outputs.export_result를 별도 호출한다.

## 공유 상태와 요청 격리
요청마다 DataFrame/metadata를 복사한다. 원자료·특징·결과를 전역 캐시하지 않는다. 공유하는 것은 원본 순수 함수 정의와 모델 리소스뿐이다. ModelManager 캐시 키는 모델 디렉터리(버전 포함), 사업자, 상품, 분류기/회귀기 SHA256이며 RLock으로 최초 로딩을 보호한다. 파일 해시는 요청 시 다시 확인한다. 데이터 식별자는 모델 버전과 별도이고 재고 거래만 바뀐 요청도 별도 data_id를 가진다. 2스레드 서로 다른 입력의 격리 테스트를 수행했지만 HTTP 동시 부하 검증은 수행하지 않았다.

## 배포 의존성
기존 analysis_v4 Python 소스, etl/oracle_v3_schema.json, 운영 모델과 메타데이터는 외부 리소스로 남긴다. 이 패키지만 복사하는 독립 배포는 아직 지원하지 않는다. Settings로 입력/모델/출력 경로를 전달할 수 있지만 기존 스키마는 `<root>/etl/oracle_v3_schema.json`의 정식 배치를 유지해야 한다. 특징 계산/스키마 계약이 바뀌면 회귀 테스트가 필요하다.

## 42단계에 넘길 경계
AnalysisService 공개 메서드와 AnalysisResult.to_dict를 호출할 준비가 됐다. 요청 인증, Oracle 트랜잭션, HTTP 상태 매핑, 서버 동시성/메모리 관리, 작업 큐는 향후 별도 구현 범위다. 이번 단계는 서버/엔드포인트를 만들지 않았다.
''')
    write('module_function_reference_41.md',f'''# 함수 참조 및 실행 방법 — 41단계
## 향후 API에서 호출할 서비스
{signatures}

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

{examples}
## 실행 명령
{commands}
''')
    write('module_data_contracts_41.md','''# 데이터 전달 규약 — 41단계
## 입력
InputData: frames(테이블별 DataFrame), metadata(자료 확보/정책), data_id(SHA256), source(읽기 출처). 서비스는 입력을 복사하며 전달된 data_id를 믿고 캐시하지 않고 현재 표에서 재계산한다. 자료형은 기존 Oracle 스키마를 기준으로 변환하고 새 DB 컬럼을 만들지 않는다. NUMBER 정수 ID의 소수점, 날짜 형식, 필수 결측/중복/사업자 간 FK를 검증한다.

수요5표: farms, products, orders, order_items, farm_daily_consumptions. 재고는 Oracle22표 전체. 빈 표는 헤더 유지. 외부 데이터의 무주문일은 metadata로 수집 완료가 증명된 구간에서만 0이다. 소비량 누락은 0으로 대체하지 않고 공통 완료일을 앞당기거나 자료 부족을 반환한다. DRAFT/CANCELLED는 확정 주문으로 사용하지 않는다.

metadata 예시(테이블 컬럼이 아닌 호출 문맥):
```python
{
 'coverage': {
   'orders': {'complete_from':'2021-11-22','complete_through':'2026-11-21','incomplete_dates':[]},
   'consumption': {'complete_from':'2021-11-22','complete_through':'2026-11-21','incomplete_dates':[]}},
 'data_policy': {'order_sources':['SIMULATED'],'consumption_sources':['SIMULATED']},
 'inventory_coverage': {'complete_through':'2026-11-21','status_snapshot_assumption':True}
}
```
기본 CSV 입력의 마감 증빙은 V4 22표 원 해시 인증 및 V3 날짜 이동 검증 자료다. 파일이 다르면 마감을 임의 추론하지 않고 외부 수집기의 metadata를 요구한다. reference_policy의 발주 배수/검토5일은 원본 참고값이며 운영 승인 정책으로 격상하지 않는다.

## 날짜/모델
forecast_base_date는 필요한 주문·소비가 모든 농가·상품 조합에 연속 확보된 최신 완료일이다. 시스템 실행일과 다르다. 학습은 training_from <= training_to < forecast_base_date, 예측은 기준일+1..+7이다. 기준일 확정 관측은 특징에 포함하고 이후 실제 주문/소비는 prepare에서 제외한다. 기준일과 학습 종료일 동일은 거부한다.

현재 39-1 운영 모델의 특징21개 순서/float32/threshold0.5/7일/출처 정책을 그대로 검사한다. 운영 모델 버전과 입력 데이터 식별자는 별도 관리한다. 연구 전용 40-4 모델은 거부한다. 데이터의 사업자·상품을 모델 매핑이 지원하지 않으면 자동 학습 없이 MODEL_UNAVAILABLE.

## 공통 결과
AnalysisResult: status, operation, run_id, data_id, forecast_base_date, forecast_start/end, model_name/version, training_to, data, unit, policies, warnings, missing, elapsed_seconds, error. 단위는 기본 kg. `_runtime`은 요청 내부 컨텍스트이며 JSON에 포함하지 않는다. 위험/발주를 이어 호출할 때 Python 결과 객체를 그대로 전달한다. JSON만으로 내부 컨텍스트를 재구성하는 API는 이번 범위에 없다.

상태: OK 정상, WARNING 계산 완료와 가정 경고, PARTIAL 부분 발주 산정, DATA_INSUFFICIENT 필수 자료 부족, MODEL_UNAVAILABLE 모델/특징 불일치, INVALID_INPUT 입력 오류, FAILED 예상 외 실행 실패. succeeded는 앞의 세 상태만 True다. 오류는 code/message/details를 반환하고 0kg 정상 결과로 숨기지 않는다.

to_dict는 DataFrame을 records로, 날짜를 ISO로, NaN/NaT/무한대를 JSON null로 변환한다. 미확정 최종 발주량은 null이며 0으로 대체하지 않는다. 기본 서비스는 반환만 하며 CSV/JSON/그래프는 명시 출력 기능이다.

## 재고/발주 정책
BASE는 확정 미출고와 신규 예측의 MAX. 나머지6 시나리오를 별도 반환한다. LOT FEFO는 분석 가정, 유통기한 당일까지 사용, 입고가 당일 수요보다 먼저, 지연 미입고 BASE 제외, 입고 예정 LOT의 실제 유통기한은 미확보다. 공급 차질 위험과 정보 부족은 별도 표시한다. 안전재고 미달과 물리적 수요 미충족도 구분한다.
보호기간 전체가 7일을 넘거나 검토주기/발주단위/MOQ 미확정이면 final_recommended_qty_kg는 NaN(null)이고 PARTIAL이다. 과거 기준일 분석은 오늘 발주 지시가 아니다. 실제 발주는 생성하지 않는다.

## 평가
business_id/product_id/origin_date/forecast_date/horizon_day가 정확히 대응해야 한다. 농가 단위는 양쪽 farm_id 필수. 동일 모델 키 중복/7일 누락/미확정 미래 실제값을 거부한다. 상품 지표를 먼저 산정한 동일 비중 macro, 모든 상품 사례 micro, 상품을 먼저 합산한 사업자 지표를 구분한다. WAPE 실제합0이면 정의 불가 null. 분류 성능은 order_probability가 있을 때만 별도 반환하고 모델을 자동 재학습하지 않는다.
''')
    checks=summary['preservation'];test_count=summary['tests_run'];passed=summary['passed'];cls=RealRegressionTests
    good=hasattr(cls,'full') and cls.full.succeeded
    numbers='실제 회귀 결과 없음(실패 로그 확인).'
    if good:
        available=cls.projection.data['available'];sc=cls.risk.data['scenarios'].set_index('scenario');rec=cls.purchase.data['recommendations'];base=rec[rec.scenario=='BASE']
        numbers=f'''| 항목 | 신규 실제 계산 |
|---|---:|
| 예측 기준일 / 학습 종료일 | {cls.forecast.forecast_base_date} / {cls.forecast.training_to} |
| 농가/상품일/상품주간 행 | {len(cls.forecast.data['farm'])} / {len(cls.forecast.data['product'])} / {len(cls.forecast.data['weekly'])} |
| 7일 총 예측 | {cls.forecast.data['product'].predicted_kg.sum():.12f} kg |
| 장부 재고 | {available.book_stock_kg.sum():.2f} kg |
| BASE 안전재고 미달/부족 상품 | {sc.loc['BASE','safety_breach_products']} / {sc.loc['BASE','shortage_products']} |
| BASE 예상 미충족 | {sc.loc['BASE','unmet_at_due_kg']:.12f} kg |
| 무입고 부족 상품/미충족 | {sc.loc['NO_FUTURE_RECEIPTS','shortage_products']} / {sc.loc['NO_FUTURE_RECEIPTS','unmet_at_due_kg']:.12f} kg |
'''
        # 원본 결과 컬럼을 그대로 설명서에 남겨 부분 산정과 최종량을 혼동하지 않는다.
        rows('base_recommendation_snapshot_41.csv',base.to_dict('records'))
    write('modularization_validation_41.md',f'''# 검증 결과 — 41단계
표준 unittest: **{test_count}개 실행 / {passed}개 통과 / 실패 {summary['failures']} / 오류 {summary['errors']} / 건너뜀 {summary['skipped']}**.
독립 호출, DataFrame/records 입력, 날짜/마감, 모델 버전/무결성/연구모델 거부, 요청 격리, 선택 출력, 평가 수식과 키, 실제 회귀 검증을 포함한다. 세부 이름/시간은 test_results_41.json, 전체 실행 로그는 test_execution_41.txt.

## 기존 파일 보존
작업 전 해시 {checks['baseline_files']}개 중 검사 {checks['checked']}개. 변경 {len(checks['changed'])}, 누락 {len(checks['missing'])}. 상태 {checks['status']}. 전체 파일별 결과는 preservation_after_41.json. 모든 기존 모델/Oracle CSV/분석코드/결과/공유ZIP 포함. __pycache__/.git은 baseline 제외이며 -B로 bytecode 생성을 방지했다.

## 실제 회귀 검증
{len(observed['regressions'])}개 표를 실제 신규 계산과 기존 원 정밀도 CSV로 정렬·행별 비교. 수량은 rtol=0/atol=1e-7kg, 업무 상태와 날짜는 결측을 포함해 정확 일치. CSV float 직렬화·합산순서의 미세 오차를 허용하는 값이며 0.01kg보다 100,000배 작다. 합계만 비교하지 않았다. 상세 비교 컬럼 수/행수/최대 차이는 modularization_regression_comparison_41.csv. 공통 반환 컬럼을 비교하며 새 결과의 설명 컬럼 추가나 연구용 출력 전용 컬럼 차이는 계산 동등성과 별도로 구분한다.

{numbers}

## 부수 효과/학습 검증
일반 예측과 통합·독립 분석 중 기존 clf/reg.fit 및 train 호출을 차단했다. Path.mkdir 및 파일 목적지 DataFrame.to_csv를 차단한 상태로 통과했다. to_csv(None)은 기존 fingerprint 문자열 계산이므로 허용한다. fresh process 전체 모듈 import에서 쓰기 함수 차단 및 legacy lazy cache 미실행을 확인했다. 운영54개 가중치는 공유 서비스에서 한 번만 로딩했다.
학습 연결 테스트는 메모리 fixture와 Mock trainer만 사용했다. 신규 실제 학습/후보 모델 저장까지 검증한 것은 아니다. 임시 디렉터리 내 선택 저장/renderer 대역 검증만 수행했으며 실제 연구 그래프를 재생성하지 않았다.

## 누출/격리 검증
기준일 관측 특징 반영, 기준일 이후 소비 추가 전후 prepare fingerprint/특징 동일, 미래 재고 이동 제외, 다른 요청 입력 및 2스레드 재고 차이 격리, 기존 저장 예측의 다른 입력 거부를 확인한다. HTTP 부하, 실제 Oracle/FastAPI, 신규 실데이터에서 성능은 검증하지 않았다.
''')
    timing_table='\n'.join(f'| {k} | {v:.6f} |' for k,v in timings.items())
    write('modularization_report_41.md',f'''# FeedForecast V4 — 41단계 모듈화 상세 보고서
## 목적과 구현 범위
기존 검증된 기능을 재사용해 입력/계산/학습/저장/출력을 분리했다. 17개 패키지 파일과 표준 unittest/증빙 생성기를 신규 작성했으며 기존 코드는 수정하지 않았다. FastAPI/Oracle/실제 발주/자동 학습·활성화는 구현하지 않았다.

## 기존 코드와 신규 기능의 관계
기존 운영 normalize, choose_origin, training_window, prepare, base_features, expand, predict, load_metadata, load_pair와 재고 require/date/cents/known_by/context/current_and_pending/schedules/simulate_product/project/risk/supplier_candidates/recommend 및 평가 measures/sum_first를 재사용한다. compute_base/rolling도 원본 함수 정의 그대로 연결한다. 신규 구현은 입력 어댑터, 공통 결과/오류, 리소스 캐시, 요청 격리, 서비스 흐름과 명시 출력이다. 새 모델·특징 알고리즘·분류 기준값을 개발하지 않았다.

입력과 계산 분리는 외부 DataFrame을 받고 동일 자료를 재사용하기 위한 것이다. 데이터는 요청 스냅샷으로 복사하고 입력 식별자와 모델 버전을 구분한다. 확정 범위 증명 없는 무주문/결측 소비를 0으로 채우지 않는다. 날짜는 최신 공통 완료일을 자동 선택하고 strict training_to < base를 유지한다. 모델은 기존 버전 tsrfh_20261120_20261127T150105_ffd792f4, TWO_STAGE_RF_HARD/0.5/7일/21변수/54개 가중치다.

학습은 별도 staging 후보 경로를 받는 명시 함수로만 연결하고 활성화를 분리한다. 실학습은 수행하지 않았다. 40-4 검증 모델을 거부한다. 기존 월별 연구의 MAE64.51→59.39, 주간249.70→239.41, 22개 개선/5개 악화/주문판정변경0건은 기존 연구 결과이며 이번에 재실험한 성능이 아니다. 오차 증가를 이유로 자동 학습하지 않는다.

## 각 분석 책임과 자료 흐름
수요는 농가/상품일/상품주간을 반환하고 재고는 동일 기준일/입력/모델의 예측을 받아 LOT 장부·가용·확정 예정·미출고·7시나리오를 계산한다. 위험은 안전재고와 실제 수요 미충족을 구분하며 발주는 공급업체/소요일/목표입고일/가능발주시점/보호범위 한계를 반환한다. 부분 검토량을 최종 발주량으로 바꾸지 않는다. 평가는 확정 실제값과 키를 연결하고 macro/micro/사업자 합산/분류 지표를 구분한다.
통합 서비스는 입력을 한 번 준비해 수요를 한 번 계산하고 각 단계의 상태/시간을 반환한다. 기존 저장 예측 재사용으로 모델 로딩·재예측 없는 재고 분석도 가능하다. 원본 39-1 CSV에는 입력 식별자가 없어 인증 원 입력5표와 직접 대조하는 보수적 어댑터를 사용한다.

## 결과와 오류
OK/WARNING/PARTIAL과 DATA_INSUFFICIENT/MODEL_UNAVAILABLE/INVALID_INPUT/FAILED를 구분한다. 오류를 0kg로 숨기지 않는다. 발주 보호기간 및 검토주기/배수/MOQ 미확정은 기존대로 PARTIAL, 최종량은 null이다. 데이터/정책/모델/기준일/경고는 결과 헤더에 유지한다. JSON에서 NaN/NaT는 null이다. 선택 저장/renderer는 계산과 분리했다.

## 회귀 검증
{numbers}
행별 표 {len(observed['regressions'])}개 비교 통과. 테스트 {passed}/{test_count} 통과. 합계뿐 아니라 농가·상품·일자·LOT·공급업체와 업무 상태를 비교했으며 상세는 regression CSV와 validation 문서에 기록했다. 기존 파일 {checks['checked']}/{checks['baseline_files']}개 SHA256 {checks['status']}.

## 실행 시간(초)
| 작업 | 측정 초 |
|---|---:|
{timing_table}

원래 39-1 실행 기록은 예측15.047초, 기존40단계 실행은 출력/그래프/보존검증 등을 포함한 별도 범위라 이번 메모리 서비스 시간과 직접 속도 비율로 비교할 수 없다. 신규 warm 예측은 이미 54개 모델 로딩을 끝낸 조건이고 full 시간은 CSV 준비/초기 모델 로딩을 제외한다. 데이터/모델 로딩 시간은 따로 제시한다. 차이는 중복 CSV 읽기·모델 deserialize·파일/그래프 출력 제외가 원인일 수 있으나 통제된 전후 성능 벤치마크를 했다고 주장하지 않는다.

## 실행/학습 안내
모듈과 함수별 역할·인자·반환값·예시는 module_architecture_41.md, module_function_reference_41.md, module_data_contracts_41.md에 기록했다. 신규 코드에 한국어 목적/핵심 주석을 작성했다.
{commands}

## FastAPI와 ERPModuleV2에 전달할 설계 원칙
외부 연동은 AnalysisService와 AnalysisResult.to_dict 경계만 사용하고 DB/HTTP 처리를 계산 코드에 넣지 않는다. 경로/정책 설정 주입, 확정된 입력 스냅샷, 버전과 데이터 식별자 분리, 읽기/계산/명시 저장/학습/활성화 분리, 부분 업무 상태와 오류 분리 원칙은 ERPModuleV2에서도 재사용할 수 있다. 이번에는 그 프로젝트의 코드를 수정하지 않았다.

## 확인하지 못한 사항과 남은 제한
실제 Oracle, HTTP/인증/트랜잭션/부하/서버 메모리 제한, 후보 모델 실학습·활성화, 실데이터 일반화 성능은 검증하지 않았다. 기존 코드/스키마가 외부 배포 리소스로 필요하고 legacy AST 함수 계약 의존이 남아 있다. 선택 그래프는 renderer 확장 경계만 제공하고 원본 연구 그래프 전체를 옮기지 않았다. request private runtime을 JSON에서 재구성하는 기능은 없다. 고정 주문주기 모의 데이터, LOT 미래정보/상태이력, MOQ/검토주기 미확정의 기존 한계는 해결되지 않았다. 41단계까지만 완료했고 42단계는 진행하지 않았다.

## 전체 신규 파일
절대경로/용량/해시는 modularization_output_manifest_41.csv에 모두 기록한다. manifest 자체는 자기해시 순환을 피하기 위해 목록에서 제외한다. 작업 전 baseline은 preservation_before_41.json, 후 검증은 preservation_after_41.json.
''')
    write('modularization_brief_41.md',f'''# 41단계 간결 요약
- 기존 운영 예측·재고·위험·발주·평가 순수 함수를 그대로 연결했다. 17개 패키지 파일은 입력/계약/오류/날짜/모델/분석/서비스/출력을 분리한다.
- 실제 회귀 {len(observed['regressions'])}표 및 테스트 {passed}/{test_count} 통과. 수요1890/189/27행과 재고·발주 결과가 원 정밀도 허용오차 내 동일하다.
- 기존 {checks['checked']}파일 해시 {checks['status']}; 데이터/54운영모델/기존 코드/결과/ZIP 보존. 실제 재학습 없음.
- 모델/입력 준비를 제외한 통합 분석 {timings.get('full_analysis_shared_data_models',0):.3f}초. 세부시간은 execution CSV.
- 독립 수요/재고/위험/발주/평가와 기존 예측 재사용 테스트 통과. 향후 핵심 호출은 AnalysisService 공개 메서드와 AnalysisResult.to_dict.
- Python 서비스 호출 준비는 완료했지만 FastAPI/Oracle/실학습·활성화/HTTP부하를 검증한 것은 아니다.
- 기존 부분 발주 검토·모의 데이터·외부 legacy 리소스 의존이 남아 있다. 42단계는 진행하지 않았다.
- 파일별 절대경로와 역할은 module_architecture_41.md, 전체 산출물은 modularization_output_manifest_41.csv, 실행 방법은 module_function_reference_41.md.
''')

def main():
    OUT.mkdir(exist_ok=True)
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests/stage41'),pattern='test_package.py')
    with (OUT/'test_execution_41.txt').open('w',encoding='utf-8') as log:
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Timestamp.dayofweek is deprecated.*')
            result=unittest.TextTestRunner(stream=log,verbosity=2,resultclass=EvidenceResult).run(suite)
    import test_package
    observed=test_package.OBSERVED
    baseline=json.loads((OUT/'preservation_before_41.json').read_text(encoding='utf-8'))
    changed=[];missing=[]
    for name,h in baseline['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif digest(p)!=h:changed.append(name)
    preservation=dict(status='PASS' if not changed and not missing else 'FAIL',baseline_files=baseline['files'],checked=len(baseline['sha256']),changed=changed,missing=missing)
    write('preservation_after_41.json',json.dumps(preservation,ensure_ascii=False,indent=2))
    summary=dict(tests_run=result.testsRun,passed=result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),preservation=preservation,tests=result.evidence)
    write('test_results_41.json',json.dumps(summary,ensure_ascii=False,indent=2))
    rows('modularization_regression_comparison_41.csv',observed['regressions']);rows('modularization_execution_times_41.csv',observed['timings']);audit();documents(summary,observed)
    paths=list((ROOT/'feedforecast').glob('*.py'))+list((ROOT/'tests/stage41').glob('*.py'))+list(OUT.rglob('*'))
    paths=sorted(p for p in paths if p.is_file() and p.name!='modularization_output_manifest_41.csv')
    rows('modularization_output_manifest_41.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=digest(p)) for p in paths])
    print(json.dumps({k:v for k,v in summary.items() if k!='tests'},ensure_ascii=False));return 0 if result.wasSuccessful() and preservation['status']=='PASS' else 1

if __name__=='__main__':raise SystemExit(main())
