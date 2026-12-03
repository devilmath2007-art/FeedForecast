"""최종 증거·제출 제한·57단계 선행 조건을 한 보고서로 정리한다."""
import json,csv,hashlib,re
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_56'
def load(n):return json.loads((O/n).read_text(encoding='utf-8'))
def dump(n,x):(O/n).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(n,rows):
    with (O/n).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    b=load('preservation_before_56.json');changes=[];missing=[]
    for n,s in b['stat'].items():
        p=R/n
        if not p.is_file():missing.append(n)
        elif (p.stat().st_size,p.stat().st_mtime_ns)!=(s['bytes'],s['mtime_ns']):changes.append(n)
    allowed={'feedforecast/web_result_store.py','web/catalog/datasets.json','web/catalog/basic_pages.json','web/catalog/research_pages.json','web/static/js/app.js','web/static/js/basic.js','web/static/js/history.js','tests/stage52/test_basic_web.py'}
    assert not missing and not set(changes)-allowed,(missing,set(changes)-allowed)
    for n,h in b['sha256'].items():
        if n not in allowed:assert sha(R/n)==h,n
    dump('preservation_after_56.json',dict(passed=True,baseline_files=len(b['stat']),baseline_code_hashes=len(b['sha256']),changed=changes,missing=missing,unexpected_changes=[],method='기존 파일 size/mtime_ns 대조, 비수정 코드·AGENTS SHA256 대조. 독립 복사 대상605개 파일은 원본/복사본 SHA256 대조. 대용량 프로젝트 전체 해시 재계산은 미수행.'))
    h=load('http_integration_56.json');assert h['all_passed'] and all(x['passed'] for x in h['checks'])
    for name,n in [('regression_51_56.log',32),('regression_52_56.log',26),('regression_55_56.log',15)]:
        text=(O/name).read_text(encoding='utf-8-sig');assert f'Ran {n} tests' in text and text.rstrip().endswith('OK')
    for n in ['portable_access_first_56.json','portable_access_restart_56.json']:
        a=load(n);assert not a['original_access_attempts'] and not a['external_network_attempts']
    portable=load('portable_state_56.json');deps=load('launch_requirements_56.json');restart=load('restart_validation_56.json');assert restart['passed']
    browser=dict(method='실제 in-app browser에서 독립 복사본 HTTP 조작',url='http://127.0.0.1:8126/',menus=[f'M{i:02}' for i in range(1,22)],checks=[
        '21개 메뉴 실제 클릭·화면 제목·자료 조회·오류 없음',
        '직접M06진입 상단 기본 저장 버전/기준일 표시',
        '보완 원본 두수 표 F001 검색60행·원문 CSV 다운로드',
        'M07 주문 주기 원문 선택·2025-11-20기준270행',
        '이력 FAILED필터 상세 동기화·결과 숨김·검색없음 초기화',
        '대시보드 전체3사업자/27상품·그래프 확대·흰색 배경/한글 가독성',
        'NO_FUTURE_RECEIPTS 적용 후 입고0·부족18개·미충족49261.98kg·최종발주NULL',
        '명시 버튼 data_check 실제RUNNING·중복 버튼 비활성·완료/소요/저장표',
        '사전WAPE검색1개·MAE키보드상세·포커스요약툴팁·화면하단설명',
        '갤러리153개·12개 지연 미리보기·PNG확대·원본 다운로드',
        '서버재시작 후 신규COMPLETED이력/저장표 조회',
        '이력 비교 모델버전 차이 경고·조건변경 후 이전비교/CSV비활성',
        '최종브라우저console error0'],
        scope_limitations=['153개 PNG 모두의 시각적 개별 검수는 미수행(전체파일HTTP접근/서명/다운로드확인)','모바일/태블릿 실물 기기와 모든165개 용어의 개별 터치 검수는 미수행','OS전체 네트워크를 끊은 시험은 미수행. 서버외부연결차단+CSP/로컬자원/브라우저콘솔 확인','실제 다른 컴퓨터·새 Python환경·다른OS 미검증'])
    dump('browser_validation_56.json',browser)
    issues=[
        dict(id='W56-01',problem='일부 연구 주제를 요약으로만 연결',cause='기존 화면 전처리 요약/최신 실행 스냅샷 우선 선택. 원문 직접 등록 범위 제한',resolution='서로 다른 의미의 원문6개 연결;16종 재고/발주 원문은 스냅샷과SHA256동일 확인',status='해결',verification='source_mapping_audit_56.csv·HTTP·M06/M07 브라우저'),
        dict(id='W56-02',problem='이력 상태/검색 필터 변경 후 이전 상세 잔류',cause='목록만 갱신하고 자동 선택된 실행 상세를 다시 읽지 않음',resolution='선택 변경 재조회·빈검색 초기화·비동기 선택 일치 확인·그래프 초기화',status='해결',verification='FAILED상세·검색0·재시작 브라우저'),
        dict(id='W56-03',problem='이력 비교 조건 변경 후 이전 차이/CSV 잔류',cause='비교결과캐시를 조건/표 변경 때 무효화하지 않음',resolution='기존비교초기화·재비교안내·CSV비활성·비동기선택 확인',status='해결',verification='브라우저조건변경·이전비교소거/다운로드비활성'),
        dict(id='W56-04',problem='연구 메뉴 직접 진입 시 상단 확인중 표시 지속',cause='대시보드 조회에서만 공통 상단 메타데이터 설정',resolution='config에서작은저장포인터기반기본정보제공;화면별조건과구분',status='해결',verification='직접M06진입브라우저·기존웹32테스트·configHTTP')]
    write('web_issue_resolution_56.csv',issues)
    codepaths='\n'.join('- `'+str(R/n)+'`' for n in changes)
    direct='\n'.join(f'| {n} | {deps["versions"][n]} |' for n in deps['direct'])
    runseconds=h['browser_run_seconds']
    report=f'''# FeedForecast 56단계 최종 웹 통합 검증

## 최종 판정과 구현 현황

승인된 내부 V4 모의 자료의 로컬 웹 범위에서 최종 통합 검증을 완료했다. 21개 메뉴, 34개 분석 주제, 기존 PNG153개, 공통 용어165개를 확인했다. 이는 모든 연구의 재실행·운영 발주 정책 확정·실제 다른 컴퓨터 배포 검증 완료라는 뜻이 아니다. 57단계 BAT는 만들지 않았다.

기존51~55단계 FastAPI·조회 표·그래프·용어·WebJobs/저장/이력 구조를 재사용했다. 연구나 모델을 재작성·재학습·튜닝하지 않았다. 기존 OpenAPI10개 API 계약과 실제 응답 구조를 유지한다. 메뉴별 구현·자료 대응은 web_catalog_status_56.csv의34행으로 대조했다.

### 이전 요약·스냅샷 연결의 이유와 누락 확인

기존 화면은 초기 대용량 로딩을 피하려고 전처리 요약을 사용했고, 재고·발주는 version/base/run별 불변 최신 실행 디렉터리를 사용했다. 원본 경로 문자열이 다르다는 이유만으로 내용이 다르다고 판단하지 않았다.

- 50단계 목록의 총394개 자료 참조(중복 참조 포함)를 원문 직접 등록 또는 파일SHA256동일 스냅샷에 대응했다. 미대응0이다.
- 재고·위험·발주16종 원문은 등록된 스냅샷과 내용이 동일했다. 물리 복제·중복 등록·파일 삭제 없이 기존 등록을 유지했다.
- 요약과 의미가 다른6개 원문을 추가 연결했다: 농가·상품·과거 기준일별 farm_cycle_statistics_v4.csv(M07), 원본 farm_monthly_herd.csv·stage_profiles.csv, extended_herd_availability_v4.csv, farm_herd_coefficient_training_audit_v4.csv(M06), 과거45단계 API연동 안내(M21).
- 원본2018년 월/F001코드와 V4날짜/농가ID를 혼용하지 않도록 버전을 표시하고 지원하지 않는 숫자 농가 필터를 비활성화했다. 1,421일 이동 근거/학습 감사는 원문 그대로 조회한다. 원본 생성계수와 관측자료 학습계수도 구분한다.
- 약21MB 주문주기 상세는 사용자 선택한 과거 기준일 등 조건으로만 서버에서 읽으며 초기 전체 로딩/브라우저 전송을 하지 않는다. 새로운 계수나 그래프를 만들지 않았다.

전체 등록은379개(CSV176·문서50·PNG153), 용어는165개로 유지된다. 의미 있는 낮은 성능·악화·불확실성 결과를 삭제하지 않았다.

## 발견 문제와 최소 수정

web_issue_resolution_56.csv에4개 문제를 기록했다. 원문 보완 외에 이력 필터가 목록만 바꿔 이전 상세를 남기던 문제, 비교 조건이 바뀌어도 이전 차이/CSV를 유지하던 문제, 연구 메뉴로 직접 접속하면 상단이 계속 확인중이던 문제를 수정했다. 선택값과 비동기 응답이 다르면 반영하지 않고, 저장 결과·PNG는 변경하지 않는다. 원문 전환 때 기존 통계 그래프를 잘못 대응시키지 않도록 보완 원문은 새 그래프 없이 표로 표시한다.

수정한 정확한 파일:

{codepaths}

기존52단계 테스트의61개 고정 목록은52단계 원래 자료만 검증하도록 범위를 명확히 했고,56단계 보완 자료6개는 신규 통합 검사로 확인했다. 테스트를 삭제하거나 실패를 숨기지 않았다.

## 최종 검증 결과

| 검증 | 결과/범위 |
|---|---|
| 실제 복사본 HTTP |208요청 예상상태 통과|
| 연결/해시/용어/HTTP/단계일관성 |1,184체크 통과; endpoint수와 다름|
| 수정 영향 회귀 |51단계32개 +52단계26개 +55단계조회15개 =73개 통과|
| 실제 브라우저 |21개 메뉴 클릭, 표/검색/CSV, 전체/부분, 원본PNG/확대, 시나리오, 용어3기능, 실행/이력/재시작/비교 확인|
| 기존 그래프 |153개 전부HTTP서명·접근·attachment 확인; 원본 경로 유지|
| 기존 API |실제OpenAPI45기준 완전동일,health/status/models/docs/redoc확인; 기존35테스트 증거 재사용|
| 예측→재고→위험→발주 |V4·2026-11-21·tsrfh_20261120_20261127T150105_ffd792f4 및 예측참조ID일치|
| 전체/부분 |전체3사업자/27상품과 기존 부분실행을 명시 구분; 일반조회로실행생성없음|
| 실행/저장 |복사본의 data_check 명시 실행 {runseconds:.6f}초;RUNNING버튼비활성·COMPLETED·별도저장·재시작재조회통과|
| 경로/오프라인 구조 |다른공백경로·외부cwd·-I/-B새프로세스·원본접근/외부연결차단 통과|
| 최종콘솔 |error0|

15.83초는 입력 확인·대기·검사·저장 포함 WebJobs 실제 경과이다. 원 연구/모델 학습/신규 예측 계산은0회다. 실행ID는 a0c0508b1075416c93b72e4b72db5a0d이며 시험 복사본에만 저장했다. 원 프로젝트의 기존 이력은 변경하지 않았다. 실제 새 운영 예측·재고 계산은53/54단계의 버튼 실행·중복방지·실패보호 증거를 재사용했다. 이번에는 변경된 조회 연결·저장 경계·단계간 참조를 중심으로 검증했다.

대시보드 주간 합계282379.0894902978267kg과 농가 합계282379.089490297821120kg의 차이는5.58×10⁻¹²kg이다. 기존 회귀의 절대허용오차10⁻⁷kg 이내이며 화면2자리 표시는 같다. 내부 원문은 변경하지 않았고 CSV 원정밀도·식별번호 원문·NULL은 유지한다. 원본F001검색/CSV60행과 기존19자리ID·NULL/0회귀를 확인했다. 최초 통합 검사의 과도한 완전동일합계 조건과 HTTP헤더 대소문자 비교 오류는 시험 코드에서 정정했으며 최종 결과는모두 통과했다.

## 독립 실행과 보존

시험 복사본: `{portable['project']}`

외부 작업 디렉터리: `{portable['cwd']}`

같은 PC/동일 Conda Python으로605파일,498548198bytes를 실제 복사하고 파일별SHA256을 대조했다. 서버의 원본프로젝트 open/listdir/scandir 접근을 차단했고 최초/재시작 모두 원본접근시도0,비루프백연결시도0이었다. 모듈도 복사본에서 로딩됐다. 신규 실행 후 재시작에서 저장 표·현재 상태를 재조회했다. 검증 서버는 정상 종료했으며 시험 복사본은 증거 경로로 남겼다. 사용자 원본 폴더·기존 복사본·ZIP을 삭제하거나 이동하지 않았다.

기존{len(b['stat'])}개 파일에 대해 누락0·허용밖변경0이다. 기존 모델/CSV/연구 결과/50~55보고서/ZIP/AGENTS는 보존했다. 코드SHA 및605개 실제복사 해시, 전체기존파일size/mtime를 사용했다. 전 프로젝트 대용량자료 전체를 새로해시검증했다는 뜻은 아니다.

## 제출 시 제한 및 미완료 기능

- 실제 다른 컴퓨터,다른OS,새 가상환경 설치는 미검증이다. 동일PC 다른경로 시험만 완료했다.165개 용어 전체의 실물 터치기기 개별 확인과153개 PNG 전부의 시각검수도 미수행이다.
- 분석 UI의 JS/CSS/글꼴/그래프는로컬이며 CSP같은출처를 사용한다. 서버 외부연결차단 상태의 동작을 확인했다. OS전체인터넷차단 실험은 하지 않았다. 기존 Swagger/ReDoc의 CDN 자원은 그대로이므로 인터넷 없는 해당 문서UI까지 보장하지 않는다. 로컬 OpenAPI JSON은 제공된다.
- 지원 기준일은 확정 데이터와 학습일 규칙으로 정해지며 달력상의 내일을 임의로 예측하지 않는다. 일반 실행에서 연구모델 재학습·부트스트랩/월별 재학습 재실험은 승인 대상이다. 모든16개 연구모델을 신규 운영모델로 선택 실행하는 기능은 제공하지 않는다.
- 고정 주기 모의자료의 결과이며 HARD가 모든지표에서 최고이거나 통계적으로확정됐다고 해석하지 않는다. 농가 상대재고는실제잔량이 아니며 별도두수자료의 시점/운영확보 한계가 있다.
- 권장량은 부분검토량이다. MOQ/발주배수/검토주기 등 운영정책 미확정으로 최종발주NULL/PARTIAL은의도된제한이다. 실제 Oracle연결·적재·거래CRUD·인증/권한·Spring/React는미구현이며이번범위밖이다.
- 대용량 원문은조건을좁혀조회한다. 과거이력의 미기록모델/자료지문은확인불가로표시한다. 서로다른조건비교는인과적개선검증이아니다. 신규실행 PNG가없으면저장표조회그래프를사용한다.

승인된 저장조회·웹 실행 연결 범위의 차단성 미해결 오류는없다. 위 제한을 완료로 표시하지 않는다.

## 57단계 실행 BAT 제작을 위한 조건(제작하지 않음)

실행 진입점은프로젝트의 run_api.py, 기본주소는 http://127.0.0.1:8000/ 이다. API설정 HOST=127.0.0.1,PORT=8000,workers=1,reload=False를유지한다. 같은 포트를 다른프로세스가 사용하면 실행실패를 안내해야 하며 사용자서버를 강제종료하면 안 된다.

BAT에서는자신의위치에서프로젝트를찾고 공백/한글경로를따옴표로보호해야한다. Python경로에현재사용자이름을고정하지않고 검증된인터프리터선택/설정및오류안내가필요하다. 현재확인한 Python은64-bit3.12.16, `{deps['python_executable']}` 이다. 이는현재환경참고이며 이동용실행참조로고정하지않는다. Python표준zoneinfo의Asia/Seoul지원과Windows의tzdata도필요하다.

| 직접 런타임 라이브러리 | 현재 검증 버전 |
|---|---|
{direct}

간접 의존성을 포함한 현재 24개 버전은 launch_requirements_56.json에 기록했다. 현재 Uvicorn auto 선택 모듈은 httptools 0.9.0과 websockets 17.4이며 기존43단계 requirements 후보에도 포함된다. 선택 모듈을 생략한 h11 대체 환경은 이번에 새로 검증하지 않았다.43단계 standalone_requirements_43.txt 후보와현재버전이같다. 모델역직렬화를위해특히NumPy/pandas/sklearn/joblib및Python호환성을유지해야한다. 웹때문에Jinja/React/Node서버/외부차트라이브러리를추가하지않았다. Matplotlib는기존연구그림생성용이며저장PNG표시에는불필요하다. httpx/packaging은검증용이다. 설치작업은수행하지않았으며새환경호환을보장하지않는다.

필수파일은 run_api.py,api/,feedforecast/,web/전체 및 실제참조순수함수의analysis_v4운영소스4개,etl/oracle_v3_schema.json,Oracle22CSV와마감/정책증빙,현재운영모델metadata·latest·54가중치,등록된저장결과·PNG·문서·두수보조자료,저장포인터/이력이다. 전체연구학습모델이모두필요한것은아니다. 이번605파일의 portable_copy_manifest_56.csv는현재웹검증용정확한파일근거이며나중버전의고정파일개수규약은아니다. 런처는상대참조와감사용절대경로를구분해야한다.

신규분석을위해 data/processed_v4/web_runs_stage_53 에쓰기권한과충분한저장공간이필요하다. 기존데이터/모델덮어쓰기는허용하지않는다. 기본읽기화면성공과실제분석준비성공을구분하고 /health이후/api/v1/status로상태확인이가능하다. 브라우저는실제서버기동확인후열고종료는서버콘솔Ctrl+C로안내하는것이후속설계조건이다. 이번단계에서는BAT·설치파일·ZIP을생성하지않았다.

## 산출물

완료 보고서는이파일하나이다. 같은폴더에34항목체크리스트,원문대응감사CSV,4문제해결CSV,통합HTTP/브라우저/재시작/접근감사/보존증거,실행조건JSON,파일manifest가있다. tests/stage56은검증/정리스크립트이며제품실행경로가아니다. 최종산출물목록은 output_manifest_56.csv다.56단계완료후종료하고57단계는진행하지않는다.
'''
    (O/'web_final_validation_report_56.md').write_text(report,encoding='utf-8')
    (O/'progress_56.md').write_text('56단계 완료.21메뉴/34주제/153PNG/165용어·원문6보완·스냅샷16종내용동일.4문제수정.73회귀·HTTP208/1184체크·브라우저·독립복사/원본차단/재시작·보존통과.57실행조건정리.실PC/신환경검증미수행.서버정상종료.57BAT미제작.\n',encoding='utf-8')
    targets={R/n for n in changes}|set((R/'tests/stage56').glob('*.py'))|{p for p in O.iterdir() if p.is_file() and p.name!='output_manifest_56.csv'}
    write('output_manifest_56.csv',[dict(absolute_path=str(p),relative_path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(targets)])
    print(json.dumps(dict(preservation='PASS',changed_existing=len(changes),baseline=len(b['stat']),checklist=34,http=len(h['timing']),checks=len(h['checks'])),ensure_ascii=False))
if __name__=='__main__':main()
