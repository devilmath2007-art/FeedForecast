"""51단계의 실제 검증 결과와 재개 가능한 완료 상태 기록. 분석은 실행하지 않는다."""
import csv,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/web_stage_51'
def readcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def rows(name,data):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def save(name,data):(OUT/name).write_text(data.strip()+'\n' if isinstance(data,str) else json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    for file,n in [('web_tests_51.log',32),('api_regression_51.log',35)]:
        text=(OUT/file).read_text(encoding='utf-8');assert f'Ran {n} tests' in text and text.rstrip().endswith('OK')
    http=json.loads((OUT/'http_validation_51.json').read_text(encoding='utf-8'));assert all(c['passed'] for c in http['checks'])
    before=json.loads((OUT/'preservation_before_51.json').read_text(encoding='utf-8'));changed=[];missing=[]
    for name,stat in before['stat'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif p.stat().st_size!=stat['bytes'] or p.stat().st_mtime_ns!=stat['mtime_ns']:changed.append(name)
    assert changed==['api\\main.py'] and not missing,(changed,missing)
    hashchanged=[name for name,h in before['sha256'].items() if digest(ROOT/name)!=h]
    assert hashchanged==['api\\main.py'],hashchanged
    preserve=dict(baseline_files=len(before['stat']),authorized_modified_files=changed,unexpected_changes=[],missing=missing,unchanged_stat_files=len(before['stat'])-1,focused_sha256_files=len(before['sha256']),focused_sha256_changes=hashchanged,full_large_data_hash_recomputed=False)
    save('preservation_after_51.json',preserve)
    browser=[
      ('initial_dashboard','실제 run_api.py 서버에서 카드·소수점/천 단위·기준일/모델·출처 표시'),
      ('pagination','27행의 2페이지에서7행 표시 확인'),
      ('search','배합사료 검색9행 확인'),
      ('graph_zoom','실제 사업자별 SVG 모달과125% 확대 확인'),
      ('registered_png','기존 PNG 원본 모달과등록된 로컬PNG 요청 확인'),
      ('term_click','수요 예측 클릭으로 단어별 의미·정의·수식·활용·한계 표시'),
      ('keyboard_tooltip','키보드 포커스에서 툴팁, Enter로 용어 모달 확인'),
      ('screen_terms','화면 하단 details 펼침에서 같은 단일 사전 설명 확인'),
      ('dictionary','전체 사전에서 MAE 검색1개 확인'),
      ('navigation','21개 메뉴 존재, M07 이동 시 준비 중 안내 확인'),
      ('menu_collapse','영역별 메뉴 접기/펼치기 확인'),
      ('business_filter','사업자2 필터9행과그래프1개 막대 확인'),
      ('combined_filters','사업자2·농가11·상품10·2026-11-23 조건의1행 확인'),
      ('download','브라우저에서 forecast_weekly.csv 실제 다운로드 확인'),
      ('new_run_unconnected','신규 분석 안내 표시, 일괄 실행 버튼 disabled 확인'),
      ('responsive','390×844 viewport에서 실제 clientWidth375, pageWidth375, 메뉴 열기/사전 이동 확인'),
      ('failure_recovery','역순 기간의 서버 오류 안내·조회 실패·요약 수치 제거, 초기화 후 복구 확인'),
      ('local_assets','실제 문서 script/CSS가127.0.0.1 자원임을 확인'),
      ('console','성공 동작 및 의도한 오류/복구 후 브라우저 error 로그0 확인')]
    save('browser_validation_51.json',dict(method='실제 in-app browser, CUA/Playwright UI 조작과DOM/스크린샷 관찰',checks=[dict(name=n,observation=d,status='PASS') for n,d in browser],OS_internet_disconnected=False,physical_touch_device_test=False,mouse_hover_exercised=False,tooltip_focus_and_click_exercised=True,viewport_override_reset=True))
    old=readcsv(ROOT/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv');status=[]
    for r in old:
        menu=r['menu_id'];r=dict(r)
        r['stage50_implementation_status']=r.pop('implementation_status');r['stage50_implemented_verified']=r.pop('implemented_verified')
        r['stage51_status']='대시보드 저장 조회·공통 모듈 구현 / 신규 분석 실행 미연결' if menu=='M01' else '공통 용어 사전·주요18개 용어 구현 / 추가 용어 후속' if menu=='M20' else '공통 상단 저장 정보 구현 / 전용 시스템 화면 준비 중' if menu=='M21' else '공통 메뉴 이동 구현 / 개별 분석 화면 준비 중'
        r['stage51_verified_scope']='웹32개·실제HTTP·브라우저 확인' if menu in ['M01','M20'] else '메뉴 등록·준비 중 안내. 개별 분석 기능 미검증/미구현'
        r['remaining']='실제 분석·일괄 실행·이력 저장은 후속 단계. 학습 자동 실행 없음' if menu=='M01' else '후속 분석 화면에 필요한 용어 추가' if menu=='M20' else '52단계 이후 별도 승인 범위에서 화면 연결'
        status.append(r)
    rows('web_catalog_status_51.csv',status)
    dashboard=json.loads((OUT/'dashboard_http_51.json').read_text(encoding='utf-8'));m=dashboard['metrics']
    files=[ROOT/'api/main.py',ROOT/'api/web_routes.py',ROOT/'feedforecast/web_result_store.py']+sorted(p for p in (ROOT/'web').rglob('*') if p.is_file())
    source_list='\n'.join('- `'+str(p)+'`' for p in files)
    metrics='\n'.join('| '+k+' | '+str(v)+' |' for k,v in m.items())
    save('web_implementation_report_51.md',f'''# FeedForecast — 51단계 공통 웹·대시보드 구현

기존 FastAPI 한 서버에서 `/` 웹 화면을 제공한다.51단계의 공통 모듈, 저장 결과 기반 종합 대시보드와 주요 용어 사전까지 구현했다. 실제 신규 분석/일괄 분석/이력 저장과19개 나머지 메뉴의 전용 화면은 준비 중으로 표시한다.52단계 이후는 진행하지 않았다.

## 실행과 구현 파일

프로젝트 폴더에서 기존 Python 환경으로 `python -B -X utf8 run_api.py`를 실행하면 `http://127.0.0.1:8000/`에 접속한다. 다른 작업 디렉터리에서는 인터프리터와 run_api.py의 본인 복사본 전체 경로를 지정할 수 있다. 별도 프런트 서버·Spring·React·CDN·새 라이브러리는 도입하지 않았다. 검증용 서버(PID27104)는 확인 후 종료했으므로 직접 실행하면 된다. 종료는 자신이 실행한 콘솔의 Ctrl+C다.

기존 코드 수정은 api/main.py의 웹 연결2줄뿐이다. 신규 구현 및 공통 모듈:

{source_list}

화면은 왼쪽21메뉴·그룹 접기, 상단 저장 자료 버전/기준일/모델/분석 상태, 중앙 조건/7개 카드/그래프/상세 표/해석, 하단 용어로 구성한다. 흰색·연한 회색과 남색·파란색을 사용한다. 좁은 화면은 메뉴 서랍과 단일 열로 전환하고 표만 내부 가로 스크롤한다.

## 실제 저장 값과 조회 계약

다음은 실제HTTP 응답의 원정밀도 값이며 화면은 표시용으로 반올림한다. 수치를 화면 코드에 넣지 않았다.

| 항목 | 저장 CSV 합계/값 |
|---|---|
{metrics}

기준일 `{dashboard['forecast_base_date']}`, 예측 `{dashboard['forecast_from']}~{dashboard['forecast_to']}`, 학습 종료 `{dashboard['training_to']}`. 동일 버전·기준일과 상품 범위를 확인하고 BASE 행만 집계한다. Decimal로 저장 문자열을 합산하며 화면량을 재계산 입력으로 쓰지 않는다. 비교는 기존 latest_run의 수량과1e-7kg 이내, 위험표의 미달/부족 개수·최초일은 원문과 일치했다. 부동소수 CSV 원문의 끝자리와 표시2자리의 차이는 보존한다.

사업자/상품은 요약·그래프·표에 적용한다. 농가/기간은 지원하는 상세 표에만 적용하고 화면에 범위를 명시한다. 전체7일 예측에서 하루를 필터링해도 요약의7일 정의를 바꾸지 않는다. 자료 기준일 다음 날과 실제 달력 내일(KST)을 따로 표시한다. 현재 입력 전체 해시를 재검증하지 않았으므로 최신성은 확인 불가로 표시하고 활성 모델 버전 동일/변경만 작은 포인터로 비교한다.

신규 웹 GET은 `/web-api/config`, `/web-api/dashboard`, `/web-api/table/{{dataset_id}}`, `/web-api/download/{{dataset_id}}`, `/web-api/graph/{{graph_id}}`다. 기존 API10개·Swagger·ReDoc·OpenAPI를 보존하고 웹 경로는 분석 OpenAPI에서 제외했다. dataset/graph ID는 등록 목록만 허용한다. 현재 registry는 대시보드/필터용9CSV+1PNG에 한정한다. 임의 파일 경로, 상위 경로/Windows 절대경로, 프로젝트 밖 symlink 결과를 거부하며 파일 누락 때 원본 프로젝트로 우회하지 않는다. 과거 pointer의 절대경로는 현재 root의 runs/version/base/run명으로만 재해석한다.

등록 CSV는 사용자가 해당 표를 요청할 때만 읽고 서버에서 검색·정렬·필터·페이지 처리한다. 페이지는 최대100행이다. 서버 메모리 보호를 위해 등록 자료20MiB/5만행 제한을 둔다. 미래의 대용량 연구 상세표는 전용 streaming/index reader를 연결해야 하며 현재 등록/노출하지 않았다. 제한을 넘으면413 안내하며 축소 샘플을 전체 결과처럼 반환하지 않는다. 브라우저에 전체 연구 CSV나 모델/npy를 전달하지 않는다.

정수 ID·사업자번호는 JSON/JS에서 문자열로 유지하고 ID 정렬은 서버 Decimal을 사용한다. NULL은 —, 실제0은0.00으로 구분한다. CSV는 필터 결과 전체와 원정밀도/원문 문자열을 UTF-8 BOM으로 다운로드한다. Excel의 자동 숫자 추론은 별도이므로 텍스트 열 가져오기를 안내한다. 등록 원본 데이터의 수식 같은 문자열을 Excel이 실행할 수 있는 정책은 외부 실자료 연결 전에 별도 안전 다운로드 규약 검토가 필요하며 원본을 수정하지 않았다.

공통 그래프는 실제 저장 주간 CSV에서 사업자별 SVG를 만들고 축/단위/범례·확대 모달·배율을 제공한다. 등록된 기존 PNG도 원본 조건/현재 필터 미반영을 명시하고 확대한다. 공통 표는 컬럼별 정렬·검색·페이지·사업자/상품/농가/기간·CSV·누락/오류 처리를 제공한다. 신규 실행 선택 화면은 준비 중 설명과 비활성 개별/일괄 버튼만 제공하고 가짜 성공/진행률을 반환하지 않는다. 진행 상태·경과 시간·완료/실패 모듈은 현재 실제 저장 조회에 사용하며 실제 분석 작업 연결은 후속 범위다.

## 공통 용어

단일 terms_ko.json의18개 용어를 tooltip·클릭/키보드 모달·화면 하단·전체 검색에서 재사용한다. 영어 원어·단어별 뜻·한글·정의·수식·계산예시·활용·해석·한계·근거를 관리한다. 대시보드 수요/가용/안전/미충족/부분발주/기준일/kg, MA7/14/30·MAE/RMSE/Bias/WAPE·Random Forest·TWO_STAGE_RF_HARD·NULL을 연결했다. 계산 설명 예시는 기존38단계 보고서의 수식 예시를 인용해 프로젝트 실측값과 구분했다. 표 제목/모델 정보에도 도움말을 연결하며 이후 화면의 나머지 용어는 추가해야 한다.

## 실제 검증 결과

- 신규 웹 단위/경계32개 PASS:7개 분석 메서드와 _legacy.operational을 호출 차단한 상태에서 웹 조회 전 경로를 검사했다. 해당 호출0, 모델 로딩0, 기존 Resources의 데이터 bundle 미로딩을 확인했다.
- 기존 API 회귀35개 PASS. 기존 OpenAPI JSON 완전 동일. 기존 전체 연구/15표 분석 재실행은 하지 않았다.
- 실제 run_api.py 소켓HTTP22개 PASS: 웹/표/CSV/PNG/상태/Swagger/ReDoc/OpenAPI와 미등록 자료 거부. 기존4개 GET 정상, 기존6개 POST는 body 미제공422로 경로/계약만 확인했다. 성공 수요 예측/통합 분석은 호출하지 않았다. 기존46·47의 양수 분석 회귀 근거를 재사용한다.
- Node JS 문법 검사와19자리 ID/앞자리0/NULL/0 표시 검증 PASS.
- 실제 브라우저19개 관찰 PASS: 표 검색9행/2페이지7행, 사업자2의9행과 막대1개, 농가/상품/하루 조합1행, CSV 실제 다운로드, SVG125% 확대/원본PNG, 메뉴21개/접기/준비 중 안내, 용어 클릭·키보드 tooltip/모달·하단·MAE 검색, 작은 viewport375px에서 전체 pageWidth375px, 신규실행 비활성, 오류/복구. 초기 모바일 가로 넘침을 공통 CSS에서 보완해 재확인했다.

실제 마우스 hover 조작과 물리 터치 장비는 별도 미검증이며 동일 tooltip 표시 함수의 focus/click은 실제 확인했다. 브라우저 성공 동작·의도한 오류/복구 후 error 로그는0이었다. UI의 JS/CSS·글꼴·PNG·수식은 로컬/기본 자원이고 CSP도 self로 제한한다. OS 인터넷을 실제 끊는 시험은 하지 않았으므로 완전한 네트워크 단절 실증과 구분한다. 기존 Swagger/ReDoc는 프레임워크의 외부CDN 자원이 있어 해당 문서 UI의 완전 오프라인은 이번 공통 웹 보증에 포함하지 않는다. 이들 기능의 기존 경로는 유지한다.

## 보존·체크리스트·남은 범위

기존{len(before['stat'])}개 파일 중 승인된 api/main.py 하나만 변경됐다. 나머지{len(before['stat'])-1}개는 크기/mtime 동일, 누락0이다. 운영 코드·AGENTS.md의 SHA256도 승인된 main.py 외에는 동일하다. 데이터·모델·과거 보고서·ZIP·50단계 체크리스트를 수정하지 않았다. 대용량 데이터/모델 전체 해시를 이번에 다시 계산한 보증은 아니다.

50단계34개 분석 항목의 ID를 유지한 **web_catalog_status_51.csv**에서 대시보드 저장 조회, 주요 용어 사전과 나머지 미구현을 구분했다. 다른19개 메뉴는 이동/준비 중 안내만 구현했으며 연구 상세 화면이 완료됐다고 표시하지 않았다. 원래50단계 CSV는 보존했다.

52단계 연결을 위한 공통 기반은 준비됐다. 이후 분석별 상세표/그래프·용어 추가, 대용량 reader, 실제 개별/일괄 분석 실행 조정, 새 이력 저장·조회/작업 상태가 남아 있다.52단계를 실행하거나 외부 Oracle·인증/권한·운영 모델 학습을 추가하지 않았다. 다음 작업은 별도 사용자 지시에 따른다.
''')
    save('progress_51.md','''# 51단계 진행 기록

상태: 51단계 완료·종료. 상세 근거는 web_implementation_report_51.md.

완료: api/main.py 웹 연결, api/web_routes.py, feedforecast/web_result_store.py, web/templates·static·catalog·glossary 전체. 공통21메뉴·대시보드·표/그래프/용어18개.
검증: 웹32/기존API35/실제HTTP22 통과. 브라우저19개 관찰, Node 문법/문자열 정밀도 확인. 보호된 기존 파일은 승인 main.py 외 변경/누락 없음.
검증용 run_api.py 서버는 종료. 사용자는 기존 Python 환경에서 run_api.py를 실행해127.0.0.1:8000에 접속.
남은 작업: 나머지19개 화면, 실제 분석/일괄 실행/이력 저장, 대용량 상세조회, 추가 용어. 이는 후속 별도 범위이며51단계 미완료 작업으로 숨기지 않음.
제한: OS 네트워크 단절·실물 터치·마우스 hover 직접 조작 미검증. 로컬 자원/CSP·키보드 tooltip·클릭·좁은 viewport는 확인.
52단계 이후·재학습·Oracle 연결·기존 연구 재실행을 하지 않음.
''')
    paths=sorted(files+list((ROOT/'tests/stage51').glob('*.py'))+[p for p in OUT.rglob('*') if p.is_file() and p.name!='output_manifest_51.csv'])
    rows('output_manifest_51.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=digest(p)) for p in paths])
    print(json.dumps(dict(web_tests=32,API_regression_tests=35,actual_HTTP_checks=http['passed'],browser_observations=len(browser),preservation=preserve,files_in_manifest=len(paths)),ensure_ascii=False))
if __name__=='__main__':main()
