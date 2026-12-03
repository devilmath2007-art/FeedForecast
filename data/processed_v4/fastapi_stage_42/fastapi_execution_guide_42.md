# 실행 및 Swagger 사용 방법 — 42단계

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

## 실제 검증 결과
이번 검증 주소 http://127.0.0.1:8000. 기본8000 기존 점유 여부: False. Codex가 시작한 검증 프로세스만 제어 파일로 정상 종료했고 포트 닫힘도 확인했다. 현재 검증 서버를 실행 중으로 남겨두지 않았다.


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

## 테스트
```powershell
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m unittest discover -s tests/stage42 -v
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 -m unittest discover -s tests/stage41 -v
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 'C:\PythonStudy\FeedForecast\tests\stage42\validate_http.py'
```
마지막 명령은 새로운42단계 검증 증빙만 갱신한다. TestClient 시험과 실제 Uvicorn 소켓 HTTP 시험을 구분한다. 외부 공개/43단계 독립 배포 검증은 수행하지 않았다.
