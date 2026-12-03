# 기본 endpoint 참조 — 42단계
최종 팀원용45단계 명세가 아니라 구현/검증용 OpenAPI 안내다.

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

## 요청
분석 POST는 동일 AnalysisRequest이며 body 필수, 모든 옵션 생략 시 {}. forecast_base_date ISO YYYY-MM-DD 또는 생략, horizon_days 정수7, business_id/product_id 양의 JSON 정수 또는 생략, detail summary/product/farm(기본 product), scenarios 기존7개 중 중복 없는 목록(기본 BASE), reuse_saved_forecast 엄격 boolean(기본 false). 미지원 필드/임의경로/날짜/기간은 조용히 무시하지 않고 422. 잘못된 소속400, 없는 ID404, 학습 종료일 같음/과거/미확정 미래일409. 날짜를 생략하면 공통 완료일 선택이며 컴퓨터 오늘을 기준일로 사용하지 않는다.

지원 시나리오: BASE, RECEIPT_DELAY_1D, NO_FUTURE_RECEIPTS, OVERDUE_RECEIPTS_NEXT_DAY, OVERDUE_SHIPMENTS_UNSCHEDULED, SUM_INDEPENDENT, SUM_EMPIRICAL_DELIVERY. 선택은 기존 계산 결과의 반환 범위를 정하며 실제 발생확률이 아니다. 계산은 기존7개 시나리오를 그대로 수행한다.

평가는 predictions/actuals/actual_complete_through/actual_confirmed 필수. 각 행 business_id/product_id/origin_date/forecast_date/horizon_day 및 predicted_kg 또는 actual_kg. 농가단위면 farm_id 양쪽 필수, 모델 비교는 predictions.model. 확률은 선택 order_probability. 전체7일 같은 키만 평가하며 수집마감 이후/오늘 이후/미확정 실제값은 거부한다. 호출자 실제값의 진위·확정 여부는 외부 제공자의 보증이며 Oracle 조회 검증은 없다.

## 응답
기존 status/operation/run_id/data_id/model_name/model_version/training_to/forecast_base_date/start/end/unit/policies/warnings/missing/elapsed_seconds/error를 유지하고 api_version/data_version/data_type/response_scope/json_conversion_seconds/api_timing만 추가한다. 신규 모델명/날짜/수량은 하드코딩하지 않았다. V4/SIMULATED 표시는 현재 인증자료 서비스 범위다. 기본 응답에는 농가/전체 LOT를 포함하지 않는다. detail=farm에서 상세 제공. 필터 적용 후 합계와 사업자 위험 집계를 다시 표시한다.
OK/WARNING/PARTIAL은 HTTP200. 부분 발주 최종량 null이며 실제 거래를 생성하지 않는다. 400 업무입력,404 대상없음,409 상태/날짜충돌,422 스키마,503 필수자료/모델불가,500 예상외오류. 오류 code는 유지하되 메시지는 공개용이며 내부 경로/스택은 없다. 예: `{"status":"INVALID_INPUT","error":{"code":"REQUEST_SCHEMA_INVALID","message":"요청 필드·자료형·날짜·지원 범위를 확인하세요.","details":{}}}` (나머지 공통 필드 생략).

수량은 kg이며 표시 반올림하지 않는다. NaN/NaT/Infinity/None은 null. WAPE 실제합0도 null+경고이며 0으로 바꾸지 않는다. 예제 실제 응답 JSON은 이 디렉터리에 검증 산출물로만 저장했고 API가 고정 응답으로 읽지 않는다.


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
