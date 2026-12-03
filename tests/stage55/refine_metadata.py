import csv,json
from pathlib import Path
R=Path(__file__).resolve().parents[2]
p=R/'web/catalog/graph_gallery.json';g=json.loads(p.read_text(encoding='utf-8'))
with (R/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv').open(encoding='utf-8-sig',newline='') as f:catalog=list(csv.DictReader(f))
lookup={path:r['menu_id'] for r in catalog for path in r['saved_graphs'].split('; ') if path}
for item in g:
    item['menu_id']=lookup.get(item['path'],item['menu_id'])
    if '/date_rule_39_1/figures/' in item['path']:item.update(kind='archived_run',source_run_id='forecast_20261127T150809_457c7484')
p.write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding='utf-8')
p=R/'web/static/js/research.js';s=p.read_text(encoding='utf-8');s=s.replace("this.token=0;this.data=null;this.graph=null;", "this.token=0;this.data=null;this.graph=null;$('health').onclick=()=>api('/health').then(d=>{$('system-result').textContent=JSON.stringify(d,null,2);}).catch(fail);$('ready').onclick=()=>api('/api/v1/status').then(d=>{$('system-result').textContent=JSON.stringify(d,null,2);}).catch(fail);")
s=s.replace("const s=this.data.spec;this.evaluation=", "const s=this.data.spec;$('system').hidden=menu!=='M21';this.evaluation=")
s=s.replace("if(this.data.datasets.length)await this.refresh();", "$('table-panel').hidden=!this.data.datasets.length;$('plot-panel').hidden=!this.data.datasets.length&&!s.graphs.length;if(this.data.datasets.length)await this.refresh();")
p.write_text(s,encoding='utf-8')
p=R/'web/templates/layout.html';s=p.read_text(encoding='utf-8');s=s.replace('<section class="panel"><h2>실제 연구 수치·상세 표</h2>','<section id="research-table-panel" class="panel"><h2>실제 연구 수치·상세 표</h2>');s=s.replace('<section class="panel"><div class="section-heading"><h2>선택 저장 결과의 조회 그래프</h2>','<section id="research-plot-panel" class="panel"><div class="section-heading"><h2>선택 저장 결과의 조회 그래프</h2>');p.write_text(s,encoding='utf-8')
p=R/'feedforecast/web_result_store.py';s=p.read_text(encoding='utf-8');s=s.replace("'inventory54','scenario_support'","'inventory54','research55','scenario_support'");p.write_text(s,encoding='utf-8')
p=R/'tests/stage55/build_catalog.py';s=p.read_text(encoding='utf-8');s=s.replace('過去評価の移動平均・農家周期モデルを運用予測と区別して確認する。','과거 연구 예측을 현재 운영 예측과 구분합니다.');p.write_text(s,encoding='utf-8')
