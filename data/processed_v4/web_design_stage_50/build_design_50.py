"""저장 목록·소스 AST만 사용하는 설계 문서 작성 도구. 분석 모듈은 import하지 않는다."""
from pathlib import Path
import ast,csv,fnmatch,hashlib,json
from collections import Counter
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
P='data/processed_v4/';V='data/oracle_v4/';A='analysis_v4/'
def readcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def rows(name,data):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def write(name,text):(OUT/name).write_text(text.strip()+'\n',encoding='utf-8')
ASSETS=readcsv(OUT/'source_asset_inventory_50.csv')
PATHS={r['relative_path'].replace('\\','/'):r for r in ASSETS}
OAS=json.loads((ROOT/(P+'api_documentation_stage_45/openapi_45.json')).read_text(encoding='utf-8'))
MENUS=['종합 대시보드','데이터 현황 및 V2·V3·V4 구축 과정','일별·월별·연도별 기초 통계','평균·분산·표준편차·변동계수','상관관계 및 이동평균','농가별 사육 두수·성장 단계·주문 주기·소비량·회귀','다음 날 및 7일 수요 예측','16개 모델 전체 비교','설명변수 중요도','백테스트 및 워크포워드 검증','부트스트랩 검증','학습 날짜 규칙 검증','월별 모델 안정성 및 재학습 효과','농가 재고 추정 연구 및 한계','현재 재고 및 예상 재고','재고 위험','권장 발주 및 공급업체','시나리오 비교','분석 결과 이력','전체 용어 사전','시스템 정보']
CAT=[];MISSING=[]
def resolve(patterns):
    result=[]
    for pattern in patterns:
        matches=sorted(k for k in PATHS if fnmatch.fnmatchcase(k,pattern))
        if not matches:MISSING.append(pattern)
        result+=matches
    return sorted(set(result))
def add(menu,title,patterns,graphs,code,api,execution,approval,gap,terms,accept):
    # 작성용 약칭은 산출물 저장 전에 실제 프로젝트 상대경로로 확장한다.
    expand=lambda s:s.replace('~/ ',P).replace('~/',P).replace('@/',A)
    results=resolve([expand(s) for s in patterns]);images=resolve([expand(s) for s in graphs]);code=[expand(s) for s in code]
    for item in code:
        path,_,symbol=item.partition('::');file=ROOT/path;assert file.is_file(),item
        if symbol:
            tree=ast.parse(file.read_text(encoding='utf-8-sig'));assert symbol in {n.name for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.ClassDef))},item
    for method,path in api:assert method.lower() in OAS['paths'].get(path,{}),(method,path)
    CAT.append(dict(item_id=f'A{len(CAT)+1:03}',menu_id=f'M{menu:02}',menu_name=MENUS[menu-1],analysis_item=title,saved_results='; '.join(results),saved_result_count=len(results),saved_graphs='; '.join(images),saved_graph_count=len(images),reuse_code_or_function='; '.join(code),existing_API='; '.join(m+' '+u for m,u in api),saved_view_readiness='기존 자료 있음 / 웹 조회 연결 미구현' if results or images else '전용 저장 자료 없음',new_analysis_without_training=execution,training_approval=approval,missing_or_additional_connection=gap,term_ids='; '.join(terms),acceptance_criteria=accept,implementation_status='미구현(설계만 완료)',implemented_verified='아니오',verification='파일 존재·CSV 헤더·소스 AST·기존 OpenAPI 대조. 분석/렌더링 미실행'))
def get(path):return [('GET',path)]
def post(path):return [('POST',path)]

def catalog():
    add(1,'전체 요약·위험·제한',[V+'reports/table_summary.csv','~/date_rule_39_1/latest_forecast_39_1.json','~/inventory_stage_40/inventory_projection_summary_v4.csv','~/model_selection_decision_v4.json'],['~/date_rule_39_1/figures/39_1_01_total.png','~/inventory_stage_40/figures/40_01_business_current.png'],['feedforecast/analysis_service.py::run_full_analysis'],post('/api/v1/analysis/run'),'명시 선택 시 현재 모델로 통합 분석 가능','불필요','저장 요약 조회와 카드 조합 연결 필요. 페이지 진입 시 POST 금지',['data-as-of','simulated','partial'],'기준일·출처·경고와 원자료 링크 표시')
    add(2,'데이터 현황·품질·빈 테이블',[V+'reports/table_summary.csv',V+'reports/validation_report.md',V+'reports/validation_summary.json'],[],['feedforecast/data_loader.py::load_csv','feedforecast/data_validation.py::validate'],get('/api/v1/data/status'),'기존 검증 함수는 무학습; 현재 검증 버튼은 별도 연결','불필요','저장 검증과 현재 재검증을 구분. 빈 표를 임의 보충하지 않음',['PK','FK','NULL'],'상품/농가 수를 고정하지 않고 현재 상태 자료에서 표시')
    add(2,'V2→V3→V4 구축·상품·수량 대응',['data/README.txt','data/oracle_v3/README.md',V+'README_KR.txt',V+'reports/product_id_mapping.csv',V+'reports/v3_v4_comparison.csv',V+'reports/stage_coefficient_comparison.csv',V+'reports/purchase_multiple_comparison.csv'],[],[],[],'문서/대응표 조회만; 데이터 재구축 제외','재구축은 별도 승인','버전별 상품·날짜·배분·공급업체 정책 안내 연결',['allocation','feeding-stage','package-weight'],'V2 3종→V4 단계별9종/사업자의 대응과 kg 보존 표시')
    add(3,'일별 수요·확정 주문',['~/daily_demand_v4.csv','~/logs/04_daily_demand_analysis.txt'],[],['@/04_daily_demand_analysis.py'],[],'무학습 집계 가능; top-level 계산을 안전한 함수로 연결해야 함','불필요','조회 reader/상세 시계열 필요',['confirmed-order','kg','zero-demand'],'확정 주문 출처와 일별 누락/0 구분')
    add(3,'월별·연도별 수요',['~/daily_demand_v4.csv'],[],['@/04_daily_demand_analysis.py'],[],'원 일별 자료로 무학습 집계 가능; 집계 함수는 추가 필요','불필요','전용 월별/연도별 수요 CSV·그래프 미확인. 월별 두수 표와 혼동 금지',['aggregation','calendar-year'],'월/연 합이 일별 합과 일치하며 부분월·부분연도 표시')
    add(4,'평균·표준편차·CV·분산',['~/logs/05_demand_statistics.txt','~/daily_demand_v4.csv'],[],['@/05_demand_statistics.py'],[],'기술통계는 무학습 가능; 함수 추출과 표 저장 연결 필요','불필요','평균/std/CV는 로그에 존재. 분산은 기존05 출력에 없음',['mean','variance','std','CV'],'ddof=1 명시. 평균0 CV는 NULL; 반올림 로그의 std로 분산 재구성 금지')
    add(5,'상관관계·이동평균',['~/logs/07_order_interval_quantity.txt','~/logs/10_order_consumption_analysis.txt','~/logs/12_demand_time_series.txt','~/daily_demand_v4.csv'],['~/figures/07_*.png','~/figures/12_*.png'],['@/07_order_interval_quantity.py','@/10_order_consumption_analysis.py','@/12_demand_time_series.py'],[],'무학습 통계 가능; import 시 자동 실행 방지 필요','불필요','미반올림 표/선택 조건 매개변수화 필요',['correlation','MA7','MA30','causality'],'정적 PNG의 조건을 표시하고 필터로 이미지 내용이 바뀐 척하지 않음')
    add(6,'농가 주문량·주기·분포',['~/logs/06_farm_order_analysis.txt','~/logs/07_order_interval_quantity.txt','~/farm_cycle_statistics_v4.csv','~/farm_cycle_report_v4.md'],['~/figures/16_farm_cycle_01_interval_distribution.png'],['@/06_farm_order_analysis.py','@/16_farm_cycle_forecast.py::origin_forecast'],[],'무학습 주기 통계 가능; 연구 함수 wrapper 필요','불필요','원점별 통계는 대용량; 원점·농가·상품 필터와 페이지 조회 필요',['cycle','median','std','rounding'],'같은 날짜 복수 주문을 일별 사건 하나로 합산하고 미래 정보 제외')
    add(6,'사육 두수·성장 단계·날짜 대응',['data/original/farm_monthly_herd.csv','data/original/stage_profiles.csv','~/logs/08_farm_herd_analysis.txt','~/extended_herd_availability_v4.csv'],['~/figures/08_*.png'],['@/08_farm_herd_analysis.py','@/16_1_extended_rf_forecast.py::load_data'],[],'조회/집계 가능; 기존 날짜·농가코드 대응 재사용','불필요','원본 기간과1421일 이동/V4 원점을 구분. 직전 완료 월 이용 시점 표시',['herd','feeding-stage','as-of','leakage'],'농가 원코드/V4 ID와 관측월/이용가능일을 구분')
    add(6,'주문·소비·사육 두수 회귀',['~/logs/09_herd_order_relationship.txt','~/logs/10_order_consumption_analysis.txt','~/farm_herd_coefficients_v4.csv','~/farm_herd_coefficient_training_audit_v4.csv'],['~/figures/09_*.png','~/figures/10_*.png'],['@/09_herd_order_relationship.py','@/16_2_farm_herd_forecast.py::coefficient_design'],[],'저장 회귀 결과 조회. 계수 재적합은 일반 재분석에서 제외','회귀 재적합도 별도 승인','09 스크립트에 fit 존재. 전체 기간 서술 회귀와 학습구간 전용 예측계수 구분',['regression','R2','coefficient','causality'],'전체 기간 설명용 회귀계수를 평가 기간 예측에 사용 금지')
    add(6,'주문 패턴·요일·소비량',['~/logs/11_order_pattern_analysis.txt','~/logs/10_order_consumption_analysis.txt'],['~/figures/11_*.png'],['@/11_order_pattern_analysis.py'],[],'무학습 집계 가능; 함수 추출 필요','불필요','로그에만 있는 표의 구조화 연결 필요',['weekday','consumption','order-cycle'],'단계별 상품이 동일 주문일을 공유하는 모의 데이터 특성 표시')
    add(7,'운영 다음 날·7일 예측',['~/date_rule_39_1/latest_forecast_39_1.json','~/date_rule_39_1/runs/*/*/*/future_*_demand_forecast_39_1.csv'],['~/date_rule_39_1/figures/39_1_01_total.png','~/date_rule_39_1/figures/39_1_02_business.png'],['feedforecast/analysis_service.py::forecast_demand','feedforecast/data_loader.py::load_saved_forecast'],post('/api/v1/forecast/demand'),'현재 모델로 가능; horizon_days=7 유지, h=1을 다음 날로 표시','불필요','저장 결과 조회/웹 명시 저장 연결 필요. 요청 모델 버전 선택 미지원',['forecast-base','horizon','hard','probability'],'기준일+1과 달력 내일 구분. 미래 실제값이 없으면 비교선 없음')
    add(7,'이동평균·Farm Cycle 연구 예측',['~/ma_forecast_metrics_v4.csv','~/ma_forecast_results_v4.csv','~/farm_cycle_forecast_metrics_v4.csv','~/farm_cycle_forecast_results_v4.csv'],['~/figures/14_*.png','~/figures/16_farm_cycle_0[234]*.png'],['@/14_moving_average_forecast.py','@/16_farm_cycle_forecast.py::origin_forecast'],[],'MA·Cycle A/B는 무학습 가능하나 연구 실행기를 직접 호출하면 안 됨','학습은 불필요; 정책 변경은 별도 검토','현재 운영 API의 선택 모델이 아님. 저장 평가 조회가 기본',['MA7','MA14','MA30','cycle-A','cycle-B'],'평가 원점의 연구 결과와 신규 운영 예측을 구분')
    add(8,'16개 모델 전체·사업자·상품·단계 비교',['~/model_comparison_summary_v4.csv','~/model_comparison_by_*.csv','~/model_comparison_product_top3_v4.csv','~/model_selection_report_v4.md','~/model_comparison_input_validation_v4.csv','~/rf_forecast_results_v4.csv','~/extended_rf_forecast_results_v4.csv','~/farm_herd_forecast_results_v4.csv','~/two_stage_rf_forecast_results_v4.csv','~/hybrid_forecast_results_v4.csv','~/farm_stock_depletion_forecast_results_v4.csv'],['~/figures/17_*.png'],['@/17_model_comparison.py::comparison_tables','@/17_model_comparison.py::sum_first'],[],'기존 예측에서 지표 재집계는 무학습; 함수 격리/입력 연결 필요','새 학습/튜닝은 별도 승인','현재 운영 API에서16모델 선택 불가. 기존 레이블 그대로 사용',['MAE','RMSE','WAPE','Bias','macro','micro'],'하위/악화 모델을 숨기지 않고16모델 모두 표시')
    add(8,'RF-0/A/B/C·두수 정보 절제 비교',['~/extended_rf_model_comparison_v4.csv','~/extended_forecast_ablation_v4.csv','~/extended_forecast_validation_v4.md','~/farm_herd_model_comparison_v4.csv'],[],['@/16_1_extended_rf_forecast.py::main','@/16_2_farm_herd_forecast.py::main'],[],'저장 지표 조회 가능; main 재실행은 학습 포함','필요','모델·특징 연결 없이 RF-C를 운영 API에서 실행 가능하다고 표현 금지',['ablation','RF-0','RF-A','RF-B','RF-C','cycle-C'],'두수 추가의 악화 결과와 탐색적 평가 한계도 표시')
    add(8,'2단계 RF·Hybrid 연구',['~/additional_models_comparison_v4.csv','~/additional_models_report_v4.md','~/two_stage_rf_classification_metrics_v4.csv','~/hybrid_error_diagnostics_v4.csv'],['~/figures/16_3_*.png','~/figures/16_4_*.png','~/figures/16_5_additional*.png'],['@/16_3_two_stage_rf_forecast.py::main','@/16_4_hybrid_forecast.py::main'],[],'저장 결과 조회 가능; 일반 신규 실행 대상 아님','재학습은 필요','HARD/EXPECTED 모델 공유·Hybrid 잔차와 원설정 안내',['hard','expected','hybrid','classification','residual'],'반복 탐색 평가를 독립 최종 검증으로 표현 금지')
    add(9,'변수 중요도·분류/회귀 차이',['~/rf_feature_importance_v4.csv','~/extended_rf_feature_importance_v4.csv','~/extended_rf_importance_summary_v4.csv','~/two_stage_rf_feature_importance_v4.csv','~/hybrid_feature_importance_v4.csv','~/model_stability_40_4/model_stability_importance_summary_40_4.csv'],['~/figures/15_*.png','~/model_stability_40_4/figures/*importance*.png'],['@/15_random_forest_forecast.py'],[],'기존 중요도 CSV 조회를 우선','다시 학습해 중요도를 만들면 필요','중요도 전용 API 없음; 모델·분류/수량·학습창 필터 필요',['importance','collinearity','causality'],'중요도를 인과효과로 해석 금지; 두수 변수 중복 정보 표시')
    add(10,'과거 백테스트·학습/평가 분리',['~/logs/13_train_test_split.txt','~/replay_validation_v4.csv','~/model_comparison_input_validation_v4.csv','~/model_comparison_by_horizon_v4.csv'],[],['@/17_model_comparison.py::load_and_validate','feedforecast/analysis_service.py::evaluate_forecast'],post('/api/v1/evaluation/forecast'),'확정 과거 예측/실제값 지표 계산 가능; 미래 실적 임의 생성 금지','지표 계산에는 불필요','실제 확정·마감·동일 키7일 전체 요청 필요. CSV 필터 입력 연결 필요',['backtest','origin','train-test','leakage'],'고정 학습 평가와 월별 재학습 비교를 구분')
    add(10,'워크포워드·확장 학습창',['~/model_stability_40_4/monthly_model_registry_40_4.csv','~/model_stability_40_4/preregistered_plan_40_4.json','~/model_stability_40_4/model_stability_monthly_metrics_40_4.csv'],['~/model_stability_40_4/figures/40_4_01_expanding_windows.png'],['@/model_stability_core_40_4.py::train_months','@/model_stability_core_40_4.py::batch_predict'],[],'기존 월별 비교 조회 가능; 재학습을 포함한 재실행 제외','필요','고정 모델의 순차 평가와 월별 재학습을 구분',['walk-forward','expanding-window','retraining'],'cutoff<origin·겹친 예측창·생성 목적 표시')
    add(11,'부트스트랩·신뢰구간',['~/additional_models_paired_block_bootstrap_v4.csv','~/model_comparison_bootstrap_v4.csv','~/model_stability_40_4/model_stability_bootstrap_40_4.csv'],['~/figures/17_13_bootstrap_ci.png','~/model_stability_40_4/figures/40_4_15_bootstrap.png'],['@/17_model_comparison.py::bootstrap','@/model_stability_stats_40_4.py::bootstrap'],[],'기존 예측의 통계 재표본은 무학습 가능; 별도 명시 실행 wrapper 필요','학습은 불필요; 검증 설정 변경은 별도 검토','기존 7일 블록/1000회/seed42를 속도 이유로 축소하지 않음',['bootstrap','CI','paired','block','seed'],'차이 방향·0포함·탐색적 구간·반복 비교 한계 표시')
    add(12,'날짜 규칙·수정 전후 비교',['~/date_rule_39_1/date_rule_revision_report_39_1.md','~/date_rule_39_1/existing_evaluation_date_audit_39_1.json','~/date_rule_39_1/future_demand_before_after_39_1.csv','~/date_rule_39_1/historical_metric_changes_39_1.csv','~/date_rule_39_1/historical_paired_metrics_39_1.csv'],['~/date_rule_39_1/figures/39_1_0[345678]*.png'],['feedforecast/date_manager.py::validate_model_dates'],[],'현재 입력 날짜 검증은 무학습; 과거 수정 실험 재학습 제외','모델 재구축 시 필요','39단계 equal-date 결과를 현재 운영과 구분',['training-to','forecast-base','strict-date'],'training_from<=training_to<forecast_base_date와 base+1..7 유지')
    add(12,'기존39단계 예측·현재39-1과의 차이',['~/future_demand_forecast_report_v4.md','~/future_demand_run_metadata_v4.json','~/future_product_demand_forecast_v4.csv','~/future_farm_demand_forecast_v4.csv','~/future_weekly_demand_forecast_v4.csv'],['~/figures/18_*.png'],['@/operational_forecast_v4.py::predict'],[],'과거 결과 조회만. 현재 API의 활성 모델과 다른 이력','기존 모델 재학습 금지','원래39단계 training_to=base 이력에 날짜 규칙 경고 표시. 현재 API가 재현 실행한다고 주장하지 않음',['training-to','forecast-base','version'],'구39 결과를 최신 운영 결과로 표시하거나 덮어쓰지 않음')
    add(13,'월별 안정성·재학습 효과·악화 사례',['~/model_stability_40_4/model_stability_report_40_4.md','~/model_stability_40_4/model_stability_monthly_metrics_40_4.csv','~/model_stability_40_4/model_stability_monthly_changes_40_4.csv','~/model_stability_40_4/model_stability_largest_improvements_40_4.csv','~/model_stability_40_4/model_stability_largest_deteriorations_40_4.csv','~/model_stability_40_4/model_stability_classification_metrics_40_4.csv','~/model_stability_40_4/model_stability_conditional_regression_40_4.csv'],['~/model_stability_40_4/figures/*.png'],['@/model_stability_stats_40_4.py::metrics_tables','@/model_stability_stats_40_4.py::class_and_quantity'],[],'기존 결과 조회·지표 재집계 가능; 월별 재학습 제외','재학습은 필요','9월 RMSE·주간MAE 악화도 표시. 운영 모델 자동교체 금지',['stability','drift','retraining','Brier','conditional'],'A/B 학습창과 분류/양수회귀/일별/주간 지표 분리')
    add(14,'농가 상대 재고·자료 한계',['~/farm_stock_depletion_report_v4.md','~/farm_stock_depletion_data_availability_v4.csv','~/farm_stock_depletion_analysis_v4.csv','~/farm_stock_depletion_statistics_v4.csv','~/farm_stock_depletion_delivery_delays_v4.csv'],['~/figures/16_5_relative_stock_orders.png'],['@/16_5_farm_stock_depletion_analysis.py::stock_prediction'],[],'저장 상대 변화 조회. 재계산도 연구 입력 연결 필요','기준점 재추정/정책 변경 별도 검토','초기 절대재고·농가 보고 잔량 미확보. 창고 재고와 구분',['relative-stock','initial-stock','proxy','assumption'],'농가 절대 잔량·소진일을 확정 표시 금지')
    add(14,'재고 대용 모델·민감도·낮은 성능',['~/farm_stock_depletion_forecast_metrics_v4.csv','~/farm_stock_depletion_sensitivity_metrics_v4.csv','~/farm_stock_depletion_forecast_results_v4.csv'],['~/figures/16_5_threshold_sensitivity.png'],['@/16_5_farm_stock_depletion_analysis.py::stock_prediction'],[],'저장 결과 조회; 기준점·향후 수령0 가정 명시','새 기준점/학습 변경은 별도 승인','운영 재고 API를 농가 잔량 API로 재해석 금지',['proxy','sensitivity','relative-stock'],'불리한 성능과 식별 불가능성도 표시')
    add(15,'현재 LOT·가용·제외 재고',['~/inventory_stage_40/inventory_lot_balance_v4.csv','~/inventory_stage_40/inventory_available_stock_v4.csv','~/inventory_stage_40/inventory_expected_receipts_v4.csv','~/inventory_stage_40/inventory_pending_shipments_v4.csv'],['~/inventory_stage_40/figures/40_0[128]*.png'],['feedforecast/inventory_projection.py::compute'],post('/api/v1/inventory/projection'),'무학습 가능; LOT 표는 detail=farm 필요','불필요','저장 결과 reader 필요. 현재 재고는 자료 기준일 시점 의미',['LOT','available-stock','expiry','FEFO'],'장부/가용/만료/품질/공급제한/미출고 구분')
    add(15,'7일 예상 재고·입출고',['~/inventory_stage_40/inventory_all_scenario_projection_v4.csv','~/inventory_stage_40/inventory_projection_report_v4.md'],['~/inventory_stage_40/figures/40_0[3456]*.png'],['feedforecast/analysis_service.py::project_inventory'],post('/api/v1/inventory/projection'),'현재 모델/검증된 저장 예측으로 가능','불필요','모델·기준일·입력 identity 일치 전제',['projection','backlog','receipts','BASE'],'기준일+1..7과 자료 마감/FEFO 가정 표시')
    add(16,'안전재고·미충족·부족일',['~/inventory_stage_40/inventory_risk_by_product_v4.csv','~/inventory_stage_40/inventory_risk_by_business_v4.csv','~/inventory_stage_40/inventory_risk_report_v4.md'],['~/inventory_stage_40/figures/40_07_shortage_heatmap.png'],['feedforecast/analysis_service.py::analyze_inventory_risk'],post('/api/v1/inventory/risk'),'무학습 가능','불필요','summary/product/farm 상세와 필터 연결',['safety-stock','unmet-demand','shortage','risk'],'안전재고 미달과 실제 수요 미충족 분리')
    add(17,'부분 권장 발주·공급업체·시점',['~/inventory_stage_40/purchase_recommendation_v4.csv','~/inventory_stage_40/purchase_supplier_candidates_v4.csv','~/inventory_stage_40/purchase_recommendation_report_v4.md',V+'suppliers.csv',V+'supplier_products.csv'],['~/inventory_stage_40/figures/40_10_recommendation.png','~/inventory_stage_40/figures/40_12_order_timing.png'],['feedforecast/analysis_service.py::recommend_purchase'],post('/api/v1/purchase/recommendation'),'부분 검토량 계산 가능; 실제 발주 생성 아님','불필요; 업무 정책은 팀 협의','MOQ·검토주기·발주배수 미확정. 최종량 NULL 유지',['MOQ','lead-time','order-multiple','partial'],'검토량/최종 미확정/실제 PO 분리. 거래 확정 버튼 제외')
    add(17,'권장량 반영 효과',['~/inventory_stage_40/purchase_recommendation_projection_v4.csv','~/inventory_stage_40/purchase_recommendation_effect_v4.csv'],['~/inventory_stage_40/figures/40_11_recommendation_effect.png'],['feedforecast/purchase_recommendation.py::compute'],post('/api/v1/purchase/recommendation'),'detail=farm 효과표 조회·재계산 가능','불필요','가상 권장량을 실제 발주·입고로 저장 금지',['counterfactual','assumption','partial'],'권장 전/후 가정이며 실제 업무 개선 확정으로 표현 금지')
    add(18,'7개 입고·수요·재고 시나리오',['~/inventory_stage_40/inventory_scenario_comparison_v4.csv','~/inventory_stage_40/inventory_all_scenario_projection_v4.csv'],['~/inventory_stage_40/figures/40_09_scenarios.png'],['feedforecast/analysis_service.py::run_full_analysis'],post('/api/v1/analysis/run'),'기존 scenarios 선택으로 무학습 가능','불필요','명칭·가정·선택 범위 안내. 발생확률과 구분',['scenario','BASE','MAX','SUM','delay'],'7개 실제 코드값 유지. 임의 시나리오·알고리즘 추가 금지')
    add(19,'분석 이력·버전·저장 결과',['~/date_rule_39_1/latest_forecast_39_1.json','~/date_rule_39_1/runs/*/*/*/execution_39_1.json','~/inventory_stage_40/latest_run_v4.json','~/future_demand_runs_v4/*/*/*/*.csv','~/future_demand_runs_v4/*/*/*/*.json','~/inventory_stage_40/runs/*/*/*/*.csv','~/inventory_stage_40/runs/*/*/*/*.json'],['~/future_demand_runs_v4/*/*/*/figures/*.png','~/inventory_stage_40/runs/*/*/*/figures/*.png'],['feedforecast/data_loader.py::load_saved_forecast','feedforecast/outputs.py::export_result','feedforecast/saved_forecast.py::load_portable'],[],'저장 이력 조회 가능; 웹 registry/명시 저장 연결 필요','불필요','HTTP 이력 목록/reader 없음. 임의 파일 경로를 받지 않는 allowlist 필요',['run-id','version','provenance','fingerprint'],'latest와 원본 이력 보존. 오래된39 모델·부분/실패 상태 구분')
    add(20,'공통 용어 사전·도움말',['~/model_selection_report_v4.md','~/model_stability_40_4/model_stability_report_40_4.md','~/api_documentation_stage_45/api_integration_guide_45.md'],[],[],[],'설명 조회만; 분석 실행 없음','불필요','단일 용어 저장소·hover/focus/touch·화면 하단·전체 검색 신규 연결',['glossary','definition','formula','example'],'영어·단어 뜻·한국어·정의·수식·계산예시·실사용·해석·한계·출처 단일 관리')
    add(21,'서버·자료·모델·환경',['~/final_validation_stage_46_47/final_validation_report_46_47.md','~/final_validation_stage_46_47/execution_contract_addendum_46_47.md','~/standalone_stage_43/standalone_requirements_43.txt','~/api_documentation_stage_45/openapi_45.json'],[],['feedforecast/model_manager.py::info'],get('/health')+get('/api/v1/status')+get('/api/v1/data/status')+get('/api/v1/models/current'),'현재 GET으로 상태 조회 가능; 자동 분석 금지','불필요','오프라인 웹 자원은 아직 없음. Swagger CDN을 오프라인 보증으로 간주 금지',['version','elapsed','offline','data-policy'],'서버 건강200과 실제 분석 준비 상태 및 환경 검증 범위 구분')
    assert not MISSING,MISSING
    assert len({r['menu_id'] for r in CAT})==21
    rows('web_analysis_catalog_50.csv',CAT)

def size_audit():
    data=[]
    for r in readcsv(OUT/'folder_sizes_50.csv'):
        path=(r['scope']+'/'+r['folder']).replace('\\','/')
        if r['folder']=='TOTAL':path=r['scope'].replace('\\','/')
        if r['folder']=='web_design_stage_50':continue
        data.append(dict(record_type='scope_total' if r['folder']=='TOTAL' else 'directory_or_direct_files',path=path,files=r['files'],bytes=r['bytes'],MiB=f"{int(r['bytes'])/2**20:.3f}",GiB=f"{int(r['bytes'])/2**30:.6f}",measurement='중지 전 동일 작업의 파일 stat 재사용. 조사 시작 시점, 신규50 산출물 제외',content_read='아니오',note='TOTAL과 하위 폴더는 중첩이므로 합산하지 않음'))
    for r in readcsv(OUT/'largest_files_50.csv'):
        data.append(dict(record_type='large_file',path=r['relative_path'].replace('\\','/'),files=1,bytes=r['bytes'],MiB=r['MiB'],GiB=f"{int(r['bytes'])/2**30:.6f}",measurement='파일 stat',content_read='CSV는 헤더만; 그 외 본문 미열람',note='삭제/이동/재압축하지 않음. 모델·npy는 웹 노출 대상 아님'))
    rows('web_data_size_audit_50.csv',data)

def document():
    results=sorted({p for r in CAT for p in r['saved_results'].split('; ') if p});graphs=sorted({p for r in CAT for p in r['saved_graphs'].split('; ') if p})
    counts=Counter(Path(p).suffix for p in results)
    processed_csv=sum(s.startswith(P) and s.endswith('.csv') for s in results)
    history_graphs=sum('/runs/' in s or '/future_demand_runs_v4/' in s for s in graphs)
    summary=dict(menus=21,checklist_items=len(CAT),unique_connected_source_files=len(results),source_types=dict(counts),processed_v4_CSV_files=processed_csv,unique_connected_graphs=len(graphs),canonical_graphs=len(graphs)-history_graphs,archived_graphs=history_graphs,all_existing_png_in_data=sum(r['suffix']=='.png' for r in ASSETS),analysis_executed=False,web_implemented=False)
    write('catalog_build_summary_50.json',json.dumps(summary,ensure_ascii=False,indent=2))
    menu_table='\n'.join('| M%02d | %s | %s |'%(i+1,m,' / '.join(r['analysis_item'] for r in CAT if r['menu_id']==f'M{i+1:02}')) for i,m in enumerate(MENUS))
    endpoint_table='\n'.join('| '+method.upper()+' | `'+path+'` |' for path,methods in OAS['paths'].items() for method in methods if method in ['get','post'])
    metric_rows=readcsv(ROOT/(P+'model_comparison_summary_v4.csv'))
    labels=[r['model'] for r in metric_rows if r['scope']=='product_macro_mean'];assert len(labels)==16 and len(set(labels))==16
    models=', '.join(labels)
    sizes=readcsv(OUT/'folder_sizes_50.csv');dt=next(r for r in sizes if r['scope']=='data' and r['folder']=='TOTAL');pt=next(r for r in sizes if r['scope'].replace('\\','/')=='data/processed_v4' and r['folder']=='TOTAL')
    text=f'''# FeedForecast — 50단계 웹 화면 설계 및 기존 자료 연결 준비

## 범위와 조사 결과

현재 FastAPI와 Python 운영 서비스를 재사용하는 독립 로컬 웹의 **설계안**이다. 실제 HTML/JS/CSS 화면·신규 API·저장 reader·작업 관리자는 구현하지 않았다. 분석 재실행, 모델 재학습, Oracle 연결, 데이터 삭제·이동,51단계 작업은 수행하지 않았다. 중지 전 같은 작업에서 만든 목록·CSV 헤더·용량 조사를 재사용했다. AGENTS.md의 기존1~7절을 보존하고 웹 공통 규칙만 보완했다.

21개 메뉴를 {len(CAT)}개 분석 체크리스트 항목으로 나눴다. 연결 확인된 기존 결과·입력·설명 자료는 중복 제거 **{len(results)}개**({', '.join(k+' '+str(v)+'개' for k,v in sorted(counts.items()))})다. 이 중 processed_v4의 CSV는 **{processed_csv}개**이며, 입력·구축 참고 CSV도 전체 수에 포함되므로 전체 파일 수를 독립적인 분석 결과 수로 해석하지 않는다. 그래프는 중복 제거 **{len(graphs)}개 PNG**(대표·연구 {len(graphs)-history_graphs}개 + 실행 이력 {history_graphs}개)다. 이는 실제 파일 존재 기준이며 결과 행 수나 완성된 화면 수가 아니다. `data`의 기존 PNG 전체 {summary['all_existing_png_in_data']}개를 catalog에 연결했고 이력 복제본을 대표 그림과 구분했다. PNG 렌더링·한글 가독성·흰색 배경 여부를 이번에 재검증한 것은 아니다.

근거는 기존 manifest/보고서(43~47, 모델 비교, 날짜 규칙, 안정성, 농가 재고 연구), 작은 요약 CSV, 실제 소스 AST 및45단계 OpenAPI다. 큰 CSV는 **헤더만** 읽었고 모델 가중치·npy 본문은 읽지 않았다. 표/그래프는 기존 자료를 먼저 보여 주며 없으면 미확보 또는 추가 연결 필요로 표시한다. 대시보드 샘플 수치·가짜 그래프·가짜 진행률은 만들지 않는다.

## 공통 화면과 메뉴

```text
┌ 상단: FeedForecast | 자료 기준일 | 학습 종료일 | 모델·자료 버전 | 모의/실제 | 준비 상태 ┐
│ 왼쪽 메뉴      │ 중앙: 화면 제목 · 조회/신규 실행 구분 · 데이터/결과 최신성             │
│ 검색·그룹 접기 │ 필터: 사업자/농가/사료/성장 단계/상품/기간/평가원점/모델/시나리오     │
│ 21개 메뉴      │ 기본 탭 [기존 결과 조회]   별도 탭 [선택 분석 실행]                   │
│ 선택 항목 목록 │ 요약 → 흰색 그래프(확대) → 상세 표(검색·정렬·필터·CSV) → 주의사항     │
│                │ 화면 하단: 이 화면의 용어 / 출처·학습창·기준일·가정 / 실행 이력       │
└──────────────────────────────────────────────────────────────────────────────────┘
```

배경은 흰색/연한 회색, 그래프 영역은 흰색이다. 기존 PNG는 수정하지 않고 흰색 패널에서 원본으로 제공한다. 새 시각화는 실제 표를 연결할 때만 만든다. 색 외에 상태 문자/아이콘을 병행한다. 좁은 화면은 메뉴 서랍과 카드 한 열, 표 가로 스크롤, 터치 가능한 필터를 사용한다. 제목·축·범례에 단위와 집계/원점/선택 조건을 표시한다.

| ID | 전체 메뉴 | 화면/탭 |
|---|---|---|
{menu_table}

각 행의 실제 파일·그래프·함수/기존 API·무학습 실행 가능성·승인·누락·용어·인수 기준은 **web_analysis_catalog_50.csv**에 있다. 자료 경로는 프로젝트 기준 상대참조이며 구현 시 현재 프로젝트 root에서 해석한다. 절대경로는 감사 목적으로만 취급한다. 모든 항목은 `미구현(설계만 완료)`이며 이후 단계에서 implementation_status/implemented_verified와 검증 증빙을 갱신하는 체크리스트다.

## 조회와 실행의 분리

1. 첫 방문은 기존 저장 결과 조회다. 연구 실행기 import/main이나 POST 분석 호출을 하지 않는다. 상태 확인 GET과 정적 파일/요약 조회는 분석 실행과 구분한다.
2. 사용자가 개별 분석 또는 일괄 항목을 선택하면 데이터/모델/기준일/상세/시나리오·학습 여부·예상 작업 범위를 확인한 뒤 명시 실행한다. 일반 선택 목록에서 학습 기능은 제외하거나 승인 필요로 비활성 표시한다. UI 체크만으로 학습 승인으로 간주하지 않는다.
3. 운영 전체를 선택하면 기존 run_full_analysis의 단일 예측 흐름을 재사용한다. 선택 부분은 의존 관계를 먼저 계획한다. 현재 HTTP에서 여러 개별 endpoint를 순서대로 호출하면 계산이 반복될 수 있으므로 재사용이 이미 구현됐다고 표시하지 않는다. 미래 웹 조정 계층은 서비스 결과를 명시 전달해 중복을 줄이고 입력/모델/원점이 다르면 재사용하지 않는다. 백엔드 모델 크기·특징·bootstrap 반복 수는 줄이지 않는다.
4. 저장 결과 재사용은 동일 입력/모델/기준일 검증을 전제로 한다. HTTP reuse_saved_forecast는 현재39-1 pointer를 사용한다. 신규 형식2는 Python loader의 명시 directory로 읽을 수 있으나 HTTP 이력 선택 기능은 추가 구현 대상이다.
5. 새 실행은 고유 run_id와 별도 폴더에 저장하고 과거 결과/모델/pointer를 자동 덮어쓰지 않는다. 데이터 fingerprint·해시·모델 버전·매개변수·코드/출력 규약·단계별 상태·시간·경고를 이력에 남긴다. 실패도 별도 기록하고 기존 정상 결과를 대신 최신으로 조작하지 않는다.

현재 API는 동기 요청이다. 화면은 시작/실행 중/경과 시간/완료·부분·경고·실패를 표시할 수 있지만 실제 단계별 진행률·백그라운드 job·취소·재접속 후 조회 API는 없다. 응답의 stages는 완료 후 확인되는 자료다. 초기 구현은 불확정 진행 표시와 경과 시간만 사용하고, 작업 관리 기능은 별도 구현/검증 대상으로 둔다. timeout/브라우저 닫힘은 서버 작업 취소를 의미하지 않으며 자동 재시도로 중복 실행하지 않는다.

## 재사용 가능 범위와 현재10개 API

| Method | 실제 경로 |
|---|---|
{endpoint_table}

운영 서비스는 forecast_demand, project_inventory, analyze_inventory_risk, recommend_purchase, run_full_analysis, evaluate_forecast와 날짜/입력 검증을 재사용한다. 내부 V4 CSV 기반이고 외부 거래 JSON 수신·Oracle 저장·인증/권한·실제 자료 출처 정책은 추가하지 않았다. 모델 버전 요청 필드는 없으며 현재 활성 모델을 쓴다. API 계약은45단계 OpenAPI와46·47 실행 보완 안내를 따른다. 이 문서에서 제안한 파일/컴포넌트는 새 설계이고 기존 endpoint로 주장하지 않는다.

기존 연구04~15는 top-level 데이터 읽기·출력·일부 fit가 있어 웹 서버가 그대로 import하면 안 된다. 09 회귀와15 RF의 fit,16계열·월별 train_months 등은 승인 없이 실행하지 않는다. 기초 통계/이동평균/Cycle A·B/기존 예측 재평가/부트스트랩 지표 재집계는 재학습이 필요 없지만, 기존 코드를 안전한 순수 함수 경계로 연결하는 후속 작업은 필요하다. 저장 모델이 있다는 사실만으로16개 모델 전체의 신규 예측 API가 준비됐다고 표현하지 않는다.

16개 저장 비교 모델은 **{models}**다. RF-C·EXPECTED·상대 재고 대용 모델 등 불리한 결과도 표시한다. 모델별 원점/학습창/동일 평가 대상/평균 방식이 같을 때만 순위를 비교한다. 월별 재학습 B가9월의 RMSE/7일MAE를 악화시킨 결과도 숨기지 않는다. 평가 구간 반복 탐색은 독립 최종 성능 검증이 아니다.

## 데이터·시간·정밀도·최신성

자료 기준일의 다음 날은 base+1이며 달력상의 내일은 사용자/서버의 Asia/Seoul 오늘+1이다. 현재 운영 snapshot의 기준일2026-11-21, 대상2026-11-22~28은 오늘의 미래 예측이라고 표시하지 않는다. 기본7일 API에서 h=1만 다음 날 화면으로 보여 주며 horizon_days=1 요청을 새로 만들지 않는다. training_to < forecast_base_date와 자료 확정/출처를 유지하고 미래 실제량이 없으면 실제값을0으로 만들지 않는다.

농가 원코드와 Oracle 숫자 ID, 원본 사육 두수 월과1421일 이동 후 V4 원점/이용가능일을 나란히 표시한다. 원본 월을 변환 없이 주문 날짜에 붙이지 않는다. 사육 두수는 직전 완료 월 사용 정책을 유지한다. 농가 상대 재고는 초기 절대재고/실제 수령시점의 부재를 표시하며 창고 LOT 재고와 구분한다. 부분 권장 발주는 최종 발주량 null/PARTIAL을 그대로 보여 주고 실제 거래 생성 버튼은 범위에서 제외한다.

원자료·내부 계산은 원정밀도로 보존하고 화면 표시 자릿수만 포맷한다. CSV 다운로드는 표시용 반올림 값을 다시 계산 입력으로 쓰지 않으며 내부 수량과 DB2자리 저장 경계를 명시한다. NUMBER(19) 식별자는 JavaScript Number로 바꾸거나 정렬하지 않는다. 파일 조회/화면용 adapter에서는 손실 없는 십진 문자열로 취급하고 기존 HTTP의 strict integer 계약과 구분한다. 큰 ID를 기존 분석 API에 전달하는 기능은 별도 end-to-end 전송 규약 검증 전 활성화하지 않는다. 사업자번호 등은 문자열 원문, NULL은 미확보,0은 실제0으로 표시한다.

최신성은 `확인된 동일 입력`, `입력 변경`, `모델/매개변수 변경`, `확인 불가`로 구분한다. mtime·파일 크기는 빠른 변경 감지용이고 fingerprint/기존 manifest 해시 검증 없이 최신이라고 단정하지 않는다. 임의로 과거 저장 결과에 현재 fingerprint를 붙이지 않는다. 큰 CSV 전체 해시를 페이지 이동마다 다시 읽지 않고 명시 검증/데이터 갱신 시점에 확인하도록 설계한다. 과거 manifest가 서로 다른 코드 버전을 가리킬 수 있으므로 전체 폴더 동일성 보증으로 확대 해석하지 않는다.

## 공통 용어 사전 설계

후속 구현에서 `web/glossary/terms_ko.json` 한 곳에 용어 레코드를 두고 term_id/alias로 재사용한다. 이번에는 실제 사전 파일이나 UI를 구현하지 않았다. 필수 필드는 term_id, 영어 원어, 영어 단어별 의미, 한글 명칭, 정의, 수식, 변수·단위·NULL 조건, 계산 예시, 프로젝트 실제 활용, 결과 해석, 한계, 출처 파일/항목, 관련 용어, 적용 화면, 개정 버전이다. 계산 예시는 실제 표의 식별 가능한 행을 인용하거나 정의 설명임을 명확히 하며 분석 결과인 것처럼 임의 수치를 제시하지 않는다.

세 표현은 동일 레코드에서 생성한다. (1) hover 또는 키보드 focus 시 짧은 한글 명칭/정의와 자세히 링크, (2) 화면 하단에 catalog.term_ids에 해당하는 용어 목록, (3) 전체 사전에서 영어/한글/alias 검색·수식·활용·한계·출처 보기. 모바일/태블릿은 용어 옆 도움말 버튼을 터치해 열고 닫는다. aria-describedby/버튼 라벨과 키보드 닫기, 충분한 터치 영역을 지원한다. hover에만 정보를 숨기지 않는다.

표 제목·열 제목·그래프 제목·축·범례·평가 지표·모델명에도 term_id를 붙인다. canvas 글자 자체에 hover를 기대하지 않고 그래프 주변 HTML 범례/제목/데이터 표에도 설명 버튼을 제공한다. 긴 정의를 각 화면에 복사하지 않는다. MAE/RMSE/7일MAE/WAPE/Bias, Accuracy/Precision/Recall/F1/Brier/R², 평균/분산/std/CV/상관/이동평균,16모델명과 단어별 의미, RF/분류/회귀/잔차, 학습창·원점·누출, bootstrap/CI/seed, 두수·성장단계·계수, LOT/FEFO/안전재고/미충족, MOQ/lead time/발주배수, 자료 출처·NULL·버전·fingerprint·PARTIAL을 포함한다.

예를 들어 MAE는 Mean(평균) Absolute(절대) Error(오차), 한글은 평균절대오차, 식은 Σ|예측−실제|/n, 단위는kg다. 실제 활용은 model_comparison_summary_v4.csv의 모델/집계범위로 연결한다. 낮을수록 좋지만 scale·평균방식·중첩 원점·모의 자료 한계를 설명한다. CV는 std/mean×100%, 표본 std의 ddof=1과 mean=0의 미정의 조건을 포함한다. R²의 높은 설명력을 미래 예측 보장이나 인과성으로 해석하지 않는다. 하드 RF와 기대값 RF, 주간 누적MAE와 일별MAE의 차이도 별도 용어로 관리한다.

## 공통 조회·그래프·저장 연결에서 필요한 신규 기능

- 저장 자료 registry: 파일 ID→현재 root 상대경로·형식·컬럼·기간·출처·모델/원점·실행 상태를 관리한다. CSV/JSON/PNG/Markdown/log reader를 분리하고 임의 경로나 모델 pickle을 브라우저에 노출하지 않는다. 보고서 렌더링과 CSV 텍스트를 escape/sanitize하고 CSV 다운로드의 수식 실행 위험은 원문 보존 정책과 분리해 안전한 표시/선택 다운로드 규약을 정한다.
- 공통 table 모듈: 검색·정렬·필터·페이지 조회·단위·NULL·정수 문자열을 유지한다. 정렬은 수량/날짜/ID를 각각 올바른 형식으로 처리한다. 수천만 바이트 CSV를 최초 화면에 전송하지 않는다. CSV 다운로드 범위(선택/필터 전체/원본), 인코딩 UTF-8 BOM 및 원문/표시 정밀도를 명시한다.
- graph 모듈: 기존 PNG 확대·축소/원본 보기와 실제 표 기반 새 시각화를 구분한다. PNG를 필터링한 그래프로 오인시키지 않는다. 모든 그래프에 상세 표·출처·조건·용어를 연결한다. 실험 결과가 없는 항목은 빈 상태와 이유를 표시한다.
- 실행 조정·명시 저장: 단일/선택 일괄 분석, 선행 결과 의존 관계, 실행 중 중복 클릭 방지, 결과 상태·시간, 새 이력 저장, 실패 복구/읽기 연결을 구현한다. 현재 API에 없는 job/status/cancel 기능을 완료로 표시하지 않는다.
- 용어·오프라인: 공통 사전과 접근성 UI, 로컬 JS/CSS/글꼴/그래프 자원을 제공한다. 새 라이브러리 설치를 기본 전제로 하지 않고 필요한 경우 별도 판단한다. CDN·외부 폰트·외부 MathJax에 의존하지 않도록 수식도 로컬/기본 HTML로 설계한다. 네트워크 차단 후 초기 로딩·그림·다운로드·도움말·분석을 실제 검증해야 한다. 기존 Swagger 화면의 외부 CDN 문제와 실제 로컬 웹 UI는 분리한다.

월·연 수요표/분산표, 로그 기반 기초 통계의 구조화 표, 전체 사전, 저장 결과 목록/다운로드/필터, 웹 명시 저장/최신성, 진행 상태 UI가 추가 연결 대상이다. 실제 업무 자료 정책·외부 Oracle adapter·DB설계·인증/권한은 이 설계에서 해결하지 않는다.

## 예상 파일 구조 — 모두 후속 구현 제안

```text
api/main.py                         기존 FastAPI에 화면·정적 자원 연결 검토
api/web_routes.py                   화면/등록 자료 조회·다운로드·이력 경계 (신규 제안)
web/templates/layout.html           왼쪽 메뉴·상단 시스템 정보·중앙 화면
web/templates/pages/                메뉴별 화면
web/static/css/app.css              흰색/회색 공통 레이아웃·접근성
web/static/js/app.js                조회 기본 진입·페이지 상태
web/static/js/components/           table/chart/dialog/glossary/status 공통 모듈
web/static/vendor/                  승인된 로컬 자원만; CDN 미사용
web/glossary/terms_ko.json           단일 용어 사전
web/catalog/analyses.json            구현용 registry;50단계 CSV의 ID와 대응
feedforecast/web_result_store.py     저장 reader·경로/원문/최신성 처리 (신규 제안)
feedforecast/web_analysis_runner.py  선택 분석 의존 관계·명시 실행·저장 (신규 제안)
data/web_analysis_runs/             신규 웹 실행 결과만 보관 (새 경로 제안)
tests/web/                          조회/분석 분리·오프라인·호환·보존 회귀
```

FastAPI 한 서버에서 HTML/CSS/JS와 기존 API를 제공하고 별도 React/프런트 서버는 만들지 않는다. Python 안에서 같은 서비스 함수를 호출하는 경계와 브라우저→기존 API 경계를 일관되게 정하며 내부 loopback HTTP를 불필요하게 중복시키지 않는다. 저장 출력 경로는 기존 export_result 보호 규칙과 함께 검토해야 하며 제안 경로가 이미 허용·구현됐다고 가정하지 않는다.

## 용량 조사와 웹 조회 방침

조사 시작 시점 `data`는 {int(dt['bytes']):,}bytes ({int(dt['bytes'])/2**30:.3f}GiB), `data/processed_v4`는 {int(pt['bytes']):,}bytes ({int(pt['bytes'])/2**30:.3f}GiB)다. 후자는 전자에 포함된다. 두 값을 더하지 않는다. 새50단계 산출물과 .git/__pycache__는 이 기준에서 제외했다. 폴더별 파일 수/bytes/MiB/GiB와 상위60개 큰 파일은 **web_data_size_audit_50.csv**에 있다.

processed_v4/date_rule_39_1 약0.970GiB에는 과거 검증 모델과 이력/백업이 있고, additional_models_work_v4 약244.756MiB는 연구 중간 자료다. 이 둘을 전부 브라우저로 보내지 않는다. two_stage_rf_farm_predictions_v4.csv 약63.238MiB, hybrid_farm_forecast_results_v4.csv 약47.308MiB, base_features.npy 약38.587MiB 등이 크다. rounding_differences.csv도 약35.596MiB의 구축 증빙이다. 크다고 삭제하거나 이동하지 않는다. 먼저 작은 metrics/summary/metadata/PNG를 조회하고, 상세 행은 사용자가 요청한 필터/원점/페이지로 읽는다. 모델/npy/보존 해시 원문은 공개 정적 디렉터리에 올리지 않는다.

## 구현 체크리스트와51단계 준비

catalog의 item_id를 기능/테스트/화면에 연결한다. 각 항목은 구현 상태·실제 검증 여부·근거를 채우고, 저장 조회/명시 실행/학습 승인/누락 처리·파일 출처·용어·다운로드 조건이 충족될 때만 완료로 바꾼다.16모델이 모두 노출되는지,21메뉴에 누락이 없는지, 불리한 결과도 같은 기준으로 보이는지 검증한다.

51단계의 로컬 웹 구현에 필요한 메뉴·실제 자료 대응·현재 API/함수 경계·추가 연결 목록은 준비됐다. 첫 범위는 공통 레이아웃·저장 조회 registry·공통 표/그래프/용어·현재 상태 조회부터 구현할 수 있다. 분산/월별 집계와 연구 코드 격리, 실행 조정/이력은 명시한 미구현 항목으로 계획해야 한다. 전체 연구16모델의 재학습이나 Oracle 연동이 준비 완료됐다는 뜻은 아니다. 실행/오프라인/브라우저 시각 검증은 후속 단계에서 수행해야 한다.

필수 산출물은 web_design_50.md, web_analysis_catalog_50.csv, web_data_size_audit_50.csv다. 기존 조사용 목록과 아래 보존/연결 검사 수치는 기술 증빙이며 동일한 종합 보고서를 추가로 만들지 않는다. 이번에는 화면·서버 구현이나 분석을 실행하지 않았다.
'''
    write('web_design_50.md',text)

def validate():
    baseline=json.loads((OUT/'preservation_before_50.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for name,stat in baseline['stat'].items():
        path=ROOT/name
        if not path.is_file():missing.append(name)
        elif path.stat().st_size!=stat['bytes'] or path.stat().st_mtime_ns!=stat['mtime_ns']:changed.append(name)
    unexpected=[p for p in changed if p!='AGENTS.md'];assert not unexpected and not missing,(unexpected,missing)
    sha_changes=[]
    for name,h in baseline['focused_sha256'].items():
        if name!='AGENTS.md' and hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:sha_changes.append(name)
    assert not sha_changes,sha_changes
    agents=(ROOT/'AGENTS.md').read_text(encoding='utf-8');before=baseline['AGENTS_original'];prefix=before.split('## 8.')[0]
    assert agents.startswith(prefix) and agents.count('## 8. 웹 개발 공통 지침')==1
    summary=json.loads((OUT/'catalog_build_summary_50.json').read_text(encoding='utf-8'))
    checks=dict(menu_count=21,checklist_items=len(CAT),all_source_paths_exist=True,function_AST_checked=True,existing_API_contract_checked=True,large_CSV_full_scan=False,analysis_imported=False,analysis_executed=False,model_training=False,web_implementation=False,stage51_performed=False,baseline_files=baseline['files'],unexpected_stat_changes=unexpected,missing=missing,focused_hash_checked_files=len(baseline['focused_sha256'])-1,unexpected_focused_hash_changes=sha_changes,AGENTS_sections_1_to_7_preserved=True,graph_visual_render_test=False,offline_runtime_test=False,source_counts=summary)
    write('design_checks_50.json',json.dumps(checks,ensure_ascii=False,indent=2))
    report=(OUT/'web_design_50.md').read_text(encoding='utf-8')
    report+=f"\n\n보존 확인: 기존 {baseline['files']}개 파일의 크기/mtime에 예상외 변경·누락 없음. 본문 SHA256 대상 {len(baseline['focused_sha256'])-1}개 파일도 변경 없음. AGENTS.md만 승인된 지침을 추가·보완했다. 대용량 CSV/모델 전체 해시를 재계산한 검증은 아니다.\n"
    write('web_design_50.md',report)
    print(json.dumps(checks,ensure_ascii=False))

if __name__=='__main__':catalog();size_audit();document();validate()
