"""53단계 범위·증거·파일 보존·산출물 목록. 분석/학습 실행 없음."""
from pathlib import Path
import csv,hashlib,json,urllib.request
R=Path(__file__).resolve().parents[2];OUT=R/'data/processed_v4/web_stage_53';RUNS=R/'data/processed_v4/web_runs_stage_53'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,d):(OUT/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvwrite(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    allowed=set('''AGENTS.md
api/main.py
api/web_routes.py
feedforecast/web_result_store.py
tests/stage52/test_basic_web.py
web/catalog/basic_pages.json
web/catalog/menus.json
web/glossary/terms_ko.json
web/templates/layout.html
web/static/js/app.js
web/static/js/basic.js
web/static/js/components/common.js
web/static/js/components/glossary.js
web/static/js/components/graph.js
web/static/js/components/table.js'''.splitlines())
    before=json.loads((OUT/'preservation_before_53.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for rel,s in before['stat'].items():
        p=R/rel
        if not p.exists():missing.append(rel);continue
        if (p.stat().st_size,p.stat().st_mtime_ns)!=(s['bytes'],s['mtime_ns']):changed.append(rel)
    assert not missing and not set(changed)-allowed,(missing,set(changed)-allowed)
    for rel,h in before['sha256'].items():
        if rel not in allowed:assert sha(R/rel)==h,rel
    dump('preservation_after_53.json',dict(passed=True,baseline_files=len(before['stat']),changed=changed,missing=missing,unexpected_changes=[],method='모든 기존 파일 크기·mtime_ns 및 비수정 기존 코드 SHA256 대조. 대용량 원본·연구모델 전체 내용 재해시는 하지 않음. 운영 입력/모델 해시는 실행 검증에서 확인.'))
    for log,n in [('tests_53.log',17),('regression_51.log',32),('regression_52.log',26),('regression_api_53.log',35)]:
        s=(OUT/log).read_text(encoding='utf-8-sig');assert f'Ran {n} tests' in s and s.rstrip().endswith('OK'),log
    http=json.loads((OUT/'http_validation_53.json').read_text(encoding='utf-8'));assert all(c['status']==c['expected'] for c in http['checks'])
    runs=[json.loads(p.read_text(encoding='utf-8')) for p in RUNS.glob('*/job.json')]
    full=next(r for r in runs if r['run_id']=='275afd58646a4b4f91f589b496843d37');partial=next(r for r in runs if r['run_id']=='7cb18694d4a04b1d9cbf891acd96cee8');batch=next(r for r in runs if r['run_id']=='0ae249ddd2cf4cd08d153e85c1ec5c3b')
    assert all(r['state']=='COMPLETED' for r in [full,partial,batch])
    final_http=[]
    for path in ['/health','/docs','/redoc','/openapi.json','/web-api/forecast/view?horizon=1','/web-api/forecast/view?run_id='+partial['run_id'],'/web-api/table/'+partial['tables'][0]['id']+'?page_size=1','/web-api/execution/runs']:
        with urllib.request.urlopen('http://127.0.0.1:8000'+path,timeout=15) as response:
            raw=response.read();assert response.status==200;final_http.append(dict(path=path,status=200))
    dump('restart_validation_53.json',dict(checks=final_http,passed=True,prediction_executed=False,server_restart=True))
    dump('browser_validation_53.json',dict(method='실제 로컬 in-app browser UI 조작 및 DOM·확대 스크린샷 관찰',passed=['기존 조회·다음날/7일 전환','사업자·상품·농가 복합조회','웹 버튼 실제 전체/부분 예측','체크박스 통계·농가 선택 실행','실행 중 버튼 비활성 및 실시간 실제 경과','데이터 변경 확인 및 기준일 지원 범위','실패 이력·이전 완료 결과 재선택','재시작 후 저장 결과 조회','1점0kg 그래프 표시·확대 및 범위 캡션','실제 CSV 다운로드','새 용어 클릭·하단·전체 검색','콘솔 오류 없음'],run_ids=[full['run_id'],partial['run_id'],batch['run_id']],limitations=['모든 기기에서 별도 터치 하드웨어 검증은 하지 않음. 기존 클릭/키보드 접근과 공통 모듈 재사용.','OS 네트워크 차단 실험은 하지 않음. 로컬 자원·기존 CSP 구조 유지.']))
    with (R/'data/processed_v4/web_stage_52/web_catalog_status_52.csv').open(encoding='utf-8-sig',newline='') as f:catalog=list(csv.DictReader(f))
    for row in catalog:
        menu=row['menu_id'];row['stage53_status']='기존 상태 유지'
        if menu=='M07':row['stage53_status']='수요 예측 저장조회·명시 신규실행·필터·별도저장·재시작 재조회 구현'
        elif menu in ['M02','M03','M04','M05','M06']:row['stage53_status']='무학습 검증/통계/농가 요약 실행 연결; 회귀 재적합 제외'
        row['stage53_remaining']='재학습은 별도 승인. 재고·발주 상세 실행 및 후속 연구 메뉴는 이후 단계 범위.'
    csvwrite('web_catalog_status_53.csv',catalog)
    csvwrite('execution_history_53.csv',[{k:r.get(k) for k in ['run_id','state','created_at','completed_at','elapsed_seconds','model_version']}|{'operations':';'.join(r['operations']),'scope':json.dumps(r['scope'],ensure_ascii=False)} for r in sorted(runs,key=lambda r:r['created_at'])])
    new=['api/web_execution_routes.py','feedforecast/web_jobs.py','feedforecast/web_reanalysis.py','web/static/js/execution.js']
    report=f'''# 53단계 수요 예측·공통 재분석 구현 완료

## 완료 범위

M07 수요 예측 화면에서 기존39-1/새 실행 결과를 명시 선택하여 데이터 기준일 다음 날 또는7일 수요·날짜별 합계·전체 합계·농가 상세·그래프/확대·CSV를 조회한다. 사업자·상품·농가 필터와 저장 분석 범위/현재 조회 범위를 구분한다. 기본값은 기존 저장 조회이며 페이지 접속으로 예측·학습을 실행하지 않는다.

공통 신규 실행 탭은 현재 화면 개별 실행과 선택 항목 일괄 실행, 입력/모델 확인, 상태·경과 시간, 중복 방지, 실패 안내, 불변 결과 저장 및 이력 재조회를 제공한다. M02 데이터 검증, M03 일·월·연 통계, M04 분산 등 기술통계, M05 상관/MA7·14·30, M06 주문주기·수량·소비·두수 관측 요약을 연결했다. 기존 회귀 결과는52단계 저장 조회를 유지하며 회귀 재적합은 실행기에 넣지 않았다. 새 용어8개를 추가해 총69개다.

## 재사용과 저장 규약

- 기존 FastAPI/Resources/AnalysisService.forecast_demand, 입력 인증·validate·choose_origin·prepare·기존 모델 특징 생성과 예측을 재사용했다. 새 모델·학습·알고리즘 변경 없음.
- 기존 outputs.export_result 및 전체 예측의 portable v2 manifest, DataTable/plotGraph/GraphDialog/Glossary를 재사용했다. 부분 농가 예측은 선택 농가 합계로 상품·주간 수량을 다시 집계한다. 부분 실행은 전체 예측 재사용 형식으로 오인하지 않도록 별도 operation으로 저장한다.
- 저장 위치: `{RUNS}`. UUID별 job.json, exports/결과ID 아래 CSV·result.json·summary.md·해시를 저장한다. 실행ID/버전/기준일/범위/모델/시각/실제 소요/상태/입력해시를 기록한다. 실행용 경로는 프로젝트/manifest 기준 상대경로, export manifest 절대경로는 기존 감사용이다.
- 기존 전체 최신 포인터는 전체/부분 어느 실행에서도 변경하지 않는다. 종합 대시보드는 기존39-1/40 저장 참조를 유지한다. 새 결과는 M07 또는 실행 이력에서 사용자가 선택한다. 실패 결과는 완료 조회 자료로 등록하지 않는다.
- 기존 run_api.py 단일 프로세스에서 작업1개를 직렬 실행하고 중복 POST는409다. 진행률을 임의 생성하지 않는다. 상태 파일은 원자 교체하며 재시작 시 중단 실행은 FAILED로 남긴다. 다중 워커 분산 작업 큐·외부 사용자 인증은 이번 범위가 아니다.
- 현재 입력22CSV와 마감 증빙·정책·두수 SHA256 및 운영 모델 해시를 확인한다. 미인증 변경은 거부한다. 신규 데이터 수집 Adapter/마감 승인/재학습을 자동 처리하지 않는다. 실행 중 입력 변경도 감지한다.

## 날짜·정밀도·해석

현재 지원 기준일은2026-11-21 하나다. 모델 training_to=2026-11-20, 공통 자료 완료일=2026-11-21이므로 `training_to < forecast_base_date`를 만족하는 범위다. 예측 대상은2026-11-22~28이다. 달력상의 내일은 KST 현재일로 별도 표시하며 미지원 날짜는 거부한다. 다른 기준일은 신규 실행의 날짜 선택으로 요청하며 저장 결과의 날짜를 바꾸지 않는다.

예측 입력은 기준일까지 절단한다. 통계도 기준일 이전 관측만 사용하며 기간 경계 밖 요청은 거부한다. MA는 표시 기간 이전 과거를 포함해 계산한다. 주문 출처/확정 정책과 소비 누락을0으로 넣지 않는 규칙을 유지한다. 두수는 원본월·1421일 이동일·보수적 다음 완료월 이용가능일을 함께 보존하며 예측 설명변수로 새로 추가하지 않는다. 데이터 검증은 전체 입력 인증이고 필터는 예측/통계 결과 범위다. 전체기간 회귀 재학습 없음.

ID는 웹에서 문자열로 유지하고 JavaScript Number 변환을 하지 않는다. 수량 내부 계산은 기존 모델/통계 정밀도, 저장 CSV는 원정밀도이며 화면만 반올림한다. NULL과0을 구분한다. 모의 고정 주문 주기 자료의 예측은 실제 현장 보장이 아니며 AI 결과는 확정 거래가 아니다.

## 실행·검증 증거

|항목|결과|
|---|---|
|최초 실제 웹 전체 예측|{full['elapsed_seconds']:.3f}초 · {full['run_id']}|
|부분 농가 예측|{partial['elapsed_seconds']:.3f}초 · {partial['run_id']}|
|전체 기술통계 일괄|{http['batch_elapsed_seconds']:.3f}초|
|웹 통계·농가 선택 실행|{batch['elapsed_seconds']:.3f}초 · {batch['run_id']}|
|기존API 실제 신규 예측|{http['api_call_seconds']:.3f}초 HTTP / 웹 저장 예측1890행과 일치|
|신규 테스트|17개 통과|
|기존 공통웹/52화면/API|32/26/35개 통과|
|실제 HTTP|{len(http['checks'])}건 통과 + 최종 재시작 조회8건 통과|

미래 주문·소비를 변조/추가한 뒤 과거 수요·소비 행렬과 실제 모델 특징이 동일함을 검증했다. 미인증 파일 변경, 실행 중 변경, 중복 실행, 오류 후 이전 정상 결과 보존, 저장 무결성 위반 거부, 재시작 이력 복구, 원본 경로 접근을 차단한 이동 복사본 결과 조회를 테스트했다. 미래 모델 재학습은 수행하지 않았다. 기존 API OpenAPI와 Swagger/ReDoc는 유지했다. 통계·월/연/MA는52단계 자료와 실제 수치 대조했다. 브라우저 실제 실행/필터/확대/CSV/용어/실패·복구를 확인했다. HTTP/브라우저/이력 JSON·CSV는 이 폴더에 있다.

개발 중 horizon 쿼리 숫자 Literal의 문자열 변환 오류,202 응답 손실,단일0kg 점이 선으로 보이지 않는 문제를 검증에서 수정했다. 초기 오류/성공 이력은 삭제하지 않았다. 기존52 테스트의61개 고정 사전 개수와52 버전 자원 토큰은 확장 허용 및 버전 패턴 검증으로 변경했으며 기존 원문 결과 파일은 보존했다.

## 보존·미연결·종료

기존 파일 {len(before['stat'])}개의 크기·mtime_ns 및 비수정 코드 SHA256 비교에서 승인 범위 외 변경/누락 없음. 기존 원본/V2/V3/V4 CSV·모델·분석 결과·기존 보고서·ZIP은 보존했다. 대용량 연구 파일 전체를 재해시한 것은 아니다. AGENTS에는 토큰 사용량 때문에 품질·완성도·정확성·필수 검증을 낮추지 않는 원칙을 추가했다.

54단계에서 공통 실행기를 재고·발주 상세에 확장할 기반은 준비됐다. 해당 화면/실행, 연구 모델 비교·재학습, 외부 데이터 수신 Adapter, 다중 사용자 운영·인증, 실제 DB 접속은 미구현/미수행이다. 이번 작업은53단계에서 종료한다. 검증 서버는 종료하며 기존 run_api.py로 http://127.0.0.1:8000/ 에 접속한다.

## 수정 파일 및 목적

'''
    report+='\n'.join(f'- `{R/p}`' for p in changed)+'\n\n신규 실행 모듈:\n'+'\n'.join(f'- `{R/p}`' for p in new)
    report+='\n\napi/main.py는 웹 작업 종료 수명 관리, web_routes/store는 이력 허용목록 연결, 카탈로그/HTML/JS는 M07·실행 및 공통 모듈 재사용, tests/stage52는 확장된 사전/자원 버전 회귀 조건 보완 목적이다. 상세 파일/해시 목록은 output_manifest_53.csv에 있다.\n'
    (OUT/'web_implementation_report_53.md').write_text(report,encoding='utf-8')
    (OUT/'progress_53.md').write_text('# 53단계 완료\n\nM07 및 공통 개별/선택 실행·저장·재조회 구현. 신규17/기존32+26+35 테스트, 실제 HTTP27+최종 재시작8, 브라우저 검증 완료. 원본·모델·연구 결과 보존.\n잔여:54단계 재고/발주 상세 연결 등은 이번에 미수행. 상세 보고서와 체크리스트 참조. 검증용 서버 종료 예정.\n',encoding='utf-8')
    paths={R/p for p in changed+new}|set((R/'tests/stage53').glob('*.py'))|{p for folder in [OUT,RUNS] for p in folder.rglob('*') if p.is_file() and p.name!='output_manifest_53.csv'}
    csvwrite('output_manifest_53.csv',[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(paths)])
    print(json.dumps(dict(changed_existing=len(changed),manifest_files=len(paths),tests=110,history=len(runs),passed=True),ensure_ascii=False))
if __name__=='__main__':main()
