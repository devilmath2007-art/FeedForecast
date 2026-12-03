import json
from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/glossary/terms_ko.json';terms=json.loads(p.read_text(encoding='utf-8'))
for t in terms:
    if t['term_id']=='lag':t.update(definition='기준일까지 확인한 수요에서 정한 시차 특징입니다. 원문 lag_1은 원점 당일 값을 가리킵니다.',formula='원문 compute_base: lag_k=d[origin−k+1]',example='lag_1은 원점 당일, lag_3은 원점보다2일 전, lag_7은6일 전의 확인 수요입니다.',source='analysis_v4/16_additional_common.py:54')
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'feedforecast/web_research.py';s=p.read_text(encoding='utf-8');s=s.replace("value_terms={'model':", "value_terms={'feature':{**{f'lag_{k}':'lag' for k in [1,3,7,14,30]},'ma7':'MA7','ma14':'MA14','ma30':'MA30','std7':'std','std30':'std','day_of_week':'weekday','horizon_day':'forecast-horizon','order_interval_mean':'cycle','order_interval_std':'std','days_since_order':'days-since-order','recent_5_order_mean':'order-quantity','target_cycle_position':'cycle-position','consumption_ma7':'consumption','consumption_ma30':'consumption','consumption_std30':'std','consumption_since_order':'consumption-since-order','head_count':'herd','growing':'feeding-stage','early_fattening':'feeding-stage','late_fattening':'feeding-stage','matching_stage_heads':'herd','cycle_b_expected_order':'cycle-B','cycle_b_forecast_kg':'cycle-B'},'model':")
p.write_text(s,encoding='utf-8')
