# 현재 Python 입력/반환 계약 조사 — 44단계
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

| 모듈 | 실제 입력과 책임 | 반환/제한 |
|---|---|---|
| data_loader | load_csv:인증22CSV+증빙, from_frames:표이름→DF/records+metadata; 복사·타입변환 | InputData, SQL/HTTP수신모듈없음 |
| data_validation | 수요5표의MINIMUM, 재고는22표전체헤더; 정수/상태/PK/FK/NN/일부수량 | 정규화dict; 설계전체제약대체아님 |
| date_manager | coverage/모든농가상품연속소비/명시as_of | 공통최신완료일/엄격학습일/7일 |
| model_manager | version/latest, metadata,해시,사업자상품키 | 54리소스;연구모델거부;자동학습없음 |
| demand_forecast | InputData+Settings+manager | farm/product/weekly DataFrame |
| inventory_projection |22표+같은입력·기준일·모델예측+재고마감 | LOT/가용/예정/미출고/7시나리오 |
| inventory_risk |projection Python객체의private runtime |상품/사업자/시나리오위험 |
| purchase_recommendation |risk Python객체 |후보/부분량/효과;실제발주없음 |
| model_evaluation |예측DF+확정실제DF+마감 |MAE/RMSE/Bias/WAPE/주간;무실제평가거부 |
| analysis_service |None→CSV, InputData,표이름→DF/records | AnalysisResult/공통오류 |
| contracts |run_id 문자열UUID/data_id/model/training_to/base/data/policies |to_dict JSON;private runtime제외;training_from헤더없음 |

최소수요컬럼은input mapping의required_for_demand다. 각테이블의전체컬럼/관측dtype/NN/PK/FK는같은CSV에서확인한다. 재고는함수들이전체정식헤더를검사하므로논리미사용테이블을생략하면현재는실패한다. `analyze_inventory_risk`/`recommend_purchase`는직전Python객체의_runtime이필요해JSON만으로직접복원하는API는없다. API가요청마다내부서비스체인을구성한다. 평가실제값은일반재고소비량이아니고동일사업자·상품·origin/date/horizon키의확정주문타깃이다.
현재forecast AnalysisResult에는training_from이없어외부저장매핑에는trusted model metadata가추가로필요하다. timestamp실행구간도DB에자동저장되지않는다. 기존elapsed_seconds표시문제는47단계보류이며시작/완료시각을그값에서만역산하지않는다.
