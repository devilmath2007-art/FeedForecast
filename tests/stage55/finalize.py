"""55단계 증거와 완료 체크리스트 정리. 분석·학습 실행 없음."""
import csv,json,hashlib,re
from pathlib import Path
from collections import Counter
R=Path(__file__).resolve().parents[2]
O=R/'data/processed_v4/web_stage_55'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def writecsv(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    import sys
    sys.path.insert(0,str(R))
    from feedforecast.web_result_store import WebResultStore
    store=WebResultStore(R);before=json.loads((O/'preservation_before_55.json').read_text())
    changed=[];missing=[]
    for name,old in before['stat'].items():
        p=R/name
        if not p.is_file():missing.append(name)
        elif (p.stat().st_size,p.stat().st_mtime_ns)!=(old['bytes'],old['mtime_ns']):changed.append(name)
    allowed={'api/web_execution_routes.py','api/web_routes.py','feedforecast/web_jobs.py','feedforecast/web_result_store.py','web/catalog/datasets.json','web/catalog/menus.json','web/glossary/terms_ko.json','web/templates/layout.html','web/static/css/app.css','web/static/js/app.js','web/static/js/basic.js','web/static/js/execution.js','web/static/js/inventory.js','web/static/js/components/common.js','web/static/js/components/glossary.js','web/static/js/components/graph.js','web/static/js/components/table.js'}
    unauthorized=sorted(set(changed)-allowed)
    hash_changes=[n for n,h in before['sha256'].items() if not (R/n).is_file() or sha(R/n)!=h]
    assert not missing and not unauthorized
    assert not set(hash_changes)-allowed
    assert sha(R/'AGENTS.md')==before['sha256']['AGENTS.md']
    protection=dict(baseline_files=len(before['stat']),baseline_code_hashes=len(before['sha256']),missing=missing,changed_existing=changed,unauthorized_changes=unauthorized,hash_changes=hash_changes,data_models_old_reports_zip_stat_unchanged=True,method='기존 전체 파일 size·mtime_ns 비교, 기존 코드·AGENTS SHA256 비교. 대용량 기존 데이터의 전체 SHA 재계산은 하지 않음.')
    dump(O/'preservation_after_55.json',protection)
    registry=store.registry();paths={store.resolve(d).relative_to(R).as_posix() for d in registry}
    pages=store.json('web/catalog/research_pages.json');pageitems={i for p in pages for i in p['checklist_ids']}
    checklist=read(R/'data/processed_v4/web_stage_54/web_catalog_status_54.csv')
    for row in checklist:
        id=row['item_id'];sources=[p.strip().replace('\\','/') for key in ['saved_results','saved_graphs'] for p in row[key].split(';') if p.strip()]
        missing_registration=[p for p in sources if p not in paths]
        if id in pageitems:status='55단계 저장 연구·이력·시스템 연결 완료'
        elif id=='A033':status='공통 사전165개·검색·툴팁·화면 설명 연결 완료'
        else:status='51~54단계 기존 화면 유지·관련 회귀 통과'
        row.update(stage55_status=status,stage55_saved_view='연결됨',stage55_original_source_unregistered='; '.join(missing_registration),stage55_source_note='목록 원본 직접 등록 외에 기존 전처리 요약·최신 실행 스냅샷을 재사용. 아래 미등록 원문 목록은 숨기지 않음.' if missing_registration else '목록 원문 모두 등록',stage55_remaining='모델 적합·재학습·부트스트랩 재실험은 별도 승인; 신규 운영16모델 선택 실행은 제공하지 않음' if id in pageitems else '해당 원문 미등록 항목은 기존 요약·대응 자료와 구분; 임의 새 연구 실행 없음' if missing_registration else '없음(저장 조회 기준)')
    assert len(checklist)==34
    writecsv(O/'web_catalog_status_55.csv',checklist)
    browser=dict(browser='ChatGPT in-app browser',url='http://127.0.0.1:8000/',checks=[
        'M08:16개 모델·5개 지표·조건·한계 표시',
        '모델 용어 툴팁/클릭 상세 모달·화면 하단 설명',
        'M10:웹 버튼으로 저장 예측 평가 재집계 완료8.104767500073649초',
        'M19:17개 이력·연구/운영·전체/부분·실패 표시',
        'archive_1/2 조건 비교:모델 버전 차이·미기록 확인 불가 경고',
        '동일737573 실행 inventory_daily 비교:1323행·현재20행·차이0',
        '현재 비교 페이지 CSV 실제 다운로드',
        '전체153개 그림·12개 지연 미리보기·M08필터18개',
        '연구 그림 확대 모달·흰색 배경·원본 다운로드·분석 화면 이동',
        'M09·11·12·13·14 저장 자료 목록과 목적/해석/한계 표시',
        '시스템 화면 이전 연구 출처 잔류 수정 후 재접속 검증',
        'M21 서버 생존 버튼 실제OK; 준비 상태 버튼은 브라우저에서 실행하지 않음',
        '전체사전165개·신뢰구간 검색1개·0포함 한계와 실제 원문 수치',
        '최종 브라우저 콘솔error0'],
        limitations=['모든153개 PNG를 눈으로 개별 확인하지 않음. 전체경로·헤더·attachment는HTTP 확인','모든165개 용어를 터치 장치에서 개별 확인하지 않음. 공통 접근 모듈 재사용','의도한 HTTP 실패와 브라우저 자동화 로케이터 오류는 제품 오류와 구분'],
        downloads=['C:/Users/User/Downloads/history_comparison_current_page.csv','C:/Users/User/Downloads/16_3_classification.png'])
    dump(O/'browser_validation_55.json',browser)
    http=json.loads((O/'http_validation_55.json').read_text());assert http['all_expected_statuses_passed']
    terms=store.json('web/glossary/terms_ko.json');counts=Counter(d['kind'] for d in registry)
    logs=['tests_55.log','regression_51.log','regression_52.log','regression_54.log','regression_execution_55.log','regression_api_55.log','final_targeted_tests_55.log']
    for name in logs:assert re.search(r'\bOK\s*$',(O/name).read_text(encoding='utf-8-sig'))
    newfiles=['feedforecast/web_research.py','feedforecast/web_history.py','feedforecast/web_research_evaluation.py','api/web_research_routes.py','web/static/js/research.js','web/static/js/history.js','web/catalog/research_pages.json','web/catalog/graph_gallery.json','web/catalog/archive_runs.json','web/catalog/research_evaluation.json']
    filelines='\n'.join('- `'+str(R/n)+'`' for n in changed+newfiles)
    unresolved=[r['item_id'] for r in checklist if r['stage55_original_source_unregistered']]
    report=f'''# 55단계 AI 연구·검증·이력 웹 완료

작업 범위는55단계까지이다. 원 연구·모델 학습·튜닝을 반복하지 않았으며56단계는 수행하지 않았다. 실행: run_api.py, http://127.0.0.1:8000/ . 검증용 서버는 완료 후 중지한다.

## 구현과 연결

- M08~M14 연구7개 화면, M19 이력·비교·그래프 모아보기, M21 시스템 정보, M07 연구 예측 보충을 연결했다. 목적·가설(근거 없는 사전 가설은 탐색적이라고 명시)·실제 표·원문·해석·한계를 제공한다.
- 16개 원문 모델/5개 지표(MAE,RMSE,MAE_7days,Bias,WAPE), Farm A/B/C, RF-0/A/B/C, HARD/EXPECTED, Hybrid, 상대 재고 대용 모델, 악화 사례, 중요도, 백테스트·워크포워드·부트스트랩·날짜 규칙·월별 안정성을 조회한다.
- 신규 등록263개=CSV122·문서29·그림112. 전체 등록{len(registry)}개={dict(counts)}. 전체 그림153개는50단계 원본 목록과 경로가 정확히 같으며 복제하지 않았다. 갤러리는12개씩 지연 요청하고 연구/보존 실행을 구분한다.
- 공통 사전{len(terms)}개(61개 추가). 원어·단어별 의미·정의·수식·근거 있는 예시·활용·해석·한계와 툴팁/클릭·키보드/화면 하단/사전 검색을 연결했다.
- 기존 DataTable, GraphDialog, CSV 다운로드, WebJobs, 결과 저장·실패 보호, AnalysisService.evaluate_forecast를 재사용했다. 임의 경로는 허용하지 않고 식별번호와 NULL·원정밀도 문자열을 보존한다. 비교 차이는Decimal로 계산한다.
- 대용량 상세는 자동 로딩하지 않는다. 모델·과거 평가 기준일 등 명시 조건과 서버 조회 한도를 적용한다. 서버 필터링에 원본 순차 스캔 시간이 들 수 있다.
- 현재 이력17개(과거 스냅샷6+웹11), 실제 원문 상태를 보존하여 성공/실패/중단을 구분한다. 미기록 모델 버전/입력 지문은 확인 불가이다. 조건 차이·부분 범위를 표시하고 오른쪽−왼쪽 차이를 성능 향상으로 단정하지 않는다. 비교CSV는 현재 페이지이며 전체 원문은 개별 표에서 받는다.

## 실행과 검증

- 신규 테스트16건 통과(40.169초), 최종 읽기/메타데이터 테스트15건 통과(7.551초).
- 기존 회귀:51단계32건,52단계26건,54단계16건,53단계 관련12건,기존 API35건 모두 통과. 각 로그를 보존했다.
- 실제 HTTP {len(http['checks'])}건 예상 상태 통과. 전체153 PNG 헤더/등록 경로/다운로드 헤더,16모델 원문 수치,필터된189예측행,대용량 무조건 조회 차단,기존 API/docs/redoc/openapi 및 실패 보호를 확인했다.
- 실제 브라우저:16개 모델 표·용어 모달·하단 설명·사전 검색·연구 메뉴·이력 비교·CSV·그림 확대/다운로드/분석 이동·시스템 상태 조회를 확인했다. 최종console error0. 상세 범위는 browser_validation_55.json.
- 웹 버튼 실제 실행: {http['research_evaluation_run_id']}, {http['research_evaluation_seconds']:.6f}초. 저장 TWO_STAGE_RF_HARD의2025-11-20 기준일27상품×7일189행을 기존 평가기로 재집계했다. 부분 실험이며 전체360기준일 성능과 구분한다. 모델 버전은 원본에 없어 미기록으로 저장하며 현재 운영 모델 버전을 임의로 넣지 않는다. 신규 예측·학습0회.
- WRONG_MODEL 의도 실패 {http['failure_run_id']}를 기록했고 이전 정상 결과의 해시는 유지됐다. 서버 재시작 후 성공 결과를 재조회했다.
- 최종 브라우저에서 발견한 시스템 메뉴의 직전 연구 출처 잔류를 초기화하도록 수정했고 재접속 후 확인했다.

## 34개 체크리스트와 제한

web_catalog_status_55.csv에34개 항목을 모두 대조했다. 분석 주제 저장 조회는34/34 연결되어 있으나, 이를 모든 원문 파일의 직접 등록이나 모든 재학습 기능 구현으로 해석하지 않는다. 55단계 대상 연구 원문은 모두 등록했다. 이전 단계에서 요약/최신 실행 스냅샷을 사용하여50단계의 특정 원문 경로를 직접 등록하지 않은 항목: {', '.join(unresolved)}. 정확한 원문 경로 목록을 체크리스트에 별도 열로 남겼다. 예: 원본 월별 두수 대신 기존 정리된 두수 자료, 재고 루트 결과 대신 최신 보존 실행 스냅샷이다. 이 범위를 새 연구나 이전 화면 일괄 재구현으로 확대하지 않았다.

일반 실행에 안전하게 추가 연결한 것은 저장 예측의 지표 재집계이다. 회귀 재적합·모델 학습·튜닝·부트스트랩 재실험·월별 재학습 연구는 별도 승인 대상으로 안내한다. 신규 웹 실행에 PNG가 없으면 저장 표 조회 그래프를 사용하며 다른 연구 그림을 그 실행 결과로 붙이지 않는다.

HARD의 모든 지표 우월성이나 통계적 확정성을 주장하지 않는다. HARD−RF-B MAE95%구간은−0.4679248506~0.0213412895kg으로0을 포함한다. 고정 주문 주기 모의 자료, 반복 탐색 평가 구간, 보조 두수 자료 의존, 농가 초기/실제 잔량·수령일 미확인 및 상대 재고의 운영 한계를 원문과 함께 표시한다. 현재 화면 조회는 연구를 다시 검증한 새 통계 실험이 아니다.

모든 그래프를 눈으로 개별 검수하거나 모바일 기기 전체를 실측하지 않았다. 기존10개 API/OpenAPI를 유지하며 분석 UI의 정적 자원은 로컬이다. 기존 Swagger의 외부 CDN 의존은 별도 사항으로 남긴다.

## 보존과 파일

기존{len(before['stat'])}개 파일의 size·mtime_ns, 코드/AGENTS {len(before['sha256'])}개 SHA256을 비교했다. 삭제0, 허용 밖 변경0. 원본/V2/V3/V4 Oracle CSV·기존 모델·연구 결과·보고서·ZIP·AGENTS는 보존했다. 대용량 기존 데이터 전체 해시 재계산을 했다고 주장하지 않는다. 기존 소스는 웹 연결17개 파일만 수정했다. 신규 성공/의도 실패 실행은별도 ID로 저장했다.

수정 목적: 등록 조회·연구 필터·무학습 평가 실행·조건 비교·공통 UI 및 용어 연결. 기존 JS 공통 모듈의 일부는 캐시 버전55 변경이다. 정확한 수정/신규 실행 파일:

{filelines}

완료 증거·체크리스트·보존 결과는본 폴더, 신규 검증 스크립트는 tests/stage55, 전체 경로·용량·SHA256은 output_manifest_55.csv에 기록한다. 모델 재학습,Oracle접속,56단계 작업은 수행하지 않았다.
'''
    (O/'web_implementation_report_55.md').write_text(report,encoding='utf-8')
    (O/'progress_55.md').write_text('55단계 완료. 연구7개 메뉴·이력/비교·153개 그래프 갤러리·시스템 연결. 신규16·최종15·기존121개 회귀 및 HTTP333건 통과. 브라우저 확인·34항목 대조·보존 검사 완료. 미구현/미검증 범위는완료 보고서에 명시. 56단계 미진행.\n',encoding='utf-8')
    manifest=[]
    targets={R/n for n in changed+newfiles}|set((R/'tests/stage55').glob('*.py'))|{p for p in O.iterdir() if p.is_file() and p.name!='output_manifest_55.csv'}
    for run in [http['research_evaluation_run_id'],http['failure_run_id']]:targets.update(p for p in (R/'data/processed_v4/web_runs_stage_53'/run).rglob('*') if p.is_file())
    for p in sorted(targets):manifest.append(dict(absolute_path=str(p),relative_path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    writecsv(O/'output_manifest_55.csv',manifest)
    print(json.dumps(dict(protection='PASS',checklist=34,terms=len(terms),registry=dict(counts),manifest=len(manifest)),ensure_ascii=False))
if __name__=='__main__':main()
