"""62단계 주석 삽입/바이트 검증 전용. 대상 모듈을 실행/import하지 않는다."""
import ast,csv,hashlib,io,json,sys,tokenize
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
SCOPE=json.loads((OUT/'scope.json').read_text(encoding='utf-8'))
sha=lambda b:hashlib.sha256(b).hexdigest()
def stamp():return datetime.now(ZoneInfo('Asia/Seoul')).isoformat()
def atomic_json(p,v):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8');t.replace(p)
def csvwrite(name,rows,fields):
 p=OUT/name;t=p.with_suffix('.tmp')
 with t.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 t.replace(p)
def records(name):
 p=OUT/name
 if not p.exists():return []
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def initialize():
 if (OUT/'state.json').exists():return
 state={};baseline={}
 for p in ROOT.rglob('*'):
  if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and not p.is_relative_to(OUT):baseline[p.relative_to(ROOT).as_posix()]=[p.stat().st_size,p.stat().st_mtime_ns]
 for item in SCOPE:
  p=ROOT/item['path'];b=p.read_bytes();backup=OUT/'originals'/item['path'];backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes(b)
  state[item['path']]={**item,'status':'PENDING','original_sha256':sha(b),'backup':backup.relative_to(OUT).as_posix(),'added_comments':0,'after_sha256':'','error':'','updated_at':stamp()}
 sample=['analysis_v4/05_demand_statistics.py','study_materials/sample/05_demand_statistics_commented.py','study_materials/sample/05_demand_statistics_study.md','study_materials/sample/validation_report.md']
 atomic_json(OUT/'preservation_before.json',baseline);atomic_json(OUT/'sample_hashes.json',{n:sha((ROOT/n).read_bytes()) for n in sample});atomic_json(OUT/'state.json',state);atomic_json(OUT/'plans.json',{});atomic_json(OUT/'added_comments.json',{});flush(state)
def flush(state):
 vals=list(state.values());csvwrite('progress.csv',[{k:v.get(k,'') for k in ['group','path','status','added_comments','updated_at','error']} for v in vals],['group','path','status','added_comments','updated_at','error'])
 csvwrite('change_manifest.csv',[dict(path=str(ROOT/v['path']),original_sha256=v['original_sha256'],commented_sha256=v['after_sha256'],backup=str(OUT/v['backup']),status=v['status'],added_comments=v['added_comments']) for v in vals],['path','original_sha256','commented_sha256','backup','status','added_comments'])
 atomic_json(OUT/'state.json',state)
def lex(b):return [(t.type,t.string) for t in tokenize.tokenize(io.BytesIO(b).readline) if t.type not in {tokenize.COMMENT,tokenize.NL,tokenize.ENCODING}]
def verify(original,changed,added,path):
 enc=tokenize.detect_encoding(io.BytesIO(original).readline)[0]
 assert tokenize.detect_encoding(io.BytesIO(changed).readline)[0]==enc,'encoding'
 bom=b'\xef\xbb\xbf' if original.startswith(b'\xef\xbb\xbf') else b''
 assert changed.startswith(bom) and (not bom or not changed[len(bom):].startswith(bom)),'BOM'
 source_lines=changed[len(bom):].splitlines(keepends=True);positions={x['line'] for x in added}
 restored=bom+b''.join(line for i,line in enumerate(source_lines,1) if i not in positions)
 assert restored==original and sha(restored)==sha(original),'original bytes/SHA256'
 for x in added:
  raw=source_lines[x['line']-1];text=raw.decode('utf-8' if enc=='utf-8-sig' else enc).rstrip('\r\n')
  assert text==x['text'] and text.lstrip().startswith('#') and any('가'<=ch<='힣' for ch in text),'new Korean comment only'
 assert ast.dump(ast.parse(original),include_attributes=False)==ast.dump(ast.parse(changed),include_attributes=False),'AST'
 assert lex(original)==lex(changed),'tokens'
 assert original.endswith(b'\n')==changed.endswith(b'\n'),'final newline'
 compile(changed,str(path),'exec',dont_inherit=True)
 return dict(encoding=enc,original_sha256=sha(original),commented_sha256=sha(changed),restored_sha256=sha(restored),ast_equal='PASS',noncomment_tokens_equal='PASS',restored_bytes_equal='PASS',restored_sha_equal='PASS',syntax='PASS',encoding_eol_eof='PASS',added_comments=len(added),checked_at=stamp())
def index_rows(path,plan):
 b=(ROOT/path).read_bytes();tree=ast.parse(b);imports=sorted({n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}|{a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names});rows=[]
 topics='; '.join(plan.get('topics',[]));rows.append(dict(path=str(ROOT/path),function='<module>',start_line=1,end_line=len(b.splitlines()),libraries='; '.join(imports),topics=topics))
 def visit(node,prefix=''):
  for child in ast.iter_child_nodes(node):
   if isinstance(child,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
    name=prefix+child.name
    if not isinstance(child,ast.ClassDef):rows.append(dict(path=str(ROOT/path),function=name,start_line=child.lineno,end_line=child.end_lineno,libraries='; '.join(imports),topics=topics))
    visit(child,name+'.')
   else:visit(child,prefix)
 visit(tree);return rows

def apply(path):
 state=json.loads((OUT/'state.json').read_text(encoding='utf-8'));v=state[path]
 if v['status']=='PASS':
  assert sha((ROOT/path).read_bytes())==v['after_sha256'],'completed file changed';print('SKIP PASS',path);return
 if any(x['status']=='FAILED' for x in state.values()):raise RuntimeError('A previous validation failed; stop as instructed')
 plan=json.loads((OUT/'plans.json').read_text(encoding='utf-8'))[path]
 p=ROOT/path;original=(OUT/v['backup']).read_bytes();assert sha(p.read_bytes())==sha(original),'unrecorded edit before work'
 enc=tokenize.detect_encoding(io.BytesIO(original).readline)[0];codec='utf-8' if enc=='utf-8-sig' else enc
 bom=b'\xef\xbb\xbf' if original.startswith(b'\xef\xbb\xbf') else b'';body=original[len(bom):];lines=body.splitlines(keepends=True)
 notes={int(k):val for k,val in plan['notes'].items()};parts=[];added=[];number=1
 try:
  if not lines:
   note='# '+plan['purpose'];parts=[note.encode(codec)];added=[dict(line=1,before_original_line=1,text=note)]
  else:
   for old,raw in enumerate(lines,1):
    eol=b'\r\n' if raw.endswith(b'\r\n') else b'\n' if raw.endswith(b'\n') else b'\r\n' if b'\r\n' in body else b'\n'
    for note in notes.get(old,[]):
     parts.append(note.encode(codec)+eol);added.append(dict(line=number,before_original_line=old,text=note));number+=1
    parts.append(raw);number+=1
   assert all(1<=n<=len(lines) for n in notes),'invalid insertion line'
  result=bom+b''.join(parts);verify(original,result,added,p)
  p.write_bytes(result);validation=verify(original,p.read_bytes(),added,p)
  validation.update(path=str(p),status='PASS');vr=records('validation_results.csv');vr.append(validation);csvwrite('validation_results.csv',vr,list(validation))
  additions=json.loads((OUT/'added_comments.json').read_text(encoding='utf-8'));additions[path]=added;atomic_json(OUT/'added_comments.json',additions)
  idx=records('function_topic_index.csv');idx.extend(index_rows(path,plan));csvwrite('function_topic_index.csv',idx,['path','function','start_line','end_line','libraries','topics'])
  v.update(status='PASS',after_sha256=sha(result),added_comments=len(added),updated_at=stamp());flush(state)
  print('PASS',path,len(added),flush=True)
 except BaseException as exc:
  p.write_bytes(original);v.update(status='FAILED',error=repr(exc),after_sha256=sha(original),updated_at=stamp());flush(state);print('FAILED; RESTORED',path,repr(exc),flush=True);raise
if __name__=='__main__':
 if sys.argv[1]=='init':initialize()
 elif sys.argv[1]=='apply':
  for value in sys.argv[2:]:apply(value)
