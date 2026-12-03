"""52단계 검증 증거와 보존 비교를 정리한다. 분석 실행 없음."""
import csv, hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'data/processed_v4/web_stage_52'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def writecsv(p, rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
allowed=set('''api/web_routes.py
feedforecast/web_result_store.py
web/templates/layout.html
web/static/css/app.css
web/static/js/app.js
web/static/js/components/common.js
web/static/js/components/glossary.js
web/static/js/components/graph.js
web/static/js/components/table.js
web/catalog/datasets.json
web/catalog/menus.json
web/glossary/terms_ko.json
tests/stage51/test_web.py'''.splitlines())
before=json.loads((OUT/'preservation_before_52.json').read_text(encoding='utf-8'))
changed=[];missing=[]
for rel,s in before['stat'].items():
    p=ROOT/rel
    if not p.exists():missing.append(rel);continue
    st=p.stat()
    if st.st_size!=s['bytes'] or st.st_mtime_ns!=s['mtime_ns']:changed.append(rel.replace('\\','/'))
unexpected=set(changed)-allowed
assert not missing and not unexpected,(missing,unexpected)
for rel,h in before['sha256'].items():
    if rel.replace('\\','/') not in allowed:assert sha(ROOT/rel)==h,rel
for name,n in [('tests_52.log',26),('shared_web_regression_52.log',32),('API_regression_52.log',35)]:
    text=(OUT/name).read_text(encoding='utf-8-sig');assert f'Ran {n} tests' in text and text.rstrip().endswith('OK'),name
http=json.loads((OUT/'http_validation_52.json').read_text(encoding='utf-8'))
assert len(http['checks'])==89 and all(c['passed'] for c in http['checks'])
protection={'baseline_files':len(before['stat']),'changed_existing_files':changed,'missing':missing,'unexpected_changes':sorted(unexpected),'method':'기존 파일 메타데이터와 대상 코드 SHA256 비교','passed':True}
protection['method']='전체 기존 파일 크기·mtime_ns 비교 및 기존 api/feedforecast/web·AGENTS의 비수정 파일 SHA256 비교. 대용량 파일 전체 내용 재해시 검증은 아님.'
(OUT/'preservation_after_52.json').write_text(json.dumps(protection,ensure_ascii=False,indent=2),encoding='utf-8')
with (ROOT/'data/processed_v4/web_stage_51/web_catalog_status_51.csv').open(encoding='utf-8-sig',newline='') as f: catalog=list(csv.DictReader(f))
for r in catalog:
    target=r['item_id'] in [f'A{i:03}' for i in range(2,12)]
    r['stage52_status']='저장 조회 화면 구현·검증 완료' if target else ('기존 대시보드 조회 범위·실행ID 표시 보완' if r['item_id']=='A001' else '51단계 상태 유지')
    r['stage52_verified_scope']='기존 표·원문·그림 및 별도 조회용 기술통계 / 용어 / 필터·CSV' if target else ('용어 61개·공통 회귀 검증' if r['menu_id']=='M20' else '기존 범위 유지')
    r['stage52_remaining']='새 분석·임의 기간 재집계 저장·일괄 실행은53단계 연결 대상. 회귀 재학습 없음.' if target else r['remaining']
writecsv(OUT/'web_catalog_status_52.csv',catalog)
browser={'method':'실제 in-app browser 수동 UI 조작 및 DOM·콘솔 확인','passed':['5개 메뉴 이동','일/월/연 표와 실제 SVG','MA7/14/30 확대','상관 산점도1826점','농가270조합 및 사업자·상품·농가 필터','두수1800행 원본월·이동일 표시','저장 회귀36행','기존 PNG 대표 그림·확대','CSV 실제 다운로드','본문 툴팁·클릭 상세·키보드·하단·전체 사전 검색','원문 텍스트 보존 및 용어 연결','전체3사업자27상품3막대·부분상품2740.29·초기화','그래프 확대 캡션 범위·기준일·실행ID','콘솔 오류 없음'],'limitations':['28개 PNG 전부를 개별 육안 검사하지 않음','과거 사용자 브라우저의 확장 프로그램 영향 확인 불가','OS 인터넷 연결 차단 실험은 미수행; 로컬 자원 구조·CSP 확인']}
(OUT/'browser_validation_52.json').write_text(json.dumps(browser,ensure_ascii=False,indent=2),encoding='utf-8')
new_runtime=['feedforecast/basic_web_analysis.py','web/static/js/basic.js','web/catalog/basic_pages.json']
report='''# 52단계 기초 통계·농가 분석 웹 구현

M02~M06 5개 화면, 50단계 체크리스트 A002~A011 10개 항목의 저장 결과 조회를 구현했다. 52단계에서 종료한다.

## 연결 범위

|메뉴|실제 연결 내용|
|---|---|
|M02|V2 원본 안내·V3/V4 설명서, 검증·빈 테이블·상품 대응·배분/발주 정책|
|M03|V4 일별 확정 주문 및 월별·연도별 합계·요일 패턴|
|M04|평균·표본분산·표준편차·변동계수·무주문일|
|M05|동일 사업자 상품간 상관·산점도·MA7/14/30, 기존 연구 그림|
|M06|농가별 전체/성장단계 두수·주문 주기/수량·소비량·기존 회귀 결과와 한계|

등록 자료는 CSV18개(기존8+새 조회표10), 기존 원문15개, 기존PNG28개다. 기존 파일51개와 새 조회표10개를 연결했다. 원그림을 재생성하지 않았다. 기존 로그에 없는 분산 등은 별도 경량 조회표로만 보완했다. 조회표 생성 코드는 tests/stage52/build_views.py이며 서버 진입 시 실행되지 않는다. 기존 연구 실행기·모델 학습은 호출하지 않았다. 연결별 정확한 경로는 web/catalog/basic_pages.json, datasets.json 및 view_lineage_52.json에 기록했다.

## 공통 기능과 정확성

51단계 DataTable에 선택적 prefix를 추가해 표·검색·정렬·페이지·필터·CSV를 재사용했다. GraphViewer 확대와 실제 SVG 선/산점도, 공통 용어 모듈·상태 모듈을 재사용했다. 추가43개·전체61개 용어를 단일 사전에서 관리한다. 표 머리글·화면 제목·본문·원문에 용어를 연결하고 마우스/키보드/클릭·터치, 하단 상세, 전체 사전 검색을 제공한다. 원문은 text node로 안전하게 표시한다.

식별자는 문자열, NULL은 —, 계산값과 표시 반올림을 구분한다. CSV는 원정밀도다. 로그 추출 회귀값은 원로그4자리 정밀도이며 재추정값이 아니다. V3/V4 버전 배지·자료 경로를 구분한다. 전체기간 기술통계와 학습기간 전용 계수는 별도 자료다. 분산은 ddof=1, 소비 누락일은0으로 넣지 않으며 MA 초기기간은NULL이다. 두수는 원본월 시작일+1421일, 보수적 이용가능일은 다음 원본월 시작일+1421일이라는 가정이다. 실제 공개일을 확인한 것은 아니다. 월·연 정적 표 날짜 필터는 버킷 시작일 기준이며 부분 달/해를 명시했다. 정적 전체기간 요약의 미지원 기간 필터는 비활성/400 처리한다.

등록 자료만 읽는 GET 화면/원문/조회 그래프 경로를 추가했다. 표는 최대100행 페이지, 그래프는 최대2000점으로 제한하며 대용량 전체를 브라우저에 전달하지 않는다. 현재 입력 전체 해시를 매번 대조하지 않으므로 저장표의 최신성을 확인 불가로 표시한다. JS 모듈 갱신 시 이전 브라우저 캐시가 남는 현상을 확인해 버전 쿼리와 static no-cache를 적용했다.

## 대시보드 2740.29kg 조사

현재 저장 이력에서 사업자1·상품1 필터로 2740.29kg이 재현된다. 사업자1 전체9상품은99798.28kg, 전체3사업자27상품은282379.09kg이다. 기존 합산 계산은 유지했다. 과거 사용자 화면의 실제 필터·확장 상태는 확인할 수 없어 원인을 단정하지 않는다. 적용 범위·미적용 조건·기준일·예측/재고 실행ID를 화면과 확대 그래프 캡션에 표시했다. 예측 실행ID는 forecast_20261127T150809_457c7484, 재고 실행ID는20261127T160036_1cf964b2, 기준일은2026-11-21이다. 정상 브라우저에서 흰 배경과 어두운 글자가 읽히고 전체3개 막대가 표시된다. 확장 프로그램 영향은 확인 불가다.

## 실제 검증

- 신규26개, 기존 공통웹32개, 기존 API35개 테스트 통과.
- run_api.py 실제 서버에 HTTP89건 전부 통과. 기존 OpenAPI 계약과 Swagger/ReDoc 유지.
- 실제 브라우저에서 메뉴·표·검색·복합 필터·CSV 다운로드·실제 그래프·확대·기존 PNG 대표 그림·3가지 용어 기능·전체/부분 대시보드 확인. 콘솔 오류 없음.
- 신규 분석·학습 진입을 테스트에서 차단해 조회 경로의 미실행 확인. 별도 연구 전체 재실행 없음.
- 기존 파일 보존 비교 통과. 크기·mtime_ns와 대상 코드 SHA256 방식이며 모든 대용량 파일의 내용 해시를 다시 계산한 것은 아니다. 기존 데이터·모델·보고서·ZIP 및 AGENTS는 변경 없음.
- 검증용 서버는 종료했다. 사용자는 기존 run_api.py로 http://127.0.0.1:8000/ 에 접속할 수 있다.

## 미연결 및 제한

신규 분석·일괄 실행·임의 기간 재집계/새 이력 저장은53단계 연결 대상으로 명시하고 비활성 상태를 유지한다. 자동 재학습이나 가짜 성공 응답은 없다. 과거 회귀/모의 고정 주문 주기 결과는 인과관계·현장 성능을 보장하지 않는다. 별도 학습 승인 없이 회귀 재적합을 실행하지 않았다. 다른 예측·재고 상세 메뉴는51단계 상태를 유지한다. 53단계 작업은 수행하지 않았다.

## 변경 파일

'''
report+='\n'.join(f'- `{ROOT/p}`' for p in sorted(allowed))+ '\n\n신규 실행 모듈:\n'+'\n'.join(f'- `{ROOT/p}`' for p in new_runtime)
report+='\n\nweb_result_store는 조회 범위/자료 메타데이터, web_routes는 허용목록 GET/캐시, basic 모듈·카탈로그는 화면 연결, 공통JS/CSS/HTML은 재사용·가독성·용어 연결을 위한 수정이다. stage51 테스트는 사전18개 고정 개수 대신 기존18개 필수ID 보존을 검증하도록 변경했다. 신규 도구/검증 스크립트는 tests/stage52에 있다. 산출물은 본 보고서와 같은 폴더의 manifest로 확인한다.\n'
(OUT/'web_implementation_report_52.md').write_text(report,encoding='utf-8')
(OUT/'progress_52.md').write_text('# 52단계 완료\n\nM02~M06·10항목 완료. 신규26/공통32/API35·실제HTTP89 통과. 실제 브라우저와 보존 검증 완료. 검증 서버 종료.\n신규 실행·일괄 실행·이력 저장은53단계 미연결 범위이며 이번에는 진행하지 않음. 상세는 web_implementation_report_52.md 및 web_catalog_status_52.csv 참조.\n',encoding='utf-8')
paths={ROOT/p for p in allowed}|{ROOT/p for p in new_runtime}|set((ROOT/'tests/stage52').glob('*.py'))|{p for p in OUT.rglob('*') if p.is_file() and p.name!='output_manifest_52.csv'}
writecsv(OUT/'output_manifest_52.csv',[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(paths)])
print(json.dumps({'protection':protection,'catalog_items':len(catalog),'manifest_files':len(paths)},ensure_ascii=False,indent=2))
