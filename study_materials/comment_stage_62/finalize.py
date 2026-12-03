import ast,io,json,csv,sys,tokenize,collections
from pathlib import Path
sys.path.insert(0,'study_materials/comment_stage_62')
import comment_tools as c
out=c.OUT;root=c.ROOT
state=json.loads((out/'state.json').read_text(encoding='utf-8'))
added=json.loads((out/'added_comments.json').read_text(encoding='utf-8'))
assert len(state)==60 and all(v['status']=='PASS' for v in state.values())
rows=[]
for path,v in state.items():
 original=(out/v['backup']).read_bytes();current=(root/path).read_bytes()
 try:
  assert c.sha(original)==v['original_sha256']
  result=c.verify(original,current,added[path],root/path)
  assert result['commented_sha256']==v['after_sha256']
  # 기존 각 행의 원래 개행은 바이트 복원으로 검사하고 새 주석 개행도 이웃 원행 정책과 대조한다.
  enc=tokenize.detect_encoding(io.BytesIO(original).readline)[0]
  bom=b'\xef\xbb\xbf' if original.startswith(b'\xef\xbb\xbf') else b''
  orig_lines=original[len(bom):].splitlines(keepends=True)
  new_lines=current[len(bom):].splitlines(keepends=True)
  for a in added[path]:
   if not orig_lines:assert not new_lines[a['line']-1].endswith((b'\r',b'\n'));continue
   raw=orig_lines[a['before_original_line']-1]
   eol=b'\r\n' if raw.endswith(b'\r\n') else b'\n' if raw.endswith(b'\n') else b'\r\n' if b'\r\n' in original else b'\n'
   assert new_lines[a['line']-1].endswith(eol)
  result.update(path=str(root/path),status='PASS',phase='FINAL',original_line_eol='PASS',new_comment_eol='PASS')
  rows.append(result)
 except BaseException as exc:
  (root/path).write_bytes(original);v.update(status='FAILED',error=repr(exc),after_sha256=c.sha(original),updated_at=c.stamp());c.flush(state)
  raise RuntimeError('검증 실패: 원본 복원 후 중단 '+path) from exc
c.csvwrite('final_validation_results.csv',rows,list(rows[0]))
# 검증기 자체의 음성 대조: 시험 문자열만 사용하며 대상 소스는 수정하지 않는다.
b=b'x = "kg"\r\n';note='# 수량 단위 설명\r\n';valid=note.encode()+b
record=[dict(line=1,before_original_line=1,text=note.rstrip('\r\n'))]
c.verify(b,valid,record,'isolated_sample.py')
controls=[]
for label,wrong in [('code',valid.replace(b'x =',b'y =')),('space',valid.replace(b'x =',b'x  =')),('string',valid.replace(b'"kg"',b'"g"')),('newline',valid.replace(b'\r\n',b'\n')),('original_comment','# 원래 주석\r\nx = 1\r\n'.encode())]:
 try:c.verify(b,wrong,record,'isolated_sample.py')
 except (AssertionError,SyntaxError,IndexError,UnicodeError):controls.append(dict(test=label,result='REJECTED_AS_EXPECTED'))
 else:raise AssertionError('negative control accepted: '+label)
c.atomic_json(out/'validator_selfcheck.json',dict(valid_insertion='PASS',negative_controls=controls,targets_modified=False))
samples=json.loads((out/'sample_hashes.json').read_text(encoding='utf-8'))
assert all(c.sha((root/k).read_bytes())==v for k,v in samples.items())
# 작업 전 전체 파일 목록은 내용 조사가 아닌 보존 확인용 크기·mtime_ns 기록이다.
before=json.loads((out/'preservation_before.json').read_text(encoding='utf-8'))
after={p.relative_to(root).as_posix():[p.stat().st_size,p.stat().st_mtime_ns] for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and not p.is_relative_to(out)}
missing=sorted(set(before)-set(after));new=sorted(set(after)-set(before));changed=sorted(p for p in before.keys()&after.keys() if before[p]!=after[p]);outside=sorted(set(changed)-set(state))
preservation=dict(method='작업 전후 기존 파일 크기·mtime_ns 비교; 허용 대상 원본/복원 SHA256 및 샘플4개 SHA256 별도 확인',existing_files=len(before),changed_existing_files=len(changed),allowed_changed_files=len(set(changed)&set(state)),outside_scope_changes=outside,deleted_existing_files=missing,new_outside_artifact_files=new,protected_samples=len(samples),sample_hashes_match=True,excluded=['study_materials/comment_stage_62','__pycache__','.pytest_cache'])
c.atomic_json(out/'preservation_result.json',preservation)
assert not outside and not missing and not new,preservation
index=c.records('function_topic_index.csv');plans=json.loads((out/'plans.json').read_text(encoding='utf-8'))
expected=[r for p in state for r in c.index_rows(p,plans[p])]
assert len(index)==len(expected) and sorted(index,key=lambda r:(r['path'],r['function'],int(r['start_line'])))==sorted([{k:str(v) for k,v in r.items()} for r in expected],key=lambda r:(r['path'],r['function'],int(r['start_line'])))
assert len(c.records('validation_results.csv'))==60 and len(c.records('progress.csv'))==60
notes=[
 dict(path=str(root/'analysis/03_time_series_analysis.py'),line=1,kind='기존 구현 상태',note='작업 전 0바이트 빈 파일이었다. 구현되지 않은 분석을 추정하지 않고 한글 설명 한 줄만 추가했다. 마지막 개행 없음과 빈 실행 AST를 보존했다.'),
 dict(path=str(root/'analysis_v4/16_additional_common.py'),line=42,kind='주석 변경의 바이트 해시 영향',note='source_signature는 연구 소스 바이트를 포함한다. 주석 변경 뒤 기존 특징/모델 캐시 서명 검사가 달라질 수 있다. 기존 캐시·모델·서명 기록을 수정하거나 연구를 실행하지 않았다.'),
 dict(path=str(root/'etl/v4_common.py'),line=next(i for i,l in enumerate((root/'etl/v4_common.py').read_text(encoding='utf-8').splitlines(),1) if l.startswith('def protect():')),kind='과거 보존 기준 영향',note='과거 보호 목록의 분석·ETL 소스 해시는 주석 추가에도 달라진다. 기존 연구 보존 검사 재실행 시 불일치 가능성이 있다. 과거 보호 기록은 그대로 두고 이번 원본 백업·복원 바이트/AST/토큰 근거를 별도 보관한다.'),
 dict(path=str(root/'etl/prepare_analysis_v4.py'),line=next(i for i,l in enumerate((root/'etl/prepare_analysis_v4.py').read_text(encoding='utf-8').splitlines(),1) if l.startswith('def prepare():')),kind='기존 생성기 실행 주의',note='과거 준비 함수는 analysis_v4 파일을 생성/덮어쓰는 문자열 치환 도구다. 이번에 실행하지 않았으며 함수 실행 시 추가 주석도 덮어써질 수 있다.'),
]
c.csvwrite('reference_notes.csv',notes,['path','line','kind','note'])
groups=collections.Counter(v['group'] for v in state.values());count=sum(v['added_comments'] for v in state.values())
summary=dict(completed_at=c.stamp(),total_requested_including_sample=61,protected_sample_sources=1,newly_commented_files=60,passed=60,failed=0,pending=0,added_korean_comment_lines=count,group_counts=dict(groups),indexed_rows=len(index),indexed_named_functions=len(index)-60,final_static_validation='PASS',preservation=preservation,research_execution=0,model_training=0,server_execution=0)
c.atomic_json(out/'final_summary.json',summary)
report=f'''# 62단계 Python 학습용 주석 작성 최종 보고서

- 완료 시각: {summary['completed_at']}
- 전체 요청 61개 = 기존 샘플 1개 보존 + 신규 대상 60개 완료. 통과 60 / 실패 0 / 미완료 0.
- 새 한글 독립 `#` 주석 {count}줄. 그룹별 완료: 62-1 23개, 62-2 9개, 62-3 19개, 62-4 9개.
- 기존 코드를 읽고 수학·통계 계산, 학습/추론·평가, 과거 이력과 완료일, 단위·NULL, 거래 수량 보존, 함수 입력/출력·연결 및 주요 라이브러리 사용을 설명했다. 구현되지 않은 기능은 추가하지 않았다.

## 실제 검증 결과

60개 모두 파일별 검증과 최종 검증 PASS. AST(위치 속성 제외), 주석 제외 토큰(종류·원문 순서), 삽입 주석 제거 후 원본 전체 바이트 및 SHA256, Python 구문 컴파일을 검사했다. 기존 주석·문자열·공백·들여쓰기·docstring과 인코딩/BOM/원래 줄바꿈·마지막 개행 상태를 보존했다. 새 주석은 한글을 포함한 독립 `#` 줄이며 기존 행의 바이트를 편집하지 않았다. 주석 때문에 함수·예외의 줄 번호는 이동한다.

토큰 비교에서 COMMENT/ENCODING/NL을 제외하되 NEWLINE/INDENT/DEDENT와 실행 토큰은 유지한다. 빠지는 비논리 개행·기존 공백은 별도 원본 바이트 복원으로 엄격하게 대조했다. 원본 복원은 기록한 새 줄만 제거하며 기존 주석 전체를 제거하지 않는다. 검증기 격리 음성 대조 5종(코드·공백·문자열·개행·원문 차이)도 모두 거부했다.

연구 파일을 import/실행하지 않고 `ast.parse`, `tokenize`, 내장 `compile`로만 검사했다. 연구 재실행·추론·모델 재학습·서버 실행·DB 연결·환경/의존성 변경은 하지 않았다. 실제 분석 수치 재검증은 이번 범위에 포함하지 않았다.

## 보존 확인

기존 샘플 소스·사본·학습 문서·검증 보고서 4개의 SHA256 모두 동일하다. 기존 파일 {len(before):,}개의 작업 전후 크기·mtime_ns 목록 비교에서 허용 대상 60개 외 기존 파일 변경 0, 삭제 0, 본 산출물 폴더 밖 신규 파일 0이다. 전체 기존 파일을 내용 해시로 재조사한 결과는 아니며, 대상 원본·복원 및 샘플은 별도 SHA256으로 확인했다. 자동 Python 캐시와 pytest 캐시는 목록 비교에서 제외했다.

## 산출물 및 재개 근거

저장 폴더: `{out}`

- `progress.csv`: 파일별 완료·주석 수·시각.
- `change_manifest.csv`: 정확한 소스/백업 경로와 원본·주석 추가 후 SHA256.
- `validation_results.csv`, `final_validation_results.csv`: 최초/최종 파일별 검증.
- `function_topic_index.csv`: 모듈·이름 있는 함수 {len(index):,}행(함수 {len(index)-60:,}개), 최종 줄 범위·라이브러리·학습 주제. 주제는 해당 파일의 학습 분류이며 각 함수가 모든 주제를 직접 계산한다는 뜻은 아니다.
- `originals/`, `added_comments.json`: 정확한 원본 복원용 바이트와 삽입 줄 위치·내용.
- `state.json`, `plans.json`, 공통 검증 도구: 중단/재개와 삽입·검증 근거.
- `preservation_result.json`, `validator_selfcheck.json`, `final_summary.json`, `reference_notes.csv`: 보존·검증기·집계·참고 사항.

학습 코드 전체를 Markdown으로 반복 복사하거나 파일별 교재를 만들지 않았다.

## 참고 사항과 제한

`analysis/03_time_series_analysis.py`는 원래 빈 파일이므로 구현이 없다는 설명만 추가했다. 소스 바이트를 포함하는 과거 캐시 서명·보존 해시는 주석 추가에도 달라질 수 있다. 실행 코드 동일성과 과거 바이트 해시 동일성은 구분해야 한다. 기존 모델·캐시·보고서·보존 기준을 갱신하지 않았으며 실제 재실행 영향은 실행 금지에 따라 확인하지 않았다. 구체적인 근거 위치는 `reference_notes.csv`를 참고한다. 과거 생성기 재실행은 기존 연구 소스를 덮어쓸 수 있어 이번 작업에서 실행하지 않았다.

미완료 대상 및 검증 실패 없음. 62단계에서 종료한다.
'''
(out/'final_report.md').write_text(report,encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
