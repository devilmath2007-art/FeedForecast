"""실제 검증 증빙을 사용한 42단계 한글 문서. API의 고정 응답 자료가 아니다."""
import inspect,json,importlib.metadata,ast
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/fastapi_stage_42'

def write(name,text):(OUT/name).write_text(text.strip()+'\n',encoding='utf-8')

def reports(summary,times,reg):
    from api.main import app
    from feedforecast import AnalysisService
    port=summary['port'];base=f'http://127.0.0.1:{port}'
    full=json.loads((OUT/'full_response_42.json').read_text(encoding='utf-8'));f=json.loads((OUT/'forecast_response_42.json').read_text(encoding='utf-8'))
    timing={x['operation']:x['seconds'] for x in times}
    versions={n:importlib.metadata.version(n) for n in ['fastapi','uvicorn','pydantic','pandas','numpy','scikit-learn','httpx','starlette']}
    modules={'api/__init__.py':'패키지 선언','api/config.py':'표시 이름/버전/로컬 주소','api/schemas.py':'Pydantic 요청/응답 및 금지 필드','api/dependencies.py':'수명별 리소스/읽기 전용 입력 캐시/모델 캐시/계산 직렬화/출력 필터·요약','api/error_handlers.py':'오류 분류/HTTP 매핑/내부 정보 비노출','api/routes.py':'기능별 태그의 10개 endpoint와 서비스 호출','api/main.py':'애플리케이션 팩토리/수명/Router 등록','run_api.py':'IntelliJ와 콘솔 직접 실행 진입점'}
    modtable='\n'.join(f'| `{ROOT/p}` | {role} |' for p,role in modules.items())
    endpoints=[]
    # 설치된 FastAPI는 include_router를 지연 전개하므로 최종 OpenAPI 경로를 사용한다.
    for path,operations in app.openapi()['paths'].items():
        for method,operation in operations.items():
            if method in ['get','post']:endpoints.append(f'| {method.upper()} | `{path}` | {operation.get("summary","")} |')
    endpoint_table='\n'.join(endpoints)
    commands=r'''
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
'''
    examples=r'''
```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/models/current'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/analysis/run' -Method Post -ContentType 'application/json' -Body '{}'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/forecast/demand' -Method Post -ContentType 'application/json' -Body '{"business_id":1,"detail":"farm"}'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/inventory/risk' -Method Post -ContentType 'application/json' -Body '{"scenarios":["BASE","NO_FUTURE_RECEIPTS"],"reuse_saved_forecast":true}'
```

Swagger UI에서 원하는 endpoint를 펼치고 **Try it out → Request body 입력 → Execute** 순서로 호출한다. GET은 body가 없다. 분석 POST는 `{}`도 유효하다. Request example: `{"horizon_days":7,"detail":"product","scenarios":["BASE"]}`. 농가 상세 `detail:"farm"`, 요약만 `detail:"summary"`. 날짜 명시 예: `"forecast_base_date":"2026-11-21"`이며 일반 실행은 생략해 최신 완료일을 사용한다.

평가 요청 예(7일 전체가 필요):
```python
from urllib.request import Request, urlopen
import json
predictions = [dict(business_id=1, product_id=1, origin_date='2020-01-01',
                    forecast_date=f'2020-01-{h+1:02}', horizon_day=h,
                    predicted_kg=float(h+1)) for h in range(1,8)]
actuals = [dict(business_id=1, product_id=1, origin_date='2020-01-01',
               forecast_date=f'2020-01-{h+1:02}', horizon_day=h,
               actual_kg=float(h)) for h in range(1,8)]
body = dict(predictions=predictions, actuals=actuals,
            actual_complete_through='2020-01-08', actual_confirmed=True)
request = Request('http://127.0.0.1:8000/api/v1/evaluation/forecast',
                  data=json.dumps(body).encode(),
                  headers={'Content-Type':'application/json'}, method='POST')
with urlopen(request) as response:
    print(json.load(response))
```
이 작은 수식 예제는 테스트용이며 V4 거래나 운영 예측 입력으로 저장하지 않는다. 실제 호출자는 확정 실제값 출처를 보증해야 한다.
'''
    write('fastapi_existing_structure_audit_42.md',f'''# 기존 구조·환경 조사 — 42단계
작업 전 파일 {summary['preservation']['files']}개 SHA256 기록. 41단계 보고서/함수 참조/계약/구조/검증 문서 및 실제 서비스 소스를 확인했다. 기존 feedforecast 17개 파일은 수정하지 않았다.

## 환경
```json
{json.dumps(versions,ensure_ascii=False,indent=2)}
```
추가 설치/버전 변경 없음. 실행 Python: C:\\Users\\User\\.conda\\envs\\condamin\\python.exe.

## 실제 공개 함수
생성자 AnalysisService(settings=None, model_manager=None).
{chr(10).join('- `'+name+str(inspect.signature(fn))+'`' for name,fn in inspect.getmembers(AnalysisService,inspect.isfunction) if not name.startswith('_'))}

서비스 입력은 InputData/테이블별 DataFrame/records/None이며 CSV 기본값을 None으로 읽는다. 모델 관리는 ModelManager가 54개 객체를 root/version/business/product/해시 키로 캐시한다. normalize/choose_origin/training_window와 엄격한 학습일 규칙을 재사용한다. 결과는 AnalysisResult, JSON은 to_dict. 오류는 AnalysisError/기존 ForecastError를 상태로 변환한다. 내부 _runtime은 Python에서만 재고→위험→발주를 연결하고 JSON에는 포함되지 않는다.

기존 데이터 로더는 같은 자료를 서비스 요청마다 읽을 수 있으므로 API Resources에서 22표 및 인증/날짜/정책 참고 파일의 byte 해시로 스냅샷을 재사용한다. 변경 감지 시 인증 로더를 다시 호출하고 실패 시 오래된 자료로 처리하지 않는다. 마감 메타데이터 자동 생성/자동 동기화는 없다. 서비스는 요청별 표를 복사하며 모델 리소스만 공유한다. API는 RLock으로 고비용 분석을 하나씩 수행한다. /health는 이 잠금을 잡거나 데이터/모델을 읽지 않는다.

41단계 단위 테스트 74개를 그대로 재실행해 통과했다. 알고리즘/날짜/모델/코드의 중대한 결함은 발견하지 않았다. HTTP 계층에서 필요한 필터/응답 요약/검증/오류 비노출만 신규 구현했다. 기존 학습 기능은 보존하되 endpoint로 노출하지 않는다.
''')
    write('fastapi_architecture_42.md',f'''# FastAPI 구조 — 42단계
## 통신 흐름
외부 프로그램/Swagger → localhost Uvicorn → FastAPI Router → Pydantic Request → Resources Dependency → 기존 AnalysisService → AnalysisResult.to_dict → JSON Response. 앞으로 Spring Boot가 HTTP client가 될 수 있지만 이번에는 Spring Boot/React 코드를 작성하지 않았다.

| 절대경로 | 역할 |
|---|---|
{modtable}

제안의 routers 7개 파일은 현재 10개 endpoint 규모에서 중복 보일러플레이트를 줄이기 위해 api/routes.py 하나로 묶고 태그를 기능별로 구분했다. API 패키지는 7개 Python 파일과 별도 run_api.py다. 계산은 기존 package를 호출하고 재구현하지 않았다. 내부 render 함수는 결과 필터·합계 표시만 하며 예측/재고/발주 정책 계산이 아니다.

## 수명/동시성
lifespan 시작은 서비스와 빈 캐시만 만들며 데이터/모델/전체 분석은 요청 시 지연 로딩한다. 종료 시 메모리 리소스를 해제한다. 동기 def endpoint는 FastAPI threadpool에서 실행하므로 CPU 계산을 event loop에서 직접 수행하지 않는다. 단일 프로세스 RLock으로 동시에 한 개 계산만 진행한다. 같은 분석의 반복 요청 결과 자체를 캐시하지 않고 재계산/직렬화하며 통합 요청 내부에서는 예측 한 번만 실행한다. 기다리는 시간과 계산 시간을 구분한다. 대기열 제한·취소·시간 제한·대규모 부하·다중 프로세스 캐시 일관성은 후속 검토 사항이다.

## 입력/모델 재사용
입력은 byte 해시가 같은 경우만 같은 원본 스냅샷을 사용하고 서비스가 복사한다. 모델은 기존 manager 키를 그대로 사용하며 파일 해시를 재확인한다. data_id와 model_version은 별도다. 저장39-1 예측 재사용은 명시적으로 reuse_saved_forecast=true를 준 경우만 가능하며 인증5표·마감/출처·현재 모델/기준일을 확인한다. 서버가 예측 결과를 임의로 보존/대체하지 않는다. 농가/상품 필터는 전체 검증된 결과에 적용하며 필터 단위만 학습하거나 다른 사업자의 재고로 부족을 해소하지 않는다.

## 보안 범위
localhost 내부 분석 전용. 임의 파일/모델 경로, SQL, 학습/교체, 거래 생성 API 없음. Pydantic extra=forbid, 예외 경로/스택은 클라이언트에 숨기고 개발자 로그만 기록한다. CORS middleware를 추가하지 않았다. 인증/실제 접근 권한은 미구현이므로 사업자 필터는 보안 경계가 아니다. 향후 서비스 간 접근 보호와 요청 크기/대기열 제한은 별도 설계해야 한다. Oracle은 연결하지 않았다.
''')
    write('fastapi_endpoint_reference_42.md',f'''# 기본 endpoint 참조 — 42단계
최종 팀원용45단계 명세가 아니라 구현/검증용 OpenAPI 안내다.

| Method | 경로 | 기능 |
|---|---|---|
{endpoint_table}

## 요청
분석 POST는 동일 AnalysisRequest이며 body 필수, 모든 옵션 생략 시 {{}}. forecast_base_date ISO YYYY-MM-DD 또는 생략, horizon_days 정수7, business_id/product_id 양의 JSON 정수 또는 생략, detail summary/product/farm(기본 product), scenarios 기존7개 중 중복 없는 목록(기본 BASE), reuse_saved_forecast 엄격 boolean(기본 false). 미지원 필드/임의경로/날짜/기간은 조용히 무시하지 않고 422. 잘못된 소속400, 없는 ID404, 학습 종료일 같음/과거/미확정 미래일409. 날짜를 생략하면 공통 완료일 선택이며 컴퓨터 오늘을 기준일로 사용하지 않는다.

지원 시나리오: BASE, RECEIPT_DELAY_1D, NO_FUTURE_RECEIPTS, OVERDUE_RECEIPTS_NEXT_DAY, OVERDUE_SHIPMENTS_UNSCHEDULED, SUM_INDEPENDENT, SUM_EMPIRICAL_DELIVERY. 선택은 기존 계산 결과의 반환 범위를 정하며 실제 발생확률이 아니다. 계산은 기존7개 시나리오를 그대로 수행한다.

평가는 predictions/actuals/actual_complete_through/actual_confirmed 필수. 각 행 business_id/product_id/origin_date/forecast_date/horizon_day 및 predicted_kg 또는 actual_kg. 농가단위면 farm_id 양쪽 필수, 모델 비교는 predictions.model. 확률은 선택 order_probability. 전체7일 같은 키만 평가하며 수집마감 이후/오늘 이후/미확정 실제값은 거부한다. 호출자 실제값의 진위·확정 여부는 외부 제공자의 보증이며 Oracle 조회 검증은 없다.

## 응답
기존 status/operation/run_id/data_id/model_name/model_version/training_to/forecast_base_date/start/end/unit/policies/warnings/missing/elapsed_seconds/error를 유지하고 api_version/data_version/data_type/response_scope/json_conversion_seconds/api_timing만 추가한다. 신규 모델명/날짜/수량은 하드코딩하지 않았다. V4/SIMULATED 표시는 현재 인증자료 서비스 범위다. 기본 응답에는 농가/전체 LOT를 포함하지 않는다. detail=farm에서 상세 제공. 필터 적용 후 합계와 사업자 위험 집계를 다시 표시한다.
OK/WARNING/PARTIAL은 HTTP200. 부분 발주 최종량 null이며 실제 거래를 생성하지 않는다. 400 업무입력,404 대상없음,409 상태/날짜충돌,422 스키마,503 필수자료/모델불가,500 예상외오류. 오류 code는 유지하되 메시지는 공개용이며 내부 경로/스택은 없다. 예: `{{"status":"INVALID_INPUT","error":{{"code":"REQUEST_SCHEMA_INVALID","message":"요청 필드·자료형·날짜·지원 범위를 확인하세요.","details":{{}}}}}}` (나머지 공통 필드 생략).

수량은 kg이며 표시 반올림하지 않는다. NaN/NaT/Infinity/None은 null. WAPE 실제합0도 null+경고이며 0으로 바꾸지 않는다. 예제 실제 응답 JSON은 이 디렉터리에 검증 산출물로만 저장했고 API가 고정 응답으로 읽지 않는다.

{examples}
''')
    write('fastapi_execution_guide_42.md',f'''# 실행 및 Swagger 사용 방법 — 42단계
{commands}
## 실제 검증 결과
이번 검증 주소 {base}. 기본8000 기존 점유 여부: {summary['port_8000_occupied']}. Codex가 시작한 검증 프로세스만 제어 파일로 정상 종료했고 포트 닫힘도 확인했다. 현재 검증 서버를 실행 중으로 남겨두지 않았다.

{examples}
## 테스트
```powershell
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m unittest discover -s tests/stage42 -v
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 -m unittest discover -s tests/stage41 -v
& 'C:\\Users\\User\\.conda\\envs\\condamin\\python.exe' -B -X utf8 'C:\\PythonStudy\\FeedForecast\\tests\\stage42\\validate_http.py'
```
마지막 명령은 새로운42단계 검증 증빙만 갱신한다. TestClient 시험과 실제 Uvicorn 소켓 HTTP 시험을 구분한다. 외부 공개/43단계 독립 배포 검증은 수행하지 않았다.
''')
    r=full['data'];base_scenario=next(x for x in r['risk']['scenarios'] if x['scenario']=='BASE');noin=next(x for x in r['risk']['scenarios'] if x['scenario']=='NO_FUTURE_RECEIPTS');basepurchase=next(x for x in r['purchase']['summary'] if x['scenario']=='BASE')
    results=f'''| 항목 | 실제 HTTP 응답 |
|---|---:|
| 학습 종료일 / 예측 기준일 | {f['training_to']} / {f['forecast_base_date']} |
| 예측기간 | {f['forecast_start']} ~ {f['forecast_end']} |
| 농가/상품일/상품주간 행 | {f['data']['farm_rows']} / {f['data']['product_daily_rows']} / {f['data']['weekly_rows']} |
| 총 예상 주문량 | {f['data']['total_predicted_kg']:.12f} kg |
| 장부 / 가용 재고 | {r['inventory']['summary']['book_stock_kg']:.2f} / {r['inventory']['summary']['available_stock_kg']:.2f} kg |
| 정상 입고 / 제외 지연 미입고 | {r['inventory']['summary']['normal_scheduled_receipts_kg']:.2f} / {r['inventory']['summary']['overdue_receipts_excluded_kg']:.2f} kg |
| BASE 안전재고 미달 / 부족 | {base_scenario['safety_breach_products']} / {base_scenario['shortage_products']}개 |
| BASE 미충족 / 최초 부족일 | {base_scenario['unmet_at_due_kg']:.12f} kg / {base_scenario['first_shortage_date']} |
| BASE 발주 검토 상품 / 부분량 | {basepurchase['review_products']}개 / {basepurchase['partial_review_kg']:.12f} kg |
| 무입고 부족 / 미충족 | {noin['shortage_products']}개 / {noin['unmet_at_due_kg']:.12f} kg |
| 최종 발주 상태 | PARTIAL, 최종량 null |
'''
    times_table='\n'.join(f"| {x['operation']} | {x['seconds']:.6f} | {x['scope']} |" for x in times)
    validation=f'''기존41단계74개 및 신규42단계{summary['unit_tests']['stage42']}개 unittest 모두 통과. 실제 Uvicorn HTTP 검증 {summary['passed']}/{summary['http_checks']}개 통과. HTTP 검증 개수에는 표별 개별 컬럼의 상태·날짜·숫자 비교가 포함되며 독립 endpoint 수와 다르다. 회귀 표 {len(reg)}개. 보존검사 {summary['preservation']['files']}개 변경0/누락0. 실제 HTTP 검증 중 clf/reg.fit 및 기존 train을 차단했다. 새 결과·그래프·모델 자동 생성은 기존 파일 해시와 신규 산출물 목록으로 확인했다. JSON 예제는 검증 스크립트가 명시 저장했다.'''
    write('fastapi_validation_42.md',f'''# 검증 결과 — 42단계
{validation}

{results}

서버/health/OpenAPI/Swagger HTML/ReDoc HTML/모델/자료/수요/재고/위험/발주/통합/평가/오류/종료를 실제 HTTP로 확인했다. 브라우저에서 Swagger 버튼을 직접 클릭한 시험은 수행하지 않았고 Swagger HTML·OpenAPI와 동일 endpoint의 실제 HTTP 요청을 확인했다. 초기 요청/후속 요청/기존 저장 예측 재사용을 구분해 측정했다. 서로 다른 사업자 두 동시 HTTP 요청의 농가·상품 결과가 섞이지 않음을 확인했다. 대규모 부하 시험은 아니다.

회귀 허용오차 rtol=0/atol=1e-7kg. 원래 CSV float 표현의 미세 차이를 허용하며 수량 표시반올림은 하지 않는다. 날짜/모델/업무상 상태/부분량 제한은 정확 일치. 전체합뿐 아니라 농가/상품/일별/LOT/공급업체별 공통 반환 컬럼을 정렬해 비교했다. 상세 fastapi_regression_comparison_42.csv.
실제 Oracle INSERT/연결, 재학습, Spring/React, 외부공개/43단계 검증은 하지 않았다. 보존 결과 preservation_after_42.json, 단위 로그 stage41_tests_42.txt/stage42_tests_final_42.txt, 실제서버 로그 uvicorn_validation_42.log, 상세 HTTP 체크 fastapi_http_test_results_42.json.
''')
    write('fastapi_report_42.md',f'''# FeedForecast V4 — 42단계 구현 보고서
## 목적과 구현
41단계 AnalysisService를 HTTP Request로 호출하고 JSON Response로 반환하는 로컬 내부 분석 API를 구현했다. 분석 알고리즘/날짜/하이퍼파라미터/0.5/운영 버전은 변경하지 않았다. 기존 package 17파일과 데이터/모델/기존 결과를 그대로 보존했다. 서비스 공개 함수 중 학습은 HTTP에 노출하지 않는다.

## 통신 구조와 파일 역할
| 절대경로 | 역할 |
|---|---|
{modtable}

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
{endpoint_table}

## 입력/응답·날짜·오류
기존 AnalysisResult 필드와 상태를 유지하고 HTTP 전달용 표시/시간만 추가한다. 필터 후 사업자·상품 총계를 표시하고 기본 농가 상세는 제외한다. 부정확한 타입/미지원 필드는422, 대상없음404, 소속오류400, strict 학습일/미래완료일 충돌409, 자료/모델불가503, 예상외500. 오류 메시지는 공개용이고 개발자 로그에 원인을 남긴다. 부분 발주 제한은 HTTP200/PARTIAL이며 최종량 null, 거래를 생성하지 않는다. DataFrame/Timestamp/date/datetime/NumPy 정수·실수·bool/NaN/NaT/Infinity/None을 표준 JSON으로 검증했다. 원 수량을 표시 반올림하지 않는다.

최신 완료일은 기존 date_manager 규칙이며 오늘 날짜를 예측 기준일로 고정하지 않는다. training_from <= training_to < base, 예측은 base+1..7. 과거 기준일에 맞지 않는 현재 모델을 사용하거나 연구 모델을 자동 선택하지 않는다. 평가는 호출자가 제공하는 확정 실제값만 사용하고 미래마감/키불일치/미확정을 거부한다.

## 통합 서비스·데이터·모델·동시성
통합 요청은 데이터 한 스냅샷→예측 한 번→재고→위험→부분 발주→JSON. 기존 서비스의 run_full_analysis로 예측 중복을 방지한다. lifespan은 계산을 실행하지 않고 리소스만 만들며 /health는 가볍다. 데이터/인증/정책파일 해시를 매번 확인하고 바뀐 경우 재인증 로딩, 실패 시 stale 자료 사용 금지. 새 확정자료의 자동동기화는 미구현이며 파일/마감 증빙을 기존 수집정책에 맞춰 별도 준비해야 한다. 현재 API는 인증 V4 스냅샷만 제공한다.
모델 리소스는 41단계 manager로 재사용하고 파일 해시/메타데이터/현재 포인터를 재검증한다. 요청별 mutable 자료를 결과 캐시에 넣지 않는다. 계산은 동기 endpoint/threadpool에서 한 번에 하나씩 수행해 event loop 차단/CPU 과사용을 줄인다. 결과 캐시/Redis/Celery/분산 큐는 없다. 저장39-1 결과 재사용은 명시 옵션과 동일입력/기준일/현재모델 검사 후만 수행한다. 실행 시간과 저장결과 조회를 구분한다.

## 실제 응답과 회귀
{results}
{validation}

## 시간 측정(초)
| 작업 | 초 | 범위 |
|---|---:|---|
{times_table}

최초 수요 요청은54개 모델 로딩을 포함한다. initial_model_resources는 기존 load_pair의 파일해시 확인/역직렬화 총시간이며 metadata 조회/특징/JSON은 별도다. 최초 데이터 준비는 첫 data/status 요청에서 수행했고 시간값을 보존해 표에 제시했다. first_full은 서버 최초 통합 요청이지만 앞선 수요 요청으로 모델과 입력이 이미 준비된 조건이다. subsequent_full은 같은 상세/시나리오 요청의 재계산이며 캐시 결과 조회가 아니다. 실제 전체 HTTP 응답은 네트워크·잠금·입력·계산·JSON 인코딩/검증·읽기를 포함한다. json_conversion은 결과 필터/AnalysisResult.to_dict 범위로 최종 FastAPI/HTTP 인코딩 전체가 아니다. 서버시작시간은 검증용 fit 차단을 설치하기 위한 sklearn import도 포함한다. 기존41단계11.781초는 입력/모델 준비 제외 계산이므로 단순 향상률을 계산하지 않는다.

## 보안/한계/후속 연동
127.0.0.1 한 프로세스 전용. 인증·권한/서비스 간 접근 보호/요청 body 크기 총량 제한/계산 대기열 취소·시간제한/대규모 부하는 구현·검증하지 않았다. 사업자 필터는 실제 권한 검증이 아니다. 모델경로/SQL/CRUD/학습/교체 endpoint 없음, CORS 전체허용 없음. Swagger/ReDoc HTML은 표준 문서 외부 JS 자원을 사용할 수 있어 오프라인 브라우저 자산 로딩까지 검증한 것은 아니다. localhost HTML/OpenAPI와 실제 API HTTP를 확인했다.
향후 Spring Boot는 상태/오류/부분량 계약을 이해해 HTTP client로 연결하고 인증 및 서비스 간 접근 보호를 추가해야 한다. Oracle 연동은 기존 테이블/날짜 규칙·트랜잭션 정책을 지키는 후속 범위이며 이번에 접속하지 않았다. 독립 배포는 기존 분석소스/스키마/모델 리소스 의존성을 포함해43단계에서 검증할 사항이다. 모의 고정 주문주기·상태이력·미래 LOT·미확정MOQ 한계는 그대로다. 학습/저장/활성화 분리와 입력 스냅샷/버전·상태 계약은 ERPModuleV2에도 재사용할 설계 원칙이며 해당 프로젝트를 수정하지 않았다.

## 실행과 산출물
{commands}
전체 신규 파일의 절대경로/용량/SHA256은 fastapi_output_manifest_42.csv. manifest 자체는 자기 해시 순환을 피하기 위해 목록에서 제외한다. 테스트 스크립트 tests/stage42/validate_http.py가 실제 로컬 서버만 시작·정상 종료한다. 42단계까지만 수행했으며43단계 이후는 진행하지 않았다.
''')
    write('fastapi_brief_42.md',f'''# 42단계 요약
- 실제 로컬 Uvicorn 서버/HTTP 정상, 검증 주소 {base}; 검증 후 해당 서버 정상 종료.
- 기본 실행 run_api.py, 기본 localhost8000, Swagger /docs. API10개 GET4/POST6.
- 기존 AnalysisService 재사용, 수요 {f['data']['total_predicted_kg']:.2f}kg, 재고/발주 회귀 {len(reg)}표 일치.
- 실제 모델 재학습 없음. 기존 {summary['preservation']['files']}파일 SHA256 모두 일치.
- 최초 통합 {timing['first_full']:.3f}초, 후속 통합 {timing['subsequent_full']:.3f}초 (모델은 앞선 수요 요청에서 준비, 전체 HTTP 시간).
- unittest{sum(summary['unit_tests'].values())}개 + 실제 HTTP 세부검사 {summary['http_checks']}개 통과. 신규 출력/응답 예제만 stage42에 저장.
- API 호출 기반은 준비됐고 독립배포/부하/인증/Oracle/서비스간 접근보호는 미검증. 43단계는 진행하지 않음.
''')
