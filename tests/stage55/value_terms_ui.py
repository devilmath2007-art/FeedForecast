from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/static/js/components/table.js';s=p.read_text(encoding='utf-8');s=s.replace("td.title=row[col]", "if(data.value_terms?.[col]?.[row[col]]){const term=element('span',String(row[col]));term.dataset.term=data.value_terms[col][row[col]];td.replaceChildren(term);}td.title=row[col]");p.write_text(s,encoding='utf-8')
