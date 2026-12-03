from pathlib import Path
R=Path(__file__).resolve().parents[2]
p=R/'web/static/js/history.js';s=p.read_text(encoding='utf-8');s=s.replace("if(gallery)this.gallery().catch(this.fail);", "if(gallery){this.glossary.screen(['research-condition','MAE','RMSE','weekly-MAE','Bias','WAPE','CI','bootstrap','importance','stability','MA7','MA14','MA30','mean','variance','std','CV','correlation','regression','herd','cycle','projection','scenario','partial','version','run-id']);this.gallery().catch(this.fail);}")
s=s.replace("const title=element('h3',g.title),kind=", "const title=element('h3',g.title),kind=")
s=s.replace("card.append(title,kind,img,expand,download,link);return card;", "card.append(title,kind,img,expand,download,link);this.glossary.annotate(title,g.title);return card;")
p.write_text(s,encoding='utf-8')
p=R/'web/glossary/terms_ko.json';import json;terms=json.loads(p.read_text(encoding='utf-8'))
for t in terms:
    if t['term_id'].isupper():t['aliases']=list(dict.fromkeys([*(t.get('aliases') or []),t['term_id']]))
p.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
