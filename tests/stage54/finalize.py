"""54단계 완료 증거·보존·목록만 정리한다. 예측·재고 분석을 실행하지 않는다."""
import csv,hashlib,json,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_54';RUNS=R/'data/processed_v4/web_runs_stage_53'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,d):(O/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvwrite(name,rows):
    with (O/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    allowed=set('''api/web_execution_routes.py
api/web_routes.py
feedforecast/web_jobs.py
feedforecast/web_result_store.py
web/catalog/datasets.json
web/catalog/menus.json
web/glossary/terms_ko.json
web/templates/layout.html
web/static/js/app.js
web/static/js/basic.js
web/static/js/execution.js
web/static/js/components/common.js
web/static/js/components/glossary.js
web/static/js/components/graph.js
web/static/js/components/table.js'''.splitlines())
    before=json.loads((O/'preservation_before_54.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for rel,s in before['stat'].items():
        p=R/rel
        if not p.is_file():missing.append(rel);continue
        if (p.stat().st_size,p.stat().st_mtime_ns)!=(s['bytes'],s['mtime_ns']):changed.append(rel)
    assert not missing and not set(changed)-allowed,(missing,set(changed)-allowed)
    for rel,h in before['sha256'].items():
        if rel not in allowed:assert sha(R/rel)==h,rel
    write('preservation_after_54.json',dict(passed=True,baseline_files=len(before['stat']),changed_existing=changed,missing=missing,unexpected_changes=[],method='기존 전체 파일 크기/mtime_ns, 비수정 기존 코드/AGENTS SHA256 비교. 원본·연구 대용량 파일 전체 재해시는 하지 않았으며 운영 입력·모델 해시는 기존 서비스 실행 검증을 활용.'))
    tests=[('final_tests_54.log',16),('final_execution_regression_54.log',12),('final_common_51.log',32),('final_common_52.log',26),('regression_53.log',17),('regression_api_54.log',35)]
    for name,n in tests:
        text=(O/name).read_text(encoding='utf-8-sig');assert f'Ran {n} tests' in text and text.rstrip().endswith('OK'),name
    http=json.loads((O/'http_validation_54.json').read_text(encoding='utf-8'));assert all(x['status']==x['expected'] for x in http['checks']);assert len(http['tables_compared'])==14 and all(t['passed'] for t in http['tables_compared'])
    checks=[]
    for path in ['/health','/docs','/redoc','/openapi.json','/web-api/inventory/view?menu_id=M15','/web-api/inventory/view?menu_id=M16&run_id='+http['full_run_id'],'/web-api/inventory/view?menu_id=M17&run_id='+http['full_run_id'],'/web-api/inventory/view?menu_id=M18&run_id='+http['partial_run_id']+'&scenario=NO_FUTURE_RECEIPTS']:
        with urllib.request.urlopen('http://127.0.0.1:8000'+path,timeout=20) as response:
            raw=response.read();assert response.status==200;record=dict(path=path,status=200)
            if '/inventory/view' in path:
                d=json.loads(raw);assert not d['new_analysis_executed'];record.update(run_id=d['metadata']['run_id'],product_count=d['query_scope']['product_count'],metrics=d['metrics'])
                if 'NO_FUTURE_RECEIPTS' in path:assert float(d['metrics']['scenario_incoming_kg'])==0
            checks.append(record)
    write('final_restart_validation_54.json',dict(checks=checks,passed=True,analysis_executed=False,server_restarted=True))
    resources=json.loads((O/'resource_summary_54.json').read_text(encoding='utf-8'));assert (resources['screens'],resources['checklist_items'],resources['csv'],resources['documents'],resources['graphs'])==(4,6,22,5,12)
    terms=json.loads((R/'web/glossary/terms_ko.json').read_text(encoding='utf-8'));assert len(terms)==104
    write('browser_validation_54.json',dict(method='실제 in-app browser UI 조작·DOM·확대 스크린샷·콘솔 확인',passed=['M15~M18 메뉴','현재 재고27상품·미입고18행','흰 배경 실제 재고 그래프와 확대','기존 안전재고 PNG·125% 확대·축/범례 설명','전체 기준 안전미달14·부족8·부분발주44663.50kg','입고 미확보: 등록 예정139000kg/반영0kg·미충족49261.98kg 구분','공급업체 사업자1/상품1 필터 후보2행','조달 소요일 용어 클릭·하단·전체 FEFO 검색','실제 후보 CSV 다운로드','신규 전체 실행·완료·103.464초·예측 재사용 출처','새 저장 전체/부분 이력 조회·명시 범위','부분 시나리오2개·상품1/7일 표','검색·정렬·필터 호환 상세 표 자동 선택','등록 연구 원문 안전 표시','콘솔 오류 없음'],limitations=['기존12개 PNG는HTTP 전부 검증했으나 각각 전부를 육안 검사하지는 않음. 대표 기존 그림과 실제 SVG 확대 확인.','모바일 터치 하드웨어·OS 인터넷 차단 시험은 이번에 반복하지 않음. 공통 모듈과 로컬 자원 구조 유지.']))
    with (R/'data/processed_v4/web_stage_53/web_catalog_status_53.csv').open(encoding='utf-8-sig',newline='') as f:catalog=list(csv.DictReader(f))
    for row in catalog:
        target=row['menu_id'] in ['M15','M16','M17','M18']
        row['stage54_status']='저장 조회·명시 실행·별도 저장·필터·시나리오·용어 연결 완료' if target else '이전 단계 상태 유지'
        row['stage54_verified']='실제 웹 전체/부분 분석, HTTP,14표 원자료 대조, 브라우저 및 보존 검증' if target else '공통 웹/기존API 회귀 결과 활용'
        row['stage54_remaining']='운영 검토주기·발주배수·MOQ·전체 보호기간 확정은 팀 협의. 실제 발주/DB 미구현.' if target else row.get('stage53_remaining','후속 단계 범위')
    csvwrite('web_catalog_status_54.csv',catalog)
    histories=[json.loads((RUNS/id/'job.json').read_text(encoding='utf-8')) for id in [http['full_run_id'],http['partial_run_id'],http['failure_run_id']]]
    csvwrite('execution_history_54.csv',[{k:d.get(k) for k in ['run_id','state','created_at','started_at','completed_at','elapsed_seconds','model_version','analysis_status']}|dict(operations=';'.join(d['operations']),scope=json.dumps(d['scope'],ensure_ascii=False),forecast_dependency=json.dumps(d.get('forecast_dependency'),ensure_ascii=False)) for d in histories])
    new=['feedforecast/web_inventory.py','feedforecast/web_inventory_execution.py','feedforecast/web_run_lease.py','web/static/js/inventory.js','web/catalog/inventory_pages.json']
    report=f'''# 54단계 재고·위험·발주·시나리오 웹 연결 완료

M15 현재/예상 재고, M16 재고 위험, M17 부분 권장 발주·공급업체, M18 시나리오 비교를 구현했다. 50단계 체크리스트 A026~A031 6항목의 지정 자료를 모두 연결했다. 기존 CSV22개·연구 원문5개·PNG12개(총39자료)를 등록했고 새 그림이나 연구 결과를 재생성하지 않았다. 용어35개를 추가하여 전체104개이며 기존69개는 유지했다. 실제 프로젝트 자료에서 가져온 예시·정의·수식·해석·한계를 단일 사전에서 관리한다.

## 화면과 재사용

현재 장부/가용/제외 LOT 재고, 정상 예정/기한 경과 미입고, 확정 미출고,7일 물리 재고·순재고·안전재고, 안전재고 미달/최초 부족일/미충족, 순수 부분 발주량·시점, 후보 공급업체·조달 소요일, 권장 입고 전후 효과를 조회한다. 각 화면에 목적·실제 수치·출처·기준일·모델·저장 범위/현재 조회 범위·입력 예측 실행ID·해석과 한계를 표시한다.

기존 DataTable/GraphDialog/plotGraph/Glossary·검색/정렬/페이지/필터/원정밀도 CSV/상태/저장을 재사용했다. 기존 그림의 축·범례·단위와 현재 필터 미반영을 설명한다. 툴팁/클릭·키보드 상세, 하단 설명, 전체 사전에 연결했다. 그림 내부의 래스터 글자 자체는 별도DOM 요소가 아니므로 확대 캡션·용어 사전으로 설명한다. 동일 범위의 전체 합계는 상품 대체 가능량이 아니며 개별 위험은 상품 표로 확인한다.

시나리오는 기존7개 코드(BASE, RECEIPT_DELAY_1D, NO_FUTURE_RECEIPTS, OVERDUE_RECEIPTS_NEXT_DAY, OVERDUE_SHIPMENTS_UNSCHEDULED, SUM_INDEPENDENT, SUM_EMPIRICAL_DELIVERY)만 사용한다. 등록된 정상 예정 입고와 선택 시나리오에서 반영한 입고를 별도 표시한다. 입고 미확보 시 등록 예정139000kg이 있더라도 반영 입고는0kg이다. 시나리오는 발생 확률이 아니다.

## 명시 실행·일관성·보호

기존 AnalysisService.project_inventory→analyze_inventory_risk→recommend_purchase를 같은 예측 객체·컨텍스트로 호출한다. 53단계 WebJobs 실행기·실제 경과 시간·상태·불변 이력·outputs.export_result를 재사용한다. 기본 입력은 검증된39-1 전체 저장 예측이며53단계 portable v2 전체 예측도 선택할 수 있다. 사용자가 명시한 경우에만 현재 모델 예측1회를 계산하는 선택지도 제공한다. 일반 조회는 예측·재고 계산·학습을 실행하지 않는다.

같은 예측을 하위 단계마다 다시 계산하지 않는다. 모델·기준일·입력 identity·저장 해시를 기존 로더/서비스로 확인한다. 부분 농가/상품 예측은 사업자 전체 재고의 입력으로 거부한다. 재고 계산은 전체 수요/거래로 처리한 뒤 사업자·상품·시나리오 범위를 저장/표시한다. 부분 상품의 사업자/시나리오 위험 요약도 선택 상품에서 다시 집계한다. 농가/관측기간 필터는 재고 실행 입력으로 지원하지 않으며 명확히 거부한다. 상세 표의 미지원 필터는 오류로 안내하고 메뉴 전환 시 지원 표를 선택한다.

새 실행은 공통 이력 경로 `{RUNS}`에 별도 UUID 폴더로 저장한다. 기존53단계 이력·원본40단계·최신 전체 포인터를 변경하지 않는다. CSV의 NULL과0 및 식별번호 문자열을 보존하고 실행 경로는 현재 프로젝트/manifest 기준 상대경로다. 절대경로는 기존 감사 자료로만 남기며 원본 PC로 우회하지 않는다.

동시 검증용 앱 초기화가 살아 있는 RUNNING 작업을 중단 상태로 일시 오인하는53단계 공통 실행기 문제를 실제 검증에서 발견했다. 해당 실제 작업은 정상 완료됐으며 데이터를 변경한 문제는 아니었다. OS 파일 잠금(RunLease)으로 활성 작업을 구별하고 다른 실행기의 중복 요청을409로 거부하도록 보완했다. 프로세스 종료 시 잠금이 자동 해제된 경우에만 중단 이력을FAILED로 복구한다. 살아 있는 작업의 상태 보호·중복 거부·중단 복구 테스트가 통과했다. 분석 알고리즘은 변경하지 않았다.

## 날짜 지원 확인

날짜를 웹에 고정하지 않았다. 현재 인증 자료의 공통 완료일은2026-11-21, 운영 모델 학습 종료일은2026-11-20이다. 따라서 `training_to < forecast_base_date` 및 최소30일 이력을 만족하는 현재 범위는2026-11-21 한 날짜다. 한계는 현재 자료/모델 범위 때문이다. 지원 하한은 학습 종료일 다음 날과 연속 이력30일째 중 늦은 날, 상한은 실제 공통 완료일이다. 선택한 과거 기준일을 상한으로 잘못 축소하지 않도록 메타데이터 연결도 보완했다. 기존 날짜 검증을 다시 구현하거나 날짜를 임의 이동하지 않았다. 모의 메타데이터 단위 검사로 향후 여러 허용 날짜에서 상한이 고정되지 않음을 확인했다.

## 실제 실행 및 검증

|구분|결과|
|---|---|
|실제 웹 전체 재고·위험·발주·시나리오|{http['full_seconds']:.3f}초 · {http['full_run_id']}|
|53단계 저장 예측 재사용·부분2시나리오|{http['partial_seconds']:.3f}초 · {http['partial_run_id']}|
|예측 추가 실행/모델 재학습|두 실제 실행 모두 없음|
|기존 실제 결과와 신규 결과|14종 표 대조 통과(LOT8475·가용27·일별1323·위험189·발주189·공급후보54행 등)|
|실제 HTTP|{len(http['checks'])}건 + 마지막 재시작 후8건 통과|
|신규 테스트|16개 통과|
|기존 테스트|공통웹32·기초26·실행기17·API35개 통과|
|마지막 변경 필수 검증|신규16·실행기 관련12·공통웹32·기초26개 통과; 기존 연구/모델 검증 반복 없음|

전체 실행의 서비스 단계 시간은 재고{http['full_stages'][0]['elapsed_seconds']:.3f}초, 위험{http['full_stages'][1]['elapsed_seconds']:.3f}초, 발주{http['full_stages'][2]['elapsed_seconds']:.3f}초다. 총 시간에는 입력 읽기/인증·저장 예측 검증·내보내기가 포함되므로 단계 합계와 다르다. 당시 실제값을 그대로 기록했으며 시간을 줄이기 위해 설정을 축소하지 않았다.

BASE 가용 재고261997.73kg, 안전미달14상품, 부족8상품, 최초 부족2026-11-23, 미충족28193.7790972043kg, 부분 발주44663.4972398906kg이며 기존 결과와 일치한다. 입고 미확보는 부족18상품/미충족49261.9828270642kg이다. 최종 발주량은NULL이다. 화면은 표시용 반올림이며 CSV는 저장 정밀도다.

실제 브라우저에서4개 메뉴·신규 웹 실행·저장 이력 재조회·사업자/상품 필터·시나리오 비교·검색/정렬·CSV 다운로드·기존 그림/실제SVG 확대·원문·3가지 용어 기능을 확인했다. 최종 콘솔 오류 없음.12개 PNG의 HTTP/서명은 전부 확인했으나 각 그림 전체를 개별 육안 검사한 것은 아니다. 모바일 터치 하드웨어·OS 네트워크 차단 실험은 이번에 반복하지 않았다.

## 보존 및 제한

기존 {len(before['stat'])}개 파일의 크기/mtime_ns와 비수정 기존 코드·AGENTS SHA256에서 승인 범위 외 변경/누락 없음. 원본/V2/V3/V4 데이터·모델·기존 분석/보고서·ZIP·이전 웹 이력을 보존했다. 전체 대용량 연구 파일을 다시 해시한 검사는 아니며 운영 입력/모델 해시 검증은 기존 서비스를 활용했다. AGENTS.md는 변경하지 않았다.

운영 검토주기·단계 상품별 발주배수·MOQ·전체 보호기간 수요는 여전히 팀 협의/승인 사항이다. 부분 권장량과 가상 입고 효과는 실제 발주·입고·개선 실적이 아니다. DB 접속·테이블 변경·실제 거래·라이브러리 설치·학습·55단계는 수행하지 않았다. 검증 서버는 종료하고 기존 run_api.py로 http://127.0.0.1:8000/ 에서 실행한다.

## 파일과 산출물

기존 수정 파일(허용목록/필터/동적 날짜/공통 실행·잠금/화면 연결·용어·확대 목적):
'''
    report+='\n'.join(f'- `{R/rel}`' for rel in changed)+'\n\n신규 실행 파일:\n'+'\n'.join(f'- `{R/rel}`' for rel in new)
    report+='\n\n검증 스크립트는 tests/stage54, 완료 보고서/체크리스트/자료 연결 수/실제 실행 이력/HTTP·브라우저·보존 증거는 본 폴더에 있다. output_manifest_54.csv에 정확한 경로·용량·SHA256을 기록한다. 기존 보고서와 연구 자료는 수정하지 않았다.\n'
    (O/'web_implementation_report_54.md').write_text(report,encoding='utf-8')
    (O/'progress_54.md').write_text('# 54단계 완료\n\nM15~M18·A026~A031·39자료·용어35개 추가 구현 완료. 실제 전체103.464초/부분35.092초,14종 표 대조,HTTP75+최종8·브라우저·최종 필수 테스트·보존 검사 통과. 기존 데이터/모델/보고서/이력/ZIP 보존.\n남은 구현 없음. 운영 발주 정책 미확정은 원래의 팀 협의 제한. 검증 서버 종료 예정. 55단계 미수행.\n',encoding='utf-8')
    paths={R/rel for rel in changed+new}|set((R/'tests/stage54').glob('*.py'))|{p for p in O.rglob('*') if p.is_file() and p.name!='output_manifest_54.csv'}|{p for d in histories for p in (RUNS/d['run_id']).rglob('*') if p.is_file()}|{RUNS/'execution.lock'}
    csvwrite('output_manifest_54.csv',[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(paths)])
    print(json.dumps(dict(passed=True,changed_existing=len(changed),manifest_files=len(paths),source_files=39,graphs=12,new_terms=35),ensure_ascii=False))
if __name__=='__main__':main()
