import json,csv
from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
# 원어·단어별 뜻·정의·수식·제한을 한곳에서 관리한다.
definitions={
'research-model':('Research Model','Research=연구, Model=모형','연구 모델','기존 평가 CSV에 기록된 예측 방법입니다.','원문 모델 레이블 유지','운영에서 선택 가능한 모델과 다릅니다.'),
'research-condition':('Research Condition','Research=연구, Condition=조건','연구 조건','평가 범위·자료·학습창·시나리오 등 결과 해석의 전제입니다.','조건이 같은 결과끼리 비교','조건이 다르면 수치 차이를 개선 효과로 단정하지 않습니다.'),
'weekly-MAE':('Seven-day Cumulative MAE','Seven=7, Day=일, Cumulative=누적, Error=오차','7일 누적 평균절대오차','각 원점의7일 누적 실제량과 예측량 차이의 절댓값 평균입니다.','mean(|Σ7 predicted−Σ7 actual|)','일별 MAE의7배와 같지 않습니다.'),
'macro':('Macro Average','Macro=단위별, Average=평균','상품 동일 비중 평균','상품별 지표를 구한 뒤 같은 비중으로 평균합니다.','mean(상품별 지표)','합산 뒤 구한 지표나 사례 전체 지표와 다릅니다.'),
'micro':('Micro Average','Micro=사례별, Average=평균','평가 사례 전체 지표','모든 상품·원점·horizon 사례를 함께 평가합니다.','전체 사례에서 MAE/RMSE/WAPE 계산','수요 규모와 사례 구성의 영향을 받습니다.'),
'sum-first':('Sum Products First','Sum=합산, Products=상품, First=먼저','상품 합산 후 평가','상품 수요를 먼저 합산한 뒤 오차 지표를 구합니다.','metric(Σ상품 forecast,Σ상품 actual)','상품별 과대·과소가 서로 상쇄될 수 있습니다.'),
'backtest':('Backtest','Back=과거, Test=시험','과거 예측 검증','과거 시점에서 알 수 있던 정보로 만든 예측을 이후 실제값과 비교한 기록입니다.','과거 원점→미래 대상일','반복 탐색한 평가 구간은 독립 최종 검증이 아닙니다.'),
'origin':('Forecast Origin','Forecast=예측, Origin=출발점','평가 기준일·원점','과거7일 예측이 출발한 기준일입니다.','forecast_date=origin_date+h','같은 실제 날짜가 여러 원점에서 반복 사용됩니다.'),
'train-test':('Train Test Split','Train=학습, Test=평가, Split=분리','학습·평가 분리','과거 학습과 이후 평가 구간을 시간순으로 나눈 규칙입니다.','학습 입력/목표와 평가 구간 분리','무작위 행 분할은 시계열 누출을 만들 수 있습니다.'),
'leakage':('Data Leakage','Data=자료, Leakage=누출','미래 정보 누출','기준일 당시 알 수 없던 자료가 학습·예측 입력에 포함되는 문제입니다.','특징 이용가능일≤원점','월별 자료의 관측일과 공개일은 다를 수 있습니다.'),
'walk-forward':('Walk Forward Validation','Walk=진행, Forward=앞으로, Validation=검증','워크포워드 검증','시간을 앞으로 옮기며 학습·평가 조건을 확인하는 방식입니다.','과거 학습창→다음 평가창','월중 새 관측 입력과 모델 가중치 재학습은 다릅니다.'),
'expanding-window':('Expanding Window','Expanding=확장, Window=구간','확장 학습창','학습 시작을 고정하고 종료일을 뒤로 늘린 창입니다.','고정 시작일, 증가하는 종료일','자료 양과 최신성의 효과를 완전히 분리하지 못합니다.'),
'retraining':('Retraining','Re=다시, Training=학습','재학습','새 학습 자료로 모델 가중치를 다시 맞추는 작업입니다.','fit/train 재호출','일반 조회·지표 재집계에서 자동 실행하지 않습니다.'),
'bootstrap':('Bootstrap','Bootstrap=재표집','부트스트랩','기존 평가 사례를 재표집해 성능 차이의 변동을 확인하는 방법입니다.','원문 블록 재표집 결과 사용','모의자료·선택 편향·반복 탐색의 한계를 제거하지 않습니다.'),
'CI':('Confidence Interval','Confidence=신뢰, Interval=구간','신뢰구간','원문 재표집 절차가 제시한 통계량 차이의 구간입니다.','CI95_low≤차이≤CI95_high','0 포함/제외만으로 현장 우월성을 보장하지 않습니다.'),
'paired':('Paired Comparison','Paired=짝지은, Comparison=비교','쌍체 비교','두 모델의 동일 원점·상품·실제값을 짝지어 비교합니다.','동일 키에서 new−reference','조건이 다른 두 실행을 쌍체로 간주하지 않습니다.'),
'block':('Block Bootstrap','Block=묶음, Bootstrap=재표집','블록 재표집','시간 의존성을 일부 유지하도록 연속 원점을 묶어서 재표집합니다.','원문 block_origins 단위','블록 선택에 따라 구간이 달라질 수 있습니다.'),
'seed':('Random Seed','Random=난수, Seed=초깃값','난수 시드','원래 무작위 계산의 재현에 사용한 값입니다.','원문 seed 유지','같은 시드만으로 환경 차이까지 보장하지 않습니다.'),
'importance':('Feature Importance','Feature=설명변수, Importance=중요도','설명변수 중요도','저장 모델에서 변수의 기여를 요약한 원문 값입니다.','원문 importance 열','상관·중복 변수에 분산되며 인과효과가 아닙니다.'),
'feature':('Feature','Feature=특징·설명변수','설명변수','모델 입력에 사용된 과거 주문·주기·소비·두수 등의 정보입니다.','원문 feature 레이블','미래 값이나 미확보 보조자료를 입력하지 않습니다.'),
'collinearity':('Collinearity','Co=함께, Linearity=선형 관계','변수 중복 정보','전체 두수와 단계별 두수처럼 서로 관련된 설명변수 정보입니다.','전체 두수=단계 두수 합','중요도 순위가 고유한 인과 기여를 뜻하지 않습니다.'),
'ablation':('Ablation','Ablation=요소 제거·추가 비교','설명변수 단계 비교','RF-0→A→B→C처럼 특징 묶음을 달리한 비교입니다.','같은 평가 키에서 지표 차이','사후 반복 최적화의 독립 검증으로 해석하지 않습니다.'),
'classification':('Classification','Classification=분류','주문 발생 분류','주문 발생 여부를 예측한 분류 연구입니다.','주문>0 여부','수량 예측 지표와 다릅니다.'),
'conditional':('Conditional Regression','Conditional=조건부, Regression=회귀','주문 조건부 수량 회귀','주문이 발생한다는 조건에서 수량을 예측합니다.','발생 모델+조건부 수량 모델','전체 오차에는 발생 오류도 영향을 줍니다.'),
'Brier':('Brier Score','Brier=지표명, Score=점수','브라이어 점수','발생확률과 실제0/1 사이 제곱 오차의 평균입니다.','mean((p−y)²)','확률 오차이며 수량 kg 오차가 아닙니다.'),
'stability':('Temporal Stability','Temporal=시간의, Stability=안정성','시계열 안정성','평가 월에 따라 성능과 오류가 어떻게 달라지는지의 기록입니다.','월별 지표·악화/개선 사례','몇 개 월의 모의 결과로 장기 안정성을 확정하지 않습니다.'),
'drift':('Data Drift','Data=자료, Drift=변화','자료 분포 변화','시간에 따라 입력/목표 관계가 달라지는 현상입니다.','시점별 분포·오차 확인','월별 차이를 모두 drift로 단정하지 않습니다.'),
'relative-stock':('Relative Stock','Relative=상대, Stock=재고','농가 상대 재고','초기 재고 미확보 상태에서 입고 대용과 소비의 누계 차이를 본 연구값입니다.','누적 공급 대용−누적 소비','실제 농가 보유량이나 사업자 창고 재고가 아닙니다.'),
'initial-stock':('Initial Stock','Initial=초기, Stock=재고','초기 농가 재고','농가 분석 시작 시 보유량이며 기존 자료에 없습니다.','미관측 값','사업자 초기재고로 대체하거나0으로 확정하지 않습니다.'),
'proxy':('Proxy','Proxy=대용 지표','대용값','직접 관측하지 못한 농가 재고·수령일 등을 대신하는 연구값입니다.','출고일·상대누계 등을 참고','대용값을 실측 사실로 오인하면 안 됩니다.'),
'sensitivity':('Sensitivity Analysis','Sensitivity=민감도, Analysis=분석','민감도 분석','배송 지연·재고 임계값 등 가정 변화에 따른 결과 차이입니다.','원문 가정별 지표 비교','좋은 결과를 얻도록 이번에 튜닝하지 않습니다.'),
'training-to':('Training To','Training=학습, To=종료까지','학습 종료일','학습 입력·목표가 허용되는 마지막 업무 날짜입니다.','운영 training_to<forecast_base_date','과거 포함 학습 연구와 현재 운영 규칙을 구분합니다.'),
'strict-date':('Strict Date Rule','Strict=엄격한, Date=날짜, Rule=규칙','엄격 날짜 규칙','학습 종료일이 예측 기준일보다 이전이어야 하는 운영 규칙입니다.','training_to<forecast_base_date','과거 평가의 동일 원점 제거와 운영 하루 학습 제외는 다른 비교입니다.'),
'version':('Version','Version=판본','모델·자료 버전','저장 결과와 입력·모델의 판본 식별 정보입니다.','원문 버전 유지; 미기록은 미확인','이름이 같은 모델도 다른 학습창/파일이면 다릅니다.'),
'provenance':('Provenance','Provenance=출처·계보','자료 출처','결과를 만든 입력·실행·모델·규칙의 연결 기록입니다.','실행ID·입력 해시·모델·날짜','감사용 원 PC 절대경로를 실행 경로로 쓰지 않습니다.'),
'offline':('Offline','Off=떨어진, Line=연결','오프라인 구조','웹 자원을 로컬에서 제공하는 구조입니다.','HTML/CSS/JS/그림 로컬','Swagger CDN 사용 여부와 분석 화면 오프라인 구조는 구분합니다.'),
'data-policy':('Data Policy','Data=자료, Policy=정책','학습 자료 출처 정책','확정 주문과 허용된 모의 출처를 구분한 원래 규칙입니다.','CONFIRMED·SIMULATED 정책 유지','모의 자료를 실제 농가 실적이라고 표시하지 않습니다.'),
'actuals':('Observed Actuals','Observed=관측된, Actuals=실제값','평가 실제량','기존 V4 확정 모의 주문에서 가져온 평가 정답입니다.','정본 test_demand_v4.csv와 키 대조','미래 예측 기간의 실제량을 임의 생성하지 않습니다.'),
'interrupted':('Interrupted Run','Interrupted=중단된, Run=실행','중단 이력','서버 종료 등으로 완료되지 않은 실행입니다.','원문 FAILED+중단 원인 보존','일반 분석 실패와 구분하며 원본 상태를 바꾸지 않습니다.')}
for id,(en,words,ko,definition,formula,limit) in definitions.items():
    if any(t['term_id']==id for t in terms):continue
    terms.append(dict(term_id=id,english=en,word_meanings=words,korean=ko,definition=definition,formula=formula,example='수치 예시는 선택한 기존 연구 표의 원문 값을 확인합니다. '+formula,project_usage='55단계 연구·이력 화면에서 저장 결과와 조건을 설명합니다.',interpretation=definition,limitations=limit,source='기존 model_selection_report_v4.md / extended_forecast_validation_v4.md / model_stability_report_40_4.md',aliases=[]))
models={'Historical Mean':('historical-mean','과거 평균','과거 수요의 평균을 기준으로 예측한 비교 모델입니다.'),'Farm Cycle A':('cycle-A','농가 주기 A','평균 주문 간격과 최근5회 주문량 평균을 사용합니다.'),'Farm Cycle B':('cycle-B','농가 주기 B','평균 주문 간격과 최근30일 소비량 평균을 사용합니다.'),'Farm Cycle C':('cycle-C','농가 주기 C','학습기간에서 추정한 단계별 소비 계수와 이용 가능한 사육 두수를 사용합니다.'),'RF-0':('RF-0','농가 단위 기본 RF','기존12개 설명변수를 농가·상품 표본에 사용합니다.'),'RF-A':('RF-A','주문 주기 추가 RF','RF-0에 과거 주문 주기 특징을 추가합니다.'),'RF-B':('RF-B','소비량 추가 RF','RF-A에 과거 소비 특징을 추가합니다.'),'RF-C':('RF-C','사육 두수 추가 RF','RF-B에 전체·성장 단계별 두수를 추가합니다. 두수 중복 정보와 악화 결과를 함께 봅니다.'),'TWO_STAGE_RF_EXPECTED':('expected','발생확률 가중 RF','주문 발생확률과 조건부 수량을 곱해 기대 수량을 예측합니다.'),'HYBRID_FARM_CYCLE_RF':('hybrid','주기·잔차 혼합 모델','주기 기반 수학 기준 예측에 RF 잔차 보정을 결합한 기존 연구입니다.'),'RELATIVE_STOCK_THRESHOLD_PROXY':('stock-proxy-model','상대 재고 임계값 대용 모델','미관측 실제 농가 재고 대신 상대 누계 기반 임계값을 사용한 한계가 큰 연구입니다.')}
for en,(id,ko,definition) in models.items():
    if any(t['term_id']==id for t in terms):continue
    terms.append(dict(term_id=id,english=en,word_meanings='Farm=농가, Cycle=주기, RF=Random Forest(무작위 나무 집합), Expected=기대, Hybrid=혼합, Proxy=대용',korean=ko,definition=definition,formula='기존 연구 정의·설정 유지',example='해당 모델의 MAE/RMSE/7일 누적 MAE/Bias/WAPE는16개 모델 원문 표에 모두 표시합니다.',project_usage='기존 연구 성능·악화 사례 비교',interpretation='다른 모델·지표·집계 조건과 함께 판단합니다.',limitations='운영 API의 선택 모델로 자동 등록하지 않으며 새 학습은 별도 승인입니다.',source='model_selection_report_v4.md 및 선행 연구 보고서',aliases=[en]))
aliases={'forecast-base':'base-date','horizon':'forecast-horizon','probability':'order-probability','hard':'TWO_STAGE_RF_HARD','residual':'residual','causality':'causality','fingerprint':'data-fingerprint','elapsed':'elapsed-time'}
pages_path=R/'web/catalog/research_pages.json';pages=json.loads(pages_path.read_text(encoding='utf-8'));valid={t['term_id'] for t in terms}
for page in pages:
    page['term_ids']=sorted({aliases.get(id,id) for id in page['term_ids']}|set(definitions)|{m[0] for m in models.values()})
    assert not set(page['term_ids'])-valid,set(page['term_ids'])-valid
    if page['menu_id']=='M08':page['interpretation']='38단계 원문은 HARD를 일별 정확도·보존 모델 파일·유지보수 부담을 고려한 운영 선정안으로 제시했습니다. 주간 지표의 순위는 다르고 HARD−RF-B의 MAE 95% 구간은0을 포함합니다. 현재 운영39-1과38단계 당시 제안 상태를 구분합니다. 모든 지표 우월/통계적 확정으로 표현하지 않습니다.'
pages_path.write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8');p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8');print('전체 용어',len(terms))
