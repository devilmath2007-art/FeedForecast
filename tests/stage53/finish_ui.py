from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/static/js/execution.js';s=p.read_text(encoding='utf-8')
s=s.replace("async openForecast(){await", "async openForecast(){$('error').hidden=true;await")
s=s.replace("· 선택 ${JSON.stringify({business_id:s.business_id,product_id:s.product_id,farm_id:s.farm_id})}","· 저장 분석 범위 ${JSON.stringify(m.scope)} · 현재 조회 필터 ${JSON.stringify({business_id:s.business_id,product_id:s.product_id,farm_id:s.farm_id})}")
s=s.replace("'automatic-training','TWO_STAGE_RF_HARD','kg'","'automatic-training','order-probability','conditional-quantity','elapsed-time','TWO_STAGE_RF_HARD','kg'")
p.write_text(s,encoding='utf-8')
