import json
from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/catalog/research_pages.json';pages=json.loads(p.read_text(encoding='utf-8'))
for s in pages:
    if s['menu_id']=='M08':s['interpretation']+=' 38단계 기록에서는 RF-A/RF-B의 직렬화 모델 파일 미확보도 제약으로 남겼습니다. 현재 운영 모델의 상태와 당시 선정 제안을 구분합니다.'
    if s['menu_id'] in ['M10','M13']:s['interpretation']+=' 40-4에서는 A=2025-11-20 고정 학습, B=월초 확장 학습 비교이며 둘 다 월중 최신 과거 관측을 반영하되 가중치는 고정합니다.'
    if s['menu_id']=='M12':s['interpretation']+=' 기존360원점 중 학습 종료일과 같은1개를 제외한359원점 비교와, 운영39-1의 마지막 하루 학습 제외 효과는 다른 분석입니다.'
    if s['menu_id']=='M14':s['limitations']+=' 실제 농가 초기 보유량·보고 잔량·수령 날짜가 없어 출고일 대용과 배송 지연 가정을 사용했습니다. 창고 재고로 농가 초기량을 대체하지 않습니다.'
p.write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
for t in terms:
    id=t['term_id']
    if id=='historical-mean':t['word_meanings']='Historical=과거의, Mean=평균'
    if id in ['cycle-A','cycle-B','cycle-C']:t['word_meanings']='Farm=농가, Cycle=주기, '+id[-1]+'=기존 비교 규칙 구분'
    if id in ['RF-0','RF-A','RF-B','RF-C']:t['word_meanings']='RF=Random Forest(랜덤 포레스트), '+id[-1]+'=설명변수 묶음 비교'
    if id=='expected':t.update(word_meanings='Two=2, Stage=단계, RF=랜덤 포레스트, Expected=기대값',formula='기대 예측량=발생확률×조건부 수량')
    if id=='hybrid':t['word_meanings']='Hybrid=혼합, Farm=농가, Cycle=주기, RF=랜덤 포레스트'
    if id=='stock-proxy-model':t['word_meanings']='Relative=상대, Stock=재고, Threshold=임계값, Proxy=대용'
    if id=='CI':t.update(formula='원문 CI95_low~CI95_high',example='HARD−RF-B의 MAE 구간은−0.4679248506~0.0213412895kg으로0을 포함합니다. 차이가 확정됐다고 표현하지 않습니다.')
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'web/static/js/history.js';s=p.read_text(encoding='utf-8');s=s.replace("`${r.source_kind} · ${r.state}","`${r.result_label||r.source_kind} · ${r.state}");s=s.replace("· ${r.source_kind} · 상태", "· ${r.result_label||r.source_kind} · 상태");p.write_text(s,encoding='utf-8')
