import json,tokenize,io
from pathlib import Path
from comment_tools import ROOT,OUT,atomic_json

def add(path,purpose,topics,anchors=()):
 b=(OUT/'originals'/path).read_bytes();enc=tokenize.detect_encoding(io.BytesIO(b).readline)[0];lines=b.decode(enc).splitlines()
 header=1
 for i,line in enumerate(lines[:2],1):
  if line.startswith('#!') or ('coding' in line and line.lstrip().startswith('#')):header=i+1
 notes={header:['# 학습 안내: '+purpose,'# 학습 관점: '+ ' / '.join(topics)+'。'.replace('。','.')]}
 for anchor,texts in anchors:
  found=[anchor] if isinstance(anchor,int) else [i for i,l in enumerate(lines,1) if l.strip().startswith(anchor.strip())]
  if len(found)!=1:raise ValueError((path,anchor,found))
  number=found[0];indent=lines[number-1][:len(lines[number-1])-len(lines[number-1].lstrip())]
  notes.setdefault(number,[]).extend(indent+'# '+text for text in ([texts] if isinstance(texts,str) else texts))
 plans=json.loads((OUT/'plans.json').read_text(encoding='utf-8'));plans[path]=dict(purpose=purpose,topics=topics,notes=notes);atomic_json(OUT/'plans.json',plans)
