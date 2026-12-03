from pathlib import Path
R=Path(__file__).resolve().parents[2]
p=R/'web/static/js/inventory.js';s=p.read_text(encoding='utf-8');s=s.replace("this.glossary.screen([...new Set(","for(const p of document.querySelectorAll('#inventory-screen p:not([id])'))this.glossary.annotate(p,p.textContent);this.glossary.screen([...new Set(")
s=s.replace("b.onclick=()=>this.graphs.image(id,meta);return b;","b.title=meta.axis+' · '+meta.legend;b.onclick=()=>this.graphs.image(id,meta);const box=element('div'),help=element('span','ⓘ');help.dataset.term='projection';box.append(b,help);return box;")
p.write_text(s,encoding='utf-8')
p=R/'web/static/js/app.js';s=p.read_text(encoding='utf-8');s=s.replace("glossary=new Glossary(config.glossary);","glossary=new Glossary(config.glossary);graphDialog.glossary=glossary;");p.write_text(s,encoding='utf-8')
p=R/'web/static/js/components/graph.js';s=p.read_text(encoding='utf-8');s=s.replace("this.scale=1;this.zoom(0);this.dialog.showModal();","if(this.glossary){this.glossary.annotate(document.getElementById('graph-dialog-title'),title);this.glossary.annotate(document.getElementById('graph-dialog-caption'),caption);}this.scale=1;this.zoom(0);this.dialog.showModal();");p.write_text(s,encoding='utf-8')
