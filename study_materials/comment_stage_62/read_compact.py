import sys,tokenize,io,ast
from pathlib import Path
from comment_tools import OUT
for name in sys.argv[1:]:
 b=(OUT/'originals'/name).read_bytes();enc=tokenize.detect_encoding(io.BytesIO(b).readline)[0];lines=b.decode(enc).splitlines();skips={}
 for t in tokenize.tokenize(io.BytesIO(b).readline):
  if t.type==tokenize.STRING and t.end[0]>t.start[0]+3 and len(t.string)>700:
   for n in range(t.start[0]+1,t.end[0]):skips[n]=True
 for n in ast.walk(ast.parse(b)):
  if isinstance(n,(ast.JoinedStr,ast.Constant)) and isinstance(getattr(n,'value',''),str) or isinstance(n,ast.JoinedStr):
   if getattr(n,'end_lineno',0)>getattr(n,'lineno',0)+10:
    for line_number in range(n.lineno+1,n.end_lineno):skips[line_number]=True
 print('FILE',name)
 for n,line in enumerate(lines,1):
  if n not in skips:print(f'{n}: {line}')
