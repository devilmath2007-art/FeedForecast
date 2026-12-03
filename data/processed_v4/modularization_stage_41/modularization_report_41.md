# FeedForecast V4 — 41단계 모듈화 상세 보고서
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
| 항목 | 신규 실제 계산 |
|---|---:|
| 예측 기준일 / 학습 종료일 | 2026-11-21 / 2026-11-20 |
| 농가/상품일/상품주간 행 | 1890 / 189 / 27 |
| 7일 총 예측 | 282379.089490297833 kg |
| 장부 재고 | 261997.73 kg |
| BASE 안전재고 미달/부족 상품 | 14 / 8 |
| BASE 예상 미충족 | 28193.779097204322 kg |
| 무입고 부족 상품/미충족 | 18 / 49261.982827064181 kg |

행별 표 15개 비교 통과. 테스트 74/74 통과. 합계뿐 아니라 농가·상품·일자·LOT·공급업체와 업무 상태를 비교했으며 상세는 regression CSV와 validation 문서에 기록했다. 기존 파일 2397/2397개 SHA256 PASS.

## 실행 시간(초)
| 작업 | 측정 초 |
|---|---:|
| data_preparation_22_csv_once | 0.781000 |
| model_metadata_hash_and_54_loads | 3.141000 |
| demand_forecast_warm_models | 5.422000 |
| full_analysis_shared_data_models | 11.781000 |
| inventory_all_7_scenarios | 3.453000 |
| inventory_risk | 0.453000 |
| purchase_analysis | 2.344000 |
| package_import_fresh_process | 0.032544 |

원래 39-1 실행 기록은 예측15.047초, 기존40단계 실행은 출력/그래프/보존검증 등을 포함한 별도 범위라 이번 메모리 서비스 시간과 직접 속도 비율로 비교할 수 없다. 신규 warm 예측은 이미 54개 모델 로딩을 끝낸 조건이고 full 시간은 CSV 준비/초기 모델 로딩을 제외한다. 데이터/모델 로딩 시간은 따로 제시한다. 차이는 중복 CSV 읽기·모델 deserialize·파일/그래프 출력 제외가 원인일 수 있으나 통제된 전후 성능 벤치마크를 했다고 주장하지 않는다.

## 실행/학습 안내
모듈과 함수별 역할·인자·반환값·예시는 module_architecture_41.md, module_function_reference_41.md, module_data_contracts_41.md에 기록했다. 신규 코드에 한국어 목적/핵심 주석을 작성했다.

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


## FastAPI와 ERPModuleV2에 전달할 설계 원칙
외부 연동은 AnalysisService와 AnalysisResult.to_dict 경계만 사용하고 DB/HTTP 처리를 계산 코드에 넣지 않는다. 경로/정책 설정 주입, 확정된 입력 스냅샷, 버전과 데이터 식별자 분리, 읽기/계산/명시 저장/학습/활성화 분리, 부분 업무 상태와 오류 분리 원칙은 ERPModuleV2에서도 재사용할 수 있다. 이번에는 그 프로젝트의 코드를 수정하지 않았다.

## 확인하지 못한 사항과 남은 제한
실제 Oracle, HTTP/인증/트랜잭션/부하/서버 메모리 제한, 후보 모델 실학습·활성화, 실데이터 일반화 성능은 검증하지 않았다. 기존 코드/스키마가 외부 배포 리소스로 필요하고 legacy AST 함수 계약 의존이 남아 있다. 선택 그래프는 renderer 확장 경계만 제공하고 원본 연구 그래프 전체를 옮기지 않았다. request private runtime을 JSON에서 재구성하는 기능은 없다. 고정 주문주기 모의 데이터, LOT 미래정보/상태이력, MOQ/검토주기 미확정의 기존 한계는 해결되지 않았다. 41단계까지만 완료했고 42단계는 진행하지 않았다.

## 전체 신규 파일
절대경로/용량/해시는 modularization_output_manifest_41.csv에 모두 기록한다. manifest 자체는 자기해시 순환을 피하기 위해 목록에서 제외한다. 작업 전 baseline은 preservation_before_41.json, 후 검증은 preservation_after_41.json.
