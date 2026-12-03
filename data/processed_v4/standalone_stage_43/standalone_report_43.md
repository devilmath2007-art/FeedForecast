# FeedForecast V4 — 43단계 독립 실행 상세 보고
## 목적과42단계와의 차이
42단계는 원본 프로젝트 HTTP 통신을 검증했다. 이번에는 IDE/원본 위치와 분리된 실제 복사본, 프로젝트 외부 cwd, Python -I, 원본 파일 접근 차단에서 HTTP10개와 결과를 확인했다. 신규 환경/다른 PC 배포를 완료했다는 뜻은 아니다.

## 시험 구성과 필요한 자료
프로젝트 `C:\FeedForecast_Standalone_Test_43\FeedForecast Portable Copy`, 외부 cwd `C:\FeedForecast_Standalone_Test_43\External Working Directory`, Python `C:\Users\User\.conda\envs\condamin\python.exe`, HTTP `http://127.0.0.1:8122`. 공백 경로와 다른 폴더명을 실제 사용했다. 원 프로젝트를 이동/이름변경/삭제하지 않았다. 동일 이름 시험 폴더가 있으면 고유 경로를 생성하고 덮어쓰지 않는다.
기본 실행 110파일/171,444,240bytes, 선택 지원 포함 117파일/172,013,117bytes. 검증 제어파일/감사까지 포함한 시험영역은 121파일/172,040,866bytes. 최종ZIP을 생성하지 않았다. 실행용 requirements 후보는 별도 파일이며 시험 runtime복사 수에는 포함되지 않는다. 운영 모델54개와 metadata는 현재버전만 복사했다. IDE/전체연구/이전모델/학습자료/대형연구결과는 제외했다. 정확한 파일목록과 이유는 required/optional/copy manifest.

기존프로그램은 run_api → api → feedforecast → analysis_v4 4개 원본 계산정의 구조를 유지했다. 설정/경로는 Python 파일 위치/Path/Settings를 사용한다. analysis의 연구 import를 무작정 따라 복사하지 않고 실제 순수함수 참조를 확인했다. 필요한 증빙 스키마/CSV/마감보고서/정책표가 누락되면503을 반환한다. 직접 실행/외부 cwd/순수Python 가능성을 확인했고 IntelliJ 필수 설정은 없다.

## 경로 수정과 원본 의존 차단
저장예측 옵션의 archive_directory 절대경로 문제 한 곳을 발견했다. feedforecast/data_loader.py의 경로결정만 현재프로젝트 canonical runs/version/base/run명으로 바꿨다. 기존 pointer JSON 및 결과는 전혀 바꾸지 않았다. 수정 전후 소스/diff/해시를 보존했고 기존109테스트를 재실행했다. CSV/모델/예측식/날짜조건/하이퍼파라미터/기준값0.5는 변경하지 않았다.
시험서버의 open/listdir/scandir 접근감사에서 원본프로젝트를 즉시 거부하고 입력/모델/소스쓰기도 차단했다. 실제 원본 접근시도0, 자기54모델/22CSV 파일 접근을 확인했다. 과거 provenance 경로 문자열은 runtime참조와 구분했다. 비교기만 원본 정답CSV를 읽었고 복사본 서버에는 그 경로를 입력으로 주지 않았다.

## Python·모델 버전
Python3.12.16/현재 Anaconda 환경. runtime직접의존 FastAPI/Uvicorn/Pydantic/NumPy/pandas/sklearn/joblib 및 현재 marker 조건의 간접의존성을 requirements 후보에 pin했다. 전체pip freeze가 아니다. 저장모델의 numpy/pandas/sklearn/joblib metadata와 실제 설치버전을 비교했고 현재54개 모델이 로딩·예측했다. 다른 sklearn버전/OS/새가상환경 호환성은 미검증이다. 테스트httpx/감사packaging과 그래프matplotlib의 책임을 분리했다. 환경설치·변경은 하지 않았다.

## 실제 HTTP 및 회귀
| 항목 | 독립 HTTP 실제 결과 |
|---|---:|
| 모델 / 학습 종료 / 기준일 | TWO_STAGE_RF_HARD / 2026-11-20 / 2026-11-21 |
| 예측기간 | 2026-11-22 ~ 2026-11-28 |
| 총 예상 수요 | 282379.089490297833kg |
| 농가 / 상품일 / 상품주간 행 | 1890 / 189 / 27 |
| 가용 재고 | 261997.73kg |
| 정상 / 제외 지연 입고 | 139000.00 / 28000.00kg |
| BASE 안전재고 미달 / 부족 | 14 / 8개 |
| BASE 미충족 / 최초 부족일 | 28193.779097204322kg / 2026-11-23T00:00:00 |
| 발주 검토 상품 / 부분 검토량 | 14개 / 44663.497239890559kg |
| 무입고 부족 / 미충족 | 18개 / 49261.982827064181kg |
| 최종 발주량 | null / PARTIAL 유지 |

기존41단계74개/42단계35개(총109) 테스트를 경로 수정 후 재실행해 통과했다. 독립 복사·HTTP·접근·회귀·오류 검사는 630개 모두 통과. 이 수에는 파일별 복사 전후해시와 표별 컬럼 비교가 포함되므로 endpoint 개수와 다르다. 기존42단계와 같은15표를 원 CSV 정밀도로 행별 검증했다. 수량 rtol=0/atol=1e-7kg, 날짜/위험/부분량 상태는 정확 비교. JSON에는 NaN/NaT가 null이다. 기존 파일 2475개 중 2474개 그대로, 허용된 경로소스1개 변경, 예상외 변경/누락0. 모델·데이터·기존 보고서·그래프·ZIP 해시는 모두 유지됐다.

## 실제 최초 요청과 후속 요청 시간
| 작업 | 초 | 측정 범위 |
|---|---:|---|
| server_start | 1.227141 | fresh_process_import_framework_lifespan_no_model_backend_preload |
| health_before_first_analysis | 0.100383 | actual_local_HTTP_including_body_read |
| cold_first_full_HTTP | 22.816328 | actual_local_HTTP_including_body_read |
| second_full_HTTP | 15.069575 | actual_local_HTTP_including_body_read |
| /api/v1/status | 2.194325 | actual_local_HTTP_including_body_read |
| /api/v1/data/status | 2.124122 | actual_local_HTTP_including_body_read |
| /api/v1/models/current | 0.239082 | actual_local_HTTP_including_body_read |
| /docs | 0.001710 | actual_local_HTTP_including_body_read |
| /redoc | 0.026246 | actual_local_HTTP_including_body_read |
| /openapi.json | 0.033102 | actual_local_HTTP_including_body_read |
| warm_demand_HTTP | 6.510944 | actual_local_HTTP_including_body_read |
| inventory/projection_copied_saved_reuse | 7.963939 | actual_local_HTTP_including_body_read |
| inventory/risk_copied_saved_reuse | 8.295281 | actual_local_HTTP_including_body_read |
| purchase/recommendation_copied_saved_reuse | 10.811311 | actual_local_HTTP_including_body_read |
| evaluation_HTTP | 0.065344 | actual_local_HTTP_including_body_read |
| cold_model_resource_time | 3.955490 | hash_checks_and_model_load_pair_not_backend_import |
| cold_json_conversion | 0.938941 | filter_and_AnalysisResult_to_dict_not_full_HTTP_encoding |
| warm_model_resource_time | 0.228238 | hash_checks_and_model_load_pair_not_backend_import |
| warm_json_conversion | 0.982675 | filter_and_AnalysisResult_to_dict_not_full_HTTP_encoding |
| first_data_preparation | 1.801233 | CSV_parse_types_fingerprint_during_first_full |
| cold_request_pipeline | 22.712810 | Resources_execute_input_service_and_render_not_final_encoding |

첫 통합 요청 전에 health만 호출했다. startup은 모델/CSV/backend를 미리 로딩하지 않는다. sklearn라이브러리 import도 첫 요청에 남겨 두었고 audit 학습 차단도 이때 적용했다. cold_model_resource_time은 개별load_pair의 hash/역직렬화이며 backend import는 최초 HTTP/요청pipeline시간에 포함된다. 최초 데이터 준비는 이 첫 통합 중에 수행된다. json_conversion은 필터와 to_dict만이고 최종응답 인코딩/전송은 HTTP전체시간에 포함된다. 같은 상세수준/7시나리오를 두 번 요청했으며 두 번째도 계산 재실행이지 결과캐시조회가 아니다. OS 디스크캐시를 비우지 않았으므로 여기서 cold는 새 프로세스의 데이터/모델/backend 미로딩 상태를 의미한다. 41단계11.781초는 입력/모델 제외,42단계22.865/22.321초는 앞선예측으로 모델준비된 HTTP라 이번cold시간과 직접속도향상률을 계산하지 않는다.

추가 발견: 기존 api/dependencies.py의 render가 AnalysisResult.child를 새로 만들 때 elapsed_seconds를 넘기지 않아 HTTP 헤더 elapsed_seconds가0으로 초기화된다. 실제 계산0초라는 뜻이 아니다. 이번 검증은 요청pipeline의 api_timing.analysis_and_input_seconds와 외부 HTTP 시계로 측정했으며0인 헤더를 실측시간으로 사용하지 않았다. 첫 pipeline은 입력·서비스·render 포함, 최종 인코딩/네트워크 제외다. 두번째 응답원문은 저장하지 않아 내부pipeline 세부값은 이번 증빙에서 복원하지 않고 HTTP 총시간만 제공한다. 검증 스크립트는 향후에도 api_timing을 사용하도록 정정했다. 분석 수량/날짜에는 영향이 없고 경로 수정 범위를 넘는 기존 API 메타데이터 수정은 수행하지 않았다.

## 누락/오류/종료와 한계
건강조회200과 실제분석준비실패503을 구분했다. 데이터누락,metadata누락,가중치누락,잘못된root/버전,충돌포트,학습일과같은요청일,없는상품,필수라이브러리import실패를 시험했다. 원본파일 삭제·변경이나 가상환경을 파괴하는 시험을 하지 않았다. 복사한 정상모델도 삭제하지 않고 별도 sparse fault폴더로 검증했다. 검증서버만 정상종료했다.

| 범위 | 확인 상태 |
|---|---|
| 동일 PC의 다른 이름/공백 포함 폴더 | 실제 HTTP 통과 |
| IntelliJ 없이 Python 프로세스 | 실제 Uvicorn HTTP 통과 |
| 프로젝트 밖 cwd / Python -I | 실제 통과 |
| 현재 condamin 환경 | 실제 통과 |
| 신규 가상환경 설치·실행 | 미검증 |
| 다른 컴퓨터/사용자 Python 설치 | 미검증(실행구조와 경로만 검토) |
| 다른 운영체제 | 미검증 |

인증/권한/외부공개/Oracle/Spring/React는 이번 범위가 아니다. 독립복사 검증은 동일 PC/같은Python환경 검증이며 다른PC 완전배포 보장은 아니다. 미확정MOQ/검토주기와 고정주문주기모의데이터의 기존한계도 유지된다. 44단계에 넘어갈 로컬실행/JSON분석 기반은 준비됐지만 Oracle형식정리와45/49단계최종전달은 진행하지 않았다.

## 실행 안내·ERPModuleV2 재사용 원칙
실제 시험 주소: http://127.0.0.1:8122, Swagger http://127.0.0.1:8122/docs (검증 후 서버 종료).

현재 사용자 환경의 직접 실행 예시:
```powershell
Set-Location -LiteralPath 'C:\FeedForecast_Standalone_Test_43\External Working Directory'
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 'C:\FeedForecast_Standalone_Test_43\FeedForecast Portable Copy\run_api.py'
```
위 진입점 기본 포트는8000이다. 실제 검증 서버는 충돌 방지를 위해 빈 임시 포트8122에서 같은 app을 실행했다.

임의 사용자/다른 Python 위치에 적용하는 일반 예시:
```powershell
# 아래 이름은 자리표시자이므로 전달받은 실제 경로로 바꾼다.
& '<Python interpreter path>\python.exe' -B -X utf8 '<Copied project>\run_api.py'
# 프로젝트 외부 cwd + 포트 변경:
& '<Python interpreter path>\python.exe' -I -B -X utf8 -m uvicorn api.main:app --app-dir '<Copied project>' --host 127.0.0.1 --port 8001
```
기본 주소127.0.0.1:8000, /docs, /redoc, /openapi.json. 외부 공개0.0.0.0을 사용하지 않는다. Ctrl+C로 자신이 시작한 서버만 종료한다. 포트 충돌은 `Get-NetTCPConnection -LocalPort 8000 -State Listen`으로 확인하고 다른 프로그램을 종료하지 말고 다른 빈 포트를 지정한다.

IntelliJ를 쓰려면 Script path를 복사본 run_api.py로, 인터프리터를 본인의 호환 Python으로 설정한다. Working directory는 복사본 root가 편리하지만 __file__ 기준 동작으로 외부 cwd도 가능하다. Python 모듈 Uvicorn을 직접 실행하면 --app-dir를 복사본으로 지정한다. 별도 IDE 파일은 필요하지 않다.

이 실행안내는 초안이다. ERPModuleV2에서도 __file__기준 root/명시설정, 계산과I/O 분리, 상대 artifact식별자, 모델과데이터 버전분리, health와readiness구분, 새환경미검증범위명시, 해시/접근감사로 복사본자립성증명 원칙을 활용할 수 있다. 해당프로젝트 코드를 변경하지 않았다.

## 전체 산출물
standalone_output_manifest_43.csv에 원본프로젝트 안의 신규보고서/테스트 절대경로·크기·SHA256을 기록한다. 자기해시순환을 피하기 위해manifest자체는 제외한다. 복사본 파일은 copy_manifest_43.csv에 별도 기록했고 .verification 감사/제어자료는 시험용 부속자료이다. source_change_hashes_43.json은 허용된원본소스1개 전후해시, preservation_after_43.json은 전체기존보존검사다.
