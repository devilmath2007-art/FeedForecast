from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/static/js/inventory.js';s=p.read_text(encoding='utf-8')
s=s.replace("async open(menu){this.menu=menu;", "async open(menu){this.preferTable=this.menu!==menu;this.menu=menu;$('table-search').value='';")
s=s.replace("if(d.tables.some(t=>t.id===before))$('dataset').value=before;", "if(!this.preferTable&&d.tables.some(t=>t.id===before))$('dataset').value=before;else{const primary=d.tables.find(t=>t.inventory_role===s.roles[0]||t.id.endsWith('_'+s.roles[0]));if(primary)$('dataset').value=primary.id;}this.preferTable=false;")
p.write_text(s,encoding='utf-8')
p=R/'web/templates/layout.html';s=p.read_text(encoding='utf-8');s=s.replace('순재고의 음수는 미충족 수요를 뜻하며 음수 실물 재고가 아닙니다.','순재고의 음수는 미충족 수요를 뜻하며 음수 실물 재고가 아닙니다. 전체 합계는 상품 간 대체 가능량이 아니며 개별 부족은 위험 표에서 확인하세요.');p.write_text(s,encoding='utf-8')
