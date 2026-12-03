# 운영 입력/완료 범위 계약

코어는 farms/products/orders/order_items/farm_daily_consumptions의 pandas DataFrame 사전과 메타데이터를 받는다. CSV/서비스/DB 조회 계층은 데이터를 전달하는 어댑터이며 코어에서 특정 입력 파일 경로를 열지 않는다. 출처·농가/상품 소속·PK/FK/수량·소비 UK를 검사한다.

현재 인증 V4는 5개 입력 파일 해시 및 기존 전체 생성 기간으로 완료 범위를 확인한다. 한 행이라도 바뀐 새로운 입력은 자동 V4 인증을 사용하지 않고 명시적인 coverage JSON을 요구한다. 실제 수집기가 완료 여부를 보장해야 하며 마지막 주문 발생일만으로 complete_through를 만들지 않는다.

예시(날짜는 실제 수집기의 값으로 전달):
```json
{
  "coverage": {
    "orders": {"complete_from": "YYYY-MM-DD", "complete_through": "YYYY-MM-DD", "incomplete_dates": []},
    "consumption": {"complete_from": "YYYY-MM-DD", "complete_through": "YYYY-MM-DD", "incomplete_dates": []}
  },
  "data_policy": {"order_sources": ["SIMULATED"], "consumption_sources": ["SIMULATED"]},
  "evidence": {"kind": "COLLECTOR_CLOSE_MANIFEST", "source": "수집기/배치 식별 정보"}
}
```
각 source 아래 by_business 배열의 business_id별 동일 날짜 필드를 둘 수 있고, by_farm_product 배열은 farm_id/product_id별 범위를 덮어쓴다. 실제 출처 ACTUAL/REPORTED로 바꾸려면 모델의 source policy와도 호환/검토되어야 한다. 출처를 조용히 혼합하지 않는다.

일별 무주문은 인증된 전체 수집 범위에서만 0으로 채운다. 소비 결측은 0으로 대체하지 않는다. 내부 결측이 있으면 처음 빠진 날짜 이전까지만 연속 확보를 인정하는 보수적 정책이다. 누락을 해결하지 않은 채 이후 자료가 있다고 최신일을 확정하지 않는다. 모든 조합의 공통 완료일을 쓰며 최소 30일 이력, 학습에는 추가 7일 정답이 필요하다.

동일 날짜의 다른 주문 ID는 한 농가/상품/일 사건으로 합산한다. 중복 PK/소비 UK는 오류다. 미래 날짜의 미완료/인증 범위 밖 자료는 특징과 학습에 넣지 않는다. 요청 as-of는 공통 완료 범위 안에 있어야 하고 model.training_to보다 앞서면 사용을 거부한다.

신규 사업자/상품은 대응 모델이 없으면 MODEL_RETRAIN_REQUIRED다. 임의로 다른 ID의 모델을 대용하지 않는다. 신규 농가는 사업자/상품 공통 모델의 입력 이력/완료 범위를 충족해야 하고 학습 분포와 다를 수 있어 운영 품질 확인이 필요하다.

모델 저장 구조: data/operational_models_v4/<version>/metadata.json, business-product별 classifier/regressor와 SHA. latest.json은 완료 버전만 가리킨다. 이전 버전은 덮어쓰지 않는다. 예측 구조: data/processed_v4/future_demand_runs_v4/<version>/<base>/<run_id>/, latest 뷰는 별도 복사본이다.
