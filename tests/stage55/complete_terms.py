import json
from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
definitions=[('Accuracy','Accuracy','Accuracy=정확도','분류 정확도','모든 발생/비발생 사례 중 맞힌 비율입니다.','(TP+TN)/(TP+TN+FP+FN)','비율0~1이며 주문이 드물면 무주문만 예측해도 높을 수 있습니다.'),('Precision','Precision','Precision=정밀도','주문 발생 정밀도','주문이 있다고 예측한 사례 중 실제 주문이 있는 비율입니다.','TP/(TP+FP)','수량 kg 정확도와 다릅니다.'),('Recall','Recall','Recall=재현율','주문 발생 재현율','실제 주문이 있는 사례 중 발생을 찾은 비율입니다.','TP/(TP+FN)','미탐과 과탐의 균형을 함께 봅니다.'),('F1','F1 Score','F1=조화평균 지표','정밀도·재현율 조화평균','정밀도와 재현율의 조화평균입니다.','2PR/(P+R)','모든 운영 비용을 표현하는 지표가 아닙니다.'),('confusion-count','Confusion Matrix Counts','True=정분류, False=오분류, Positive=발생, Negative=비발생','분류 혼동 행렬 건수','TP는 발생 정분류, TN은 비발생 정분류, FP는 오탐, FN은 미탐입니다.','TP+TN+FP+FN=평가 사례 수','농가 발생 사례와 상품 수요 집계 사례를 혼동하지 않습니다.'),('lag','Lag Feature','Lag=시차, Feature=설명변수','과거 시차 수요','기준일 이전의 특정 일차 수요입니다.','lag_k=x(t−k)','미래 실제 수요를 입력하지 않습니다.'),('cycle-position','Cycle Position','Cycle=주기, Position=위치','주문 주기상 위치','과거 평균 주문 간격에 비춰 예측 대상 날짜가 주기의 어디인지 나타내는 기존 특징입니다.','과거 간격·마지막 주문일과 horizon 사용','미래 실제 주문일을 이용한 값이 아닙니다.'),('days-since-order','Days Since Order','Days=일수, Since=이후, Order=주문','마지막 주문 후 경과일','기준일까지 마지막 확인 주문 후 지난 일수입니다.','기준일−마지막 확인 주문일','예상 주문 지연이 실제 주문일 확정을 뜻하지 않습니다.'),('consumption-since-order','Consumption Since Order','Consumption=소비, Since=이후, Order=주문','주문 이후 확인 소비 누계','마지막 확인 주문 이후 기준일까지 관측한 소비량 합입니다.','Σ확인 소비량','미래7일 실제 소비를 더하지 않습니다.'),('metric-difference','Metric Difference','Metric=지표, Difference=차이','지표 변화량','원문 기준에 따른 새 모델 지표에서 비교 모델 지표를 뺀 값입니다.','new−reference','MAE/RMSE 감소와 Bias의 단순 부호 감소는 같은 의미가 아닙니다.'),('overlapping-cases','Overlapping Evaluation Cases','Overlapping=겹치는, Evaluation=평가, Cases=사례','겹치는 평가 사례','같은 실제 날짜가 여러 원점·horizon에서 반복 평가되는 사례입니다.','사례량 합계≠고유 기간 거래량','반복 사례를 독립 관측이나 실제 거래량 증가로 해석하지 않습니다.')]
for id,en,words,ko,definition,formula,limit in definitions:
    if any(t['term_id']==id for t in terms):continue
    terms.append(dict(term_id=id,english=en,word_meanings=words,korean=ko,definition=definition,formula=formula,example='기존 저장 분류·중요도·모델 비교 표의 실제 값을 확인합니다. '+formula,project_usage='55단계 분류/중요도/월별 변화 연구 설명',interpretation=definition,limitations=limit,source='two_stage_rf_classification_metrics_v4.csv 및 선행 연구 보고서',aliases=['TP','TN','FP','FN'] if id=='confusion-count' else []))
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
for file in ['web/catalog/research_pages.json']:
    p=R/file;pages=json.loads(p.read_text(encoding='utf-8'))
    for page in pages:page['term_ids']=sorted(set(page['term_ids'])|{d[0] for d in definitions})
    p.write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'web/catalog/datasets.json';ds=json.loads(p.read_text(encoding='utf-8'))
for d in ds:
    if not d.get('research55') or d['kind']!='csv':continue
    for c in d['columns']:
        id=c if c in ['Accuracy','Precision','Recall','F1','Brier'] else 'confusion-count' if c in ['TP','TN','FP','FN'] else 'metric-difference' if c.endswith('_difference') or c=='difference_new_minus_reference' else 'overlapping-cases' if 'case_volume' in c or 'evaluation_case' in c or c=='evaluation_cases' else None
        if id:d['column_terms'][c]=id
        if c in ['Accuracy','Precision','Recall','F1','Brier','TP','TN','FP','FN'] and c not in d['numeric_columns']:d['numeric_columns'].append(c)
p.write_text(json.dumps(ds,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'web/static/js/app.js';s=p.read_text(encoding='utf-8');start=s.index("for(const id of ['M07'");end=s.index('){const menu=config.menus.find',start);s=s[:start]+"for(const id of ['M07','M08','M10','M15','M16','M17','M19','M20']"+s[end:];p.write_text(s,encoding='utf-8')
print('용어',len(terms))
