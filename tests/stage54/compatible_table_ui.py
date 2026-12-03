from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/static/js/inventory.js';s=p.read_text(encoding='utf-8')
needle="this.preferTable=false;"
replacement="""this.preferTable=false;const selectedMeta=d.tables.find(t=>t.id===$('dataset').value);const needed=['business','product'].filter(k=>$(k).value).map(k=>k+'_id');if(selectedMeta&&needed.some(k=>!selectedMeta.filter_support?.includes(k))){const compatible=d.tables.find(t=>needed.every(k=>t.filter_support?.includes(k)));if(compatible)$('dataset').value=compatible.id;}"""
assert needle in s;s=s.replace(needle,replacement);p.write_text(s,encoding='utf-8')
