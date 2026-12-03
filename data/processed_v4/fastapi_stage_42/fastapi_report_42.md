# FeedForecast V4 — 42단계 구현 보고서
## 목적과 구현
41단계 AnalysisService를 HTTP Request로 호출하고 JSON Response로 반환하는 로컬 내부 분석 API를 구현했다. 분석 알고리즘/날짜/하이퍼파라미터/0.5/운영 버전은 변경하지 않았다. 기존 package 17파일과 데이터/모델/기존 결과를 그대로 보존했다. 서비스 공개 함수 중 학습은 HTTP에 노출하지 않는다.

## 통신 구조와 파일 역할
| 절대경로 | 역할 |
|---|---|
| `C:\PythonStudy\FeedForecast\api\__init__.py` | 패키지 선언 |
| `C:\PythonStudy\FeedForecast\api\config.py` | 표시 이름/버전/로컬 주소 |
| `C:\PythonStudy\FeedForecast\api\schemas.py` | Pydantic 요청/응답 및 금지 필드 |
| `C:\PythonStudy\FeedForecast\api\dependencies.py` | 수명별 리소스/읽기 전용 입력 캐시/모델 캐시/계산 직렬화/출력 필터·요약 |
| `C:\PythonStudy\FeedForecast\api\error_handlers.py` | 오류 분류/HTTP 매핑/내부 정보 비노출 |
| `C:\PythonStudy\FeedForecast\api\routes.py` | 기능별 태그의 10개 endpoint와 서비스 호출 |
| `C:\PythonStudy\FeedForecast\api\main.py` | 애플리케이션 팩토리/수명/Router 등록 |
| `C:\PythonStudy\FeedForecast\run_api.py` | IntelliJ와 콘솔 직접 실행 진입점 |

GET은 상태/정보 조회, POST는 복잡한 분석 요청이며 주문/구매/입출고 등록이 아니다. `api/main.py`가 FastAPI app 및 lifespan을 만들고 Router가 endpoint를 등록한다. schemas.py는 입력 형식만 검사하고 dependencies.py가 확정 데이터/모델을 제공한다. 실제 수요/재고/위험/발주/평가는 기존 서비스만 호출한다. run_api.py는 Uvicorn을 localhost에 실행한다.

## 용어와 실제 코드의 관계
| 영어 | 단어 의미와 역할 |
|---|---|
| API (Application Programming Interface) | Application 응용프로그램, Programming 프로그래밍, Interface 접점: 외부 프로그램의 호출 계약 |
| FastAPI | Fast 빠른, API 호출 접점: 요청 검증·라우팅·OpenAPI를 제공하는 Python framework |
| Uvicorn / ASGI | Uvicorn은 서버 제품명, ASGI는 Asynchronous 비동기 Server 서버 Gateway 관문 Interface 접점: 네트워크 연결을 받아 FastAPI 앱 실행 |
| Router / Endpoint | Route 경로 + er 처리자 / End 끝 + point 지점: routes.py의 경로 묶음과 개별 호출 주소 |
| GET / POST | Get 가져오기 / Post 보내기: 조회와 분석입력 전달에 각각 사용 |
| Request / Response | 요청 / 응답: Pydantic 입력과 JSON 결과 |
| JSON (JavaScript Object Notation) | JavaScript 언어, Object 객체, Notation 표기: 언어 간 구조화 전송 형식 |
| Pydantic / Schema | Pydantic은 검증 라이브러리명 / Schema 구조·형식: schemas.py의 필수/선택/금지값 검증 |
| HTTP Status Code | Hypertext 하이퍼텍스트 Transfer 전송 Protocol 규약 / Status 상태 Code 부호: 200/400/404/409/422/503/500 |
| Dependency | 의존 자원: Depends(resources)로 수명별 분석 자원을 받음 |
| Swagger UI / OpenAPI | Swagger는 문서 도구명, UI User 사용자 Interface 화면 / Open 공개 API 계약: /docs와 /openapi.json |
| Cache / Lock / Lifespan | 재사용 저장 / 동시 접근 잠금 / 앱 수명: 모델·입력 재사용과 종료 정리 |
| Thread Pool / Event Loop | Thread 실행 흐름, Pool 자원 묶음 / Event 사건, Loop 반복: 동기 계산은 작업 thread로 위임 |

## endpoint 목록
| Method | 경로 | 기능 |
|---|---|---|
| GET | `/health` | 가벼운 서버 생존 확인 |
| GET | `/api/v1/data/status` | 데이터 확보·확정 상태 확인 |
| GET | `/api/v1/models/current` | 현재 운영 모델 메타데이터와 파일 해시 조회 |
| GET | `/api/v1/status` | 서버와 별개인 실제 분석 준비 상태 |
| POST | `/api/v1/forecast/demand` | 기존 HARD 모델의 7일 예상 주문량(kg) |
| POST | `/api/v1/inventory/projection` | LOT·MAX 정책의 예상 재고(kg) |
| POST | `/api/v1/inventory/risk` | 안전재고 미달과 실제 수요 미충족 구분 |
| POST | `/api/v1/purchase/recommendation` | 부분 발주 검토량과 공급업체 후보 |
| POST | `/api/v1/analysis/run` | 한 번의 예측으로 재고·위험·발주 통합 분석 |
| POST | `/api/v1/evaluation/forecast` | 확정 실제값을 이용한 과거 예측 성능 평가 |

## 입력/응답·날짜·오류
기존 AnalysisResult 필드와 상태를 유지하고 HTTP 전달용 표시/시간만 추가한다. 필터 후 사업자·상품 총계를 표시하고 기본 농가 상세는 제외한다. 부정확한 타입/미지원 필드는422, 대상없음404, 소속오류400, strict 학습일/미래완료일 충돌409, 자료/모델불가503, 예상외500. 오류 메시지는 공개용이고 개발자 로그에 원인을 남긴다. 부분 발주 제한은 HTTP200/PARTIAL이며 최종량 null, 거래를 생성하지 않는다. DataFrame/Timestamp/date/datetime/NumPy 정수·실수·bool/NaN/NaT/Infinity/None을 표준 JSON으로 검증했다. 원 수량을 표시 반올림하지 않는다.

최신 완료일은 기존 date_manager 규칙이며 오늘 날짜를 예측 기준일로 고정하지 않는다. training_from <= training_to < base, 예측은 base+1..7. 과거 기준일에 맞지 않는 현재 모델을 사용하거나 연구 모델을 자동 선택하지 않는다. 평가는 호출자가 제공하는 확정 실제값만 사용하고 미래마감/키불일치/미확정을 거부한다.

## 통합 서비스·데이터·모델·동시성
통합 요청은 데이터 한 스냅샷→예측 한 번→재고→위험→부분 발주→JSON. 기존 서비스의 run_full_analysis로 예측 중복을 방지한다. lifespan은 계산을 실행하지 않고 리소스만 만들며 /health는 가볍다. 데이터/인증/정책파일 해시를 매번 확인하고 바뀐 경우 재인증 로딩, 실패 시 stale 자료 사용 금지. 새 확정자료의 자동동기화는 미구현이며 파일/마감 증빙을 기존 수집정책에 맞춰 별도 준비해야 한다. 현재 API는 인증 V4 스냅샷만 제공한다.
모델 리소스는 41단계 manager로 재사용하고 파일 해시/메타데이터/현재 포인터를 재검증한다. 요청별 mutable 자료를 결과 캐시에 넣지 않는다. 계산은 동기 endpoint/threadpool에서 한 번에 하나씩 수행해 event loop 차단/CPU 과사용을 줄인다. 결과 캐시/Redis/Celery/분산 큐는 없다. 저장39-1 결과 재사용은 명시 옵션과 동일입력/기준일/현재모델 검사 후만 수행한다. 실행 시간과 저장결과 조회를 구분한다.

## 실제 응답과 회귀
| 항목 | 실제 HTTP 응답 |
|---|---:|
| 학습 종료일 / 예측 기준일 | 2026-11-20 / 2026-11-21 |
| 예측기간 | 2026-11-22 ~ 2026-11-28 |
| 농가/상품일/상품주간 행 | 1890 / 189 / 27 |
| 총 예상 주문량 | 282379.089490297833 kg |
| 장부 / 가용 재고 | 261997.73 / 261997.73 kg |
| 정상 입고 / 제외 지연 미입고 | 139000.00 / 28000.00 kg |
| BASE 안전재고 미달 / 부족 | 14 / 8개 |
| BASE 미충족 / 최초 부족일 | 28193.779097204319 kg / 2026-11-23T00:00:00 |
| BASE 발주 검토 상품 / 부분량 | 14개 / 44663.497239890552 kg |
| 무입고 부족 / 미충족 | 18개 / 49261.982827064181 kg |
| 최종 발주 상태 | PARTIAL, 최종량 null |

기존41단계74개 및 신규42단계35개 unittest 모두 통과. 실제 Uvicorn HTTP 검증 391/391개 통과. HTTP 검증 개수에는 표별 개별 컬럼의 상태·날짜·숫자 비교가 포함되며 독립 endpoint 수와 다르다. 회귀 표 15개. 보존검사 2431개 변경0/누락0. 실제 HTTP 검증 중 clf/reg.fit 및 기존 train을 차단했다. 새 결과·그래프·모델 자동 생성은 기존 파일 해시와 신규 산출물 목록으로 확인했다. JSON 예제는 검증 스크립트가 명시 저장했다.

## 시간 측정(초)
| 작업 | 초 | 범위 |
|---|---:|---|
| server_start_until_health | 2.704379 | subprocess_start_includes_validation_training_guards_import |
| /health | 0.019999 | actual_local_HTTP_including_body_read |
| /openapi.json | 0.037514 | actual_local_HTTP_including_body_read |
| /docs | 0.023206 | actual_local_HTTP_including_body_read |
| /redoc | 0.014975 | actual_local_HTTP_including_body_read |
| /api/v1/models/current | 0.163853 | actual_local_HTTP_including_body_read |
| /api/v1/data/status | 4.531944 | actual_local_HTTP_including_body_read |
| /api/v1/status | 3.494252 | actual_local_HTTP_including_body_read |
| first_demand | 15.898019 | actual_local_HTTP_including_body_read |
| initial_data_preparation | 1.262614 | load_csv_parse_convert_fingerprint_no_network |
| initial_model_resources | 5.836264 | 54_model_objects_hash_check_and_load_pair_total |
| warm_demand | 9.936745 | actual_local_HTTP_including_body_read |
| first_full | 22.865075 | actual_local_HTTP_including_body_read |
| subsequent_full | 22.320847 | actual_local_HTTP_including_body_read |
| first_demand_JSON_conversion | 0.218155 | response_selection_and_AnalysisResult_to_dict |
| warm_demand_JSON_conversion | 0.127651 | response_selection_and_AnalysisResult_to_dict |
| first_full_JSON_conversion | 1.318119 | response_selection_and_AnalysisResult_to_dict |
| subsequent_full_JSON_conversion | 1.552354 | response_selection_and_AnalysisResult_to_dict |
| inventory/projection_saved_reuse | 12.004654 | actual_local_HTTP_including_body_read |
| inventory/risk_saved_reuse | 11.634025 | actual_local_HTTP_including_body_read |
| purchase/recommendation_saved_reuse | 15.997778 | actual_local_HTTP_including_body_read |
| evaluation | 0.090531 | actual_local_HTTP_including_body_read |
| evaluation_zero_actual | 0.091055 | actual_local_HTTP_including_body_read |

최초 수요 요청은54개 모델 로딩을 포함한다. initial_model_resources는 기존 load_pair의 파일해시 확인/역직렬화 총시간이며 metadata 조회/특징/JSON은 별도다. 최초 데이터 준비는 첫 data/status 요청에서 수행했고 시간값을 보존해 표에 제시했다. first_full은 서버 최초 통합 요청이지만 앞선 수요 요청으로 모델과 입력이 이미 준비된 조건이다. subsequent_full은 같은 상세/시나리오 요청의 재계산이며 캐시 결과 조회가 아니다. 실제 전체 HTTP 응답은 네트워크·잠금·입력·계산·JSON 인코딩/검증·읽기를 포함한다. json_conversion은 결과 필터/AnalysisResult.to_dict 범위로 최종 FastAPI/HTTP 인코딩 전체가 아니다. 서버시작시간은 검증용 fit 차단을 설치하기 위한 sklearn import도 포함한다. 기존41단계11.781초는 입력/모델 준비 제외 계산이므로 단순 향상률을 계산하지 않는다.

## 보안/한계/후속 연동
127.0.0.1 한 프로세스 전용. 인증·권한/서비스 간 접근 보호/요청 body 크기 총량 제한/계산 대기열 취소·시간제한/대규모 부하는 구현·검증하지 않았다. 사업자 필터는 실제 권한 검증이 아니다. 모델경로/SQL/CRUD/학습/교체 endpoint 없음, CORS 전체허용 없음. Swagger/ReDoc HTML은 표준 문서 외부 JS 자원을 사용할 수 있어 오프라인 브라우저 자산 로딩까지 검증한 것은 아니다. localhost HTML/OpenAPI와 실제 API HTTP를 확인했다.
향후 Spring Boot는 상태/오류/부분량 계약을 이해해 HTTP client로 연결하고 인증 및 서비스 간 접근 보호를 추가해야 한다. Oracle 연동은 기존 테이블/날짜 규칙·트랜잭션 정책을 지키는 후속 범위이며 이번에 접속하지 않았다. 독립 배포는 기존 분석소스/스키마/모델 리소스 의존성을 포함해43단계에서 검증할 사항이다. 모의 고정 주문주기·상태이력·미래 LOT·미확정MOQ 한계는 그대로다. 학습/저장/활성화 분리와 입력 스냅샷/버전·상태 계약은 ERPModuleV2에도 재사용할 설계 원칙이며 해당 프로젝트를 수정하지 않았다.

## 실행과 산출물

```powershell
Set-Location -LiteralPath 'C:\PythonStudy\FeedForecast'
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 run_api.py
# 동일 앱을 Uvicorn 모듈로 실행하는 대안 (동시에 둘을 실행하지 않음)
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

기본 주소 http://127.0.0.1:8000, Swagger UI http://127.0.0.1:8000/docs,
ReDoc http://127.0.0.1:8000/redoc, OpenAPI http://127.0.0.1:8000/openapi.json.
자동 reload/다중 worker/외부 공개 바인딩/CORS 전면 허용은 설정하지 않았다. 8000이 사용 중이면 소유자를 종료하지 말고 Uvicorn 대안 명령에서 비어 있는 포트로 변경한다. 서버 종료는 실행한 콘솔의 Ctrl+C다.

IntelliJ: 기존 프로젝트의 Python Run Configuration에서 Script path를 `C:\PythonStudy\FeedForecast\run_api.py`, Python interpreter를 `C:\Users\User\.conda\envs\condamin\python.exe`, Working directory를 `C:\PythonStudy\FeedForecast`, Interpreter options를 `-B -X utf8`로 설정한다. 또는 Module name `uvicorn`, Parameters `api.main:app --host 127.0.0.1 --port 8000`을 사용한다. IDE 파일을 이번에 변경하지 않았다.

전체 신규 파일의 절대경로/용량/SHA256은 fastapi_output_manifest_42.csv. manifest 자체는 자기 해시 순환을 피하기 위해 목록에서 제외한다. 테스트 스크립트 tests/stage42/validate_http.py가 실제 로컬 서버만 시작·정상 종료한다. 42단계까지만 수행했으며43단계 이후는 진행하지 않았다.
