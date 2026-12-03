"""43단계 실측 증빙을 한글 실행 초안/검증 문서로 정리한다."""
import ast,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/standalone_stage_43'
def write(name,text):(OUT/name).write_text(text.strip()+'\n',encoding='utf-8')

def reports(s,model,deps,manifest,times):
    project=Path(s['project']);base=f"http://127.0.0.1:{s['port']}";t={x['operation']:x['seconds'] for x in times}
    full=json.loads((OUT/'cold_full_response_43.json').read_text(encoding='utf-8'));f=full['data']['forecast'];inventory=full['data']['inventory'];risk=full['data']['risk'];purchase=full['data']['purchase'];br=next(x for x in risk['scenarios'] if x['scenario']=='BASE');nr=next(x for x in risk['scenarios'] if x['scenario']=='NO_FUTURE_RECEIPTS');bp=next(x for x in purchase['summary'] if x['scenario']=='BASE')
    versions=json.loads((OUT/'dependency_evidence_43.json').read_text(encoding='utf-8'))
    protocol=json.loads((OUT/'optional_protocol_probe_43.json').read_text(encoding='utf-8')) if (OUT/'optional_protocol_probe_43.json').exists() else {}
    dep_table='\n'.join(f'| {name} | {version} |' for name,version in sorted({**deps,**protocol.get('loaded_optional_versions',{})}.items()))
    modelversions=model.get('versions',{});compat={k:{'saved':v,'installed':deps.get('scikit-learn' if k=='scikit_learn' else k),'match':v==deps.get('scikit-learn' if k=='scikit_learn' else k)} for k,v in modelversions.items()}
    write('standalone_structure_audit_43.md',f'''# 구조 조사 — 43단계
실행 진입점 run_api.py → uvicorn.run('api.main:app') → api/main.py/create_app/lifespan → api/routes.py → Resources → AnalysisService → 기존 운영 함수. IntelliJ 설정은 어느 단계에도 호출되지 않는다.

feedforecast/_legacy.py는 자신의 __file__을 기준으로 analysis_v4를 찾는다. operational_forecast_v4 전체 모듈과 16_additional_common의 rolling/compute_base, inventory_analysis_v4의 순수 함수, model_stability_stats_40_4의 measures/sum_first가 필요하다. 뒤3개는 원본 AST 함수 정의만 사용하므로 해당 파일의 연구 import를 따라 다른 연구 코드를 복사할 필요는 없다. 실제 HTTP 계산과 evaluation이 이4개 파일만으로 통과한 것으로 확인했다.

Settings 기본 root는 패키지 부모이고 CSV는 data/oracle_v4, 모델은 data/operational_models_v4_39_1/latest.json과 그 version 폴더, 스키마는 etl/oracle_v3_schema.json이다. 마감 검증을 위해 V4 reports/reproducibility.json, V3 reports/date_checks.csv, 두 정책 참고CSV도 필요하다. V2/V3 전체 데이터를 복사한 것이 아니라 현재 로더가 읽는 증빙파일만 포함했다. 사육두수/계수CSV는 이 운영모델의 실시간 입력이 아니어서 제외해도 동작했다.

기본10 API 실행용 {s['required_files']}파일/{s['required_bytes']:,}bytes, 선택 지원 {s['optional_support_files']}파일 포함 실제 복사 {s['copied_runtime_files']}파일/{s['copied_runtime_bytes']:,}bytes. CLI 및 명시 출력 모듈과 저장예측5개 파일은 선택이다. 정확한 파일/이유/해시는 required/optional/copy manifest CSV. 전체 연구 자료/그래프/검증 모델/이전 모델/IDE 설정/테스트를 실행 복사본에 포함하지 않았다. 최소 목록은 현재 지원 기능/패키지 책임에 따른 실행 세트이며 바이트 단위로 source를 축소한 배포물이 아니다.

모델 메타데이터의 source_metadata/input_directory와 과거 provenance의 원 PC 경로는 감사 정보로 남아 있다. 이를 실행 파일 경로로 사용하지 않는 것은 파일 접근 감사로 구분했다. 원본 파일이나 원 환경을 이동/삭제/이름변경하지 않았다.
''')
    write('standalone_dependency_audit_43.md',f'''# Python 의존성 조사 — 43단계
현재 Python: `{sys.version}`
실제 인터프리터: `{sys.executable}`. 이 경로는 이번 시험에 선택한 환경이며 코드가 이 사용자/환경 이름을 강제하는 것은 아니다.

직접 runtime import: fastapi, uvicorn, pydantic, numpy, pandas, scikit-learn, joblib. 아래는 현재 플랫폼/extra 없는 기본 marker 조건을 평가한 배포 의존성 폐쇄이며 설치된 전체 패키지를 나열한 pip freeze가 아니다.

| 라이브러리 | 현재 설치 버전 |
|---|---|
{dep_table}

설치 후보 standalone_requirements_43.txt는 이 목록의 현재 버전을 pin한다. 패키지 metadata의 Requires-Dist 간선은 dependency_evidence_43.json에 보존했다. Uvicorn auto 설정을 별도 Config.load로 조사한 결과 현재 httptools HTTP와 websockets 프로토콜을 선택했다. 이 두 선택 extra도 측정조건 재현용으로 후보에 구분해 포함했다. core HTTP는 h11 대체가 가능하고 WebSocket endpoint는 없으므로 이 둘을 분석알고리즘의 필수 라이브러리라고 분류하지 않는다. 세부 optional_protocol_probe_43.json. Windows/Python3.12 환경 기준이며 다른 OS/Python에서 marker/바이너리 wheel/시스템 런타임이 달라질 수 있다. packaging은 이번 의존성 조사에 사용했고 httpx는 TestClient 전용, matplotlib는 연구 그래프 전용이다. 런타임 간접 의존성으로 별도 요구될 때만 requirements에 포함된다. 표준라이브러리 asyncio/pathlib/json/unittest/socket/urllib는 pip 패키지가 아니다.

## 모델 호환성
저장 모델 Python: `{model.get('python')}`
저장/현재 라이브러리 비교:
```json
{json.dumps(compat,ensure_ascii=False,indent=2)}
```
실제로 복사된 현재54개 joblib 모델이 이 환경에서 로딩되고 예측했다. sklearn 다른 버전/다른 Python/OS에서 호환된다는 주장은 하지 않는다. model pickle/joblib 파일은 신뢰된 현재 해시를 확인한 자료만 사용한다. 후보 requirements의 신규 가상환경 설치/실행은 미검증이다. 기존 환경에 설치·업데이트·삭제를 하지 않았다.
''')
    # 코드상 강제 경로와 문서/메타데이터 문자열을 구분하는 정적 증빙.
    literals=[]
    for r in manifest:
        p=Path(r['source_absolute'])
        if p.suffix!='.py':continue
        tree=ast.parse(p.read_text(encoding='utf-8-sig'))
        for n in ast.walk(tree):
            if isinstance(n,ast.Constant) and isinstance(n.value,str) and any(x in n.value for x in ['C:\\PythonStudy\\FeedForecast','C:/PythonStudy/FeedForecast','C:\\Users\\User','C:/Users/User']):literals.append({'file':str(p),'line':n.lineno,'text':n.value[:300]})
    write('standalone_path_audit_43.md',f'''# 경로 조사 — 43단계
실행 소스의 원 프로젝트/사용자 절대경로 문자열 정적 검색 결과: {len(literals)}개.
```json
{json.dumps(literals,ensure_ascii=False,indent=2)}
```
문서 예시의 C:\\Users\\User/condamin 경로는 안내용이며 소스의 인터프리터 하드코딩과 다르다. 기본 데이터/스키마/모델 루트는 __file__/Path 또는 Settings 주입값이다. 독립 시험은 Python -I로 PYTHONPATH와 현재 디렉터리 import 영향을 제외하고 복사본 root만 명시 추가했다. 실행 cwd `{s['external_cwd']}`는 프로젝트 밖이다. 공백 포함 실제 root `{project}`.

## 확인한 문제와 최소 수정
기존 load_saved_forecast(directory=None)는 latest_forecast_39_1.json의 archive_directory 원 PC 절대경로를 읽었다. 기본 계산은 정상 이동하지만 이 선택 옵션을 단순 복사하면 원 프로젝트 자료를 읽을 수 있었다. 사용자 허용 범위에 따라 feedforecast/data_loader.py 한 파일에서 현재 root/data/processed_v4/date_rule_39_1/runs/version/base/실행폴더명으로 결정하도록 변경했다. 경로 이탈도 거부한다. 명시 directory 인자는 유지한다. 거래/예측/metadata/모델/하이퍼파라미터와 기존 결과 파일은 바꾸지 않았다.

변경 전 소스 source_before/data_loader.py, 차이 path_fix_43.diff, 전후 해시 source_change_hashes_43.json. 기존109개 테스트 재통과, 시험 복사본의 선택 저장예측 재사용 HTTP3개도 통과했다. 원래 pointer JSON의 절대경로 문자열을 그대로 복사해도 원본 프로젝트에 접근하지 않는 것을 감사로 확인했다.

## 실제 접근 감사
시험 서버는 sys.addaudithook로 원 프로젝트의 open/listdir/scandir 및 수정 접근을 즉시 거부하도록 했다. 원 프로젝트 접근 시도0, 실행 입력/모델/소스 쓰기 시도0, 자기 CSV22개와 모델54개 실제 파일 open 확인. module_origins도 복사본/공유 Python 환경이고 원 프로젝트 모듈을 불러오지 않았다. Python audit는 별도 프로세스 안에서 적용한 검증 수단이며 OS 전체 수준 보안 샌드박스라는 주장은 하지 않는다. 비교용 원 결과를 읽는 원본 측 검증 프로세스는 이 차단 대상이 아니며 시험 서버의 입력과 구분했다.
''')
    commands=f'''실제 시험 주소: {base}, Swagger {base}/docs (검증 후 서버 종료).

현재 사용자 환경의 직접 실행 예시:
```powershell
Set-Location -LiteralPath '{s['external_cwd']}'
& '{sys.executable}' -B -X utf8 '{project/'run_api.py'}'
```
위 진입점 기본 포트는8000이다. 실제 검증 서버는 충돌 방지를 위해 빈 임시 포트{s['port']}에서 같은 app을 실행했다.

임의 사용자/다른 Python 위치에 적용하는 일반 예시:
```powershell
# 아래 이름은 자리표시자이므로 전달받은 실제 경로로 바꾼다.
& '<Python interpreter path>\\python.exe' -B -X utf8 '<Copied project>\\run_api.py'
# 프로젝트 외부 cwd + 포트 변경:
& '<Python interpreter path>\\python.exe' -I -B -X utf8 -m uvicorn api.main:app --app-dir '<Copied project>' --host 127.0.0.1 --port 8001
```
기본 주소127.0.0.1:8000, /docs, /redoc, /openapi.json. 외부 공개0.0.0.0을 사용하지 않는다. Ctrl+C로 자신이 시작한 서버만 종료한다. 포트 충돌은 `Get-NetTCPConnection -LocalPort 8000 -State Listen`으로 확인하고 다른 프로그램을 종료하지 말고 다른 빈 포트를 지정한다.

IntelliJ를 쓰려면 Script path를 복사본 run_api.py로, 인터프리터를 본인의 호환 Python으로 설정한다. Working directory는 복사본 root가 편리하지만 __file__ 기준 동작으로 외부 cwd도 가능하다. Python 모듈 Uvicorn을 직접 실행하면 --app-dir를 복사본으로 지정한다. 별도 IDE 파일은 필요하지 않다.
'''
    write('standalone_execution_guide_43.md',f'''# 실행 안내 초안 — 43단계
이 문서는45/49단계 최종 전달 명세/ZIP이 아니다. 시험 복사본 자체도 최종 배포본이 아니다.
검증 Python3.12.16(현재 설치환경)과 dependency 문서/requirements 후보를 참고한다. 새 환경 설치는 아직 검증하지 않았다. 모델은 동일 numpy/pandas/sklearn/joblib 버전으로 검증했다.

필수 구조: run_api.py, api/, feedforecast/, 분석 순수정의4파일을 둔 analysis_v4/, etl/oracle_v3_schema.json, data/oracle_v4의22CSV와 인증/정책 증빙, data/oracle_v3/reports/date_checks.csv, data/operational_models_v4_39_1/latest.json 및 현재 version/metadata.json·54가중치. 선택 CLI/출력2모듈과 저장예측 pointer/실행JSON/3CSV는 copy manifest에 별도로 표시했다. 모델명/버전을 바꿔 요청을 억지로 충족하거나 자동 재학습하지 않는다.

{commands}

Swagger에서 Try it out → body {{}} → Execute로 통합 분석. 첫 요청에는 모델/데이터 준비 시간이 포함된다. `detail:"farm"`은 농가/LOT 등 상세를 늘리고 `reuse_saved_forecast:true`는 같은 입력/모델/기준일의 복사된 저장예측 옵션이다. PARTIAL/최종 발주량 null은 정상 업무 제한이며 실제 거래 생성이 아니다.
모델 누락: latest.json → version/metadata.json → model_mapping 각 file과 sha256 확인. 데이터 누락:22CSV/헤더/인증 reports/두 정책CSV/스키마 확인. /health는 서버 생존만 의미하고 /api/v1/status 및 /api/v1/data/status의503은 실제 분석 미준비를 나타낸다. 상세 스택은 개발 로그에만 있고 API는 내부경로를 노출하지 않는다.
''')
    results=f'''| 항목 | 독립 HTTP 실제 결과 |
|---|---:|
| 모델 / 학습 종료 / 기준일 | {full['model_name']} / {full['training_to']} / {full['forecast_base_date']} |
| 예측기간 | {full['forecast_start']} ~ {full['forecast_end']} |
| 총 예상 수요 | {f['total_predicted_kg']:.12f}kg |
| 농가 / 상품일 / 상품주간 행 | {f['farm_rows']} / {f['product_daily_rows']} / {f['weekly_rows']} |
| 가용 재고 | {inventory['summary']['available_stock_kg']:.2f}kg |
| 정상 / 제외 지연 입고 | {inventory['summary']['normal_scheduled_receipts_kg']:.2f} / {inventory['summary']['overdue_receipts_excluded_kg']:.2f}kg |
| BASE 안전재고 미달 / 부족 | {br['safety_breach_products']} / {br['shortage_products']}개 |
| BASE 미충족 / 최초 부족일 | {br['unmet_at_due_kg']:.12f}kg / {br['first_shortage_date']} |
| 발주 검토 상품 / 부분 검토량 | {bp['review_products']}개 / {bp['partial_review_kg']:.12f}kg |
| 무입고 부족 / 미충족 | {nr['shortage_products']}개 / {nr['unmet_at_due_kg']:.12f}kg |
| 최종 발주량 | null / PARTIAL 유지 |
'''
    timetable='\n'.join(f"| {x['operation']} | {x['seconds']:.6f} | {x['scope']} |" for x in times)
    boundary='''| 범위 | 확인 상태 |
|---|---|
| 동일 PC의 다른 이름/공백 포함 폴더 | 실제 HTTP 통과 |
| IntelliJ 없이 Python 프로세스 | 실제 Uvicorn HTTP 통과 |
| 프로젝트 밖 cwd / Python -I | 실제 통과 |
| 현재 condamin 환경 | 실제 통과 |
| 신규 가상환경 설치·실행 | 미검증 |
| 다른 컴퓨터/사용자 Python 설치 | 미검증(실행구조와 경로만 검토) |
| 다른 운영체제 | 미검증 |
'''
    validation=f'''기존41단계74개/42단계35개(총109) 테스트를 경로 수정 후 재실행해 통과했다. 독립 복사·HTTP·접근·회귀·오류 검사는 {s['passed']}개 모두 통과. 이 수에는 파일별 복사 전후해시와 표별 컬럼 비교가 포함되므로 endpoint 개수와 다르다. 기존42단계와 같은15표를 원 CSV 정밀도로 행별 검증했다. 수량 rtol=0/atol=1e-7kg, 날짜/위험/부분량 상태는 정확 비교. JSON에는 NaN/NaT가 null이다. 기존 파일 {s['preservation']['baseline_files']}개 중 {s['preservation']['unchanged']}개 그대로, 허용된 경로소스1개 변경, 예상외 변경/누락0. 모델·데이터·기존 보고서·그래프·ZIP 해시는 모두 유지됐다.'''
    write('standalone_validation_43.md',f'''# 독립 실행 검증 — 43단계
{validation}

{results}

새 서버에서 /health만 먼저 호출했고 data/status와 models/current도 최초 통합 뒤에 호출했다. 시작 직후 모델캐시0/자료미로딩/운영계산 backend 미로딩을 ready.json으로 확인했다. 첫 통합에서54개 모델이 로딩됐고 두 번째는0개 추가로딩이다. 실제/예상 수요를 하드코딩하지 않았다.
실제10 API 경로, 문서3주소, 자체 CSV22/모델54 파일 접근, 원본접근 차단, 정상종료, 자료/모델/metadata/루트/버전/날짜/상품/포트/필수라이브러리 오류를 검증했다. 누락시험은 독립 fault 디렉터리와 import 대역만 사용했고 원본/복사된 가중치를 삭제하지 않았다. 포트 충돌은 자신이 소유한 시험 소켓으로 재현했다. 라이브러리 누락은 import 차단 대역이며 실제 새환경 설치 실패를 검증한 것은 아니다. run_api 직접 진입 계약은 별도 대역 검증, 실제 네트워크 서버는 복사된 검증 실행기가 같은 app을 Uvicorn으로 실행했다.

{boundary}
Oracle/실제 발주/모델학습/외부공개/44단계 이후 작업은 수행하지 않았다. HTTP 검증 서버는 제어 신호 파일로 정상 종료했다. audit는 학습 fit/train을 첫 backend 로딩 즉시 차단하며 실제 학습은 없다. 시험 모델/데이터 복사 후 모든 runtime파일 해시가 동일하다.
''')
    write('standalone_report_43.md',f'''# FeedForecast V4 — 43단계 독립 실행 상세 보고
## 목적과42단계와의 차이
42단계는 원본 프로젝트 HTTP 통신을 검증했다. 이번에는 IDE/원본 위치와 분리된 실제 복사본, 프로젝트 외부 cwd, Python -I, 원본 파일 접근 차단에서 HTTP10개와 결과를 확인했다. 신규 환경/다른 PC 배포를 완료했다는 뜻은 아니다.

## 시험 구성과 필요한 자료
프로젝트 `{project}`, 외부 cwd `{s['external_cwd']}`, Python `{sys.executable}`, HTTP `{base}`. 공백 경로와 다른 폴더명을 실제 사용했다. 원 프로젝트를 이동/이름변경/삭제하지 않았다. 동일 이름 시험 폴더가 있으면 고유 경로를 생성하고 덮어쓰지 않는다.
기본 실행 {s['required_files']}파일/{s['required_bytes']:,}bytes, 선택 지원 포함 {s['copied_runtime_files']}파일/{s['copied_runtime_bytes']:,}bytes. 검증 제어파일/감사까지 포함한 시험영역은 {s['trial_all_files']}파일/{s['trial_all_bytes']:,}bytes. 최종ZIP을 생성하지 않았다. 실행용 requirements 후보는 별도 파일이며 시험 runtime복사 수에는 포함되지 않는다. 운영 모델54개와 metadata는 현재버전만 복사했다. IDE/전체연구/이전모델/학습자료/대형연구결과는 제외했다. 정확한 파일목록과 이유는 required/optional/copy manifest.

기존프로그램은 run_api → api → feedforecast → analysis_v4 4개 원본 계산정의 구조를 유지했다. 설정/경로는 Python 파일 위치/Path/Settings를 사용한다. analysis의 연구 import를 무작정 따라 복사하지 않고 실제 순수함수 참조를 확인했다. 필요한 증빙 스키마/CSV/마감보고서/정책표가 누락되면503을 반환한다. 직접 실행/외부 cwd/순수Python 가능성을 확인했고 IntelliJ 필수 설정은 없다.

## 경로 수정과 원본 의존 차단
저장예측 옵션의 archive_directory 절대경로 문제 한 곳을 발견했다. feedforecast/data_loader.py의 경로결정만 현재프로젝트 canonical runs/version/base/run명으로 바꿨다. 기존 pointer JSON 및 결과는 전혀 바꾸지 않았다. 수정 전후 소스/diff/해시를 보존했고 기존109테스트를 재실행했다. CSV/모델/예측식/날짜조건/하이퍼파라미터/기준값0.5는 변경하지 않았다.
시험서버의 open/listdir/scandir 접근감사에서 원본프로젝트를 즉시 거부하고 입력/모델/소스쓰기도 차단했다. 실제 원본 접근시도0, 자기54모델/22CSV 파일 접근을 확인했다. 과거 provenance 경로 문자열은 runtime참조와 구분했다. 비교기만 원본 정답CSV를 읽었고 복사본 서버에는 그 경로를 입력으로 주지 않았다.

## Python·모델 버전
Python3.12.16/현재 Anaconda 환경. runtime직접의존 FastAPI/Uvicorn/Pydantic/NumPy/pandas/sklearn/joblib 및 현재 marker 조건의 간접의존성을 requirements 후보에 pin했다. 전체pip freeze가 아니다. 저장모델의 numpy/pandas/sklearn/joblib metadata와 실제 설치버전을 비교했고 현재54개 모델이 로딩·예측했다. 다른 sklearn버전/OS/새가상환경 호환성은 미검증이다. 테스트httpx/감사packaging과 그래프matplotlib의 책임을 분리했다. 환경설치·변경은 하지 않았다.

## 실제 HTTP 및 회귀
{results}
{validation}

## 실제 최초 요청과 후속 요청 시간
| 작업 | 초 | 측정 범위 |
|---|---:|---|
{timetable}

첫 통합 요청 전에 health만 호출했다. startup은 모델/CSV/backend를 미리 로딩하지 않는다. sklearn라이브러리 import도 첫 요청에 남겨 두었고 audit 학습 차단도 이때 적용했다. cold_model_resource_time은 개별load_pair의 hash/역직렬화이며 backend import는 최초 HTTP/요청pipeline시간에 포함된다. 최초 데이터 준비는 이 첫 통합 중에 수행된다. json_conversion은 필터와 to_dict만이고 최종응답 인코딩/전송은 HTTP전체시간에 포함된다. 같은 상세수준/7시나리오를 두 번 요청했으며 두 번째도 계산 재실행이지 결과캐시조회가 아니다. OS 디스크캐시를 비우지 않았으므로 여기서 cold는 새 프로세스의 데이터/모델/backend 미로딩 상태를 의미한다. 41단계11.781초는 입력/모델 제외,42단계22.865/22.321초는 앞선예측으로 모델준비된 HTTP라 이번cold시간과 직접속도향상률을 계산하지 않는다.

추가 발견: 기존 api/dependencies.py의 render가 AnalysisResult.child를 새로 만들 때 elapsed_seconds를 넘기지 않아 HTTP 헤더 elapsed_seconds가0으로 초기화된다. 실제 계산0초라는 뜻이 아니다. 이번 검증은 요청pipeline의 api_timing.analysis_and_input_seconds와 외부 HTTP 시계로 측정했으며0인 헤더를 실측시간으로 사용하지 않았다. 첫 pipeline은 입력·서비스·render 포함, 최종 인코딩/네트워크 제외다. 두번째 응답원문은 저장하지 않아 내부pipeline 세부값은 이번 증빙에서 복원하지 않고 HTTP 총시간만 제공한다. 검증 스크립트는 향후에도 api_timing을 사용하도록 정정했다. 분석 수량/날짜에는 영향이 없고 경로 수정 범위를 넘는 기존 API 메타데이터 수정은 수행하지 않았다.

## 누락/오류/종료와 한계
건강조회200과 실제분석준비실패503을 구분했다. 데이터누락,metadata누락,가중치누락,잘못된root/버전,충돌포트,학습일과같은요청일,없는상품,필수라이브러리import실패를 시험했다. 원본파일 삭제·변경이나 가상환경을 파괴하는 시험을 하지 않았다. 복사한 정상모델도 삭제하지 않고 별도 sparse fault폴더로 검증했다. 검증서버만 정상종료했다.

{boundary}
인증/권한/외부공개/Oracle/Spring/React는 이번 범위가 아니다. 독립복사 검증은 동일 PC/같은Python환경 검증이며 다른PC 완전배포 보장은 아니다. 미확정MOQ/검토주기와 고정주문주기모의데이터의 기존한계도 유지된다. 44단계에 넘어갈 로컬실행/JSON분석 기반은 준비됐지만 Oracle형식정리와45/49단계최종전달은 진행하지 않았다.

## 실행 안내·ERPModuleV2 재사용 원칙
{commands}
이 실행안내는 초안이다. ERPModuleV2에서도 __file__기준 root/명시설정, 계산과I/O 분리, 상대 artifact식별자, 모델과데이터 버전분리, health와readiness구분, 새환경미검증범위명시, 해시/접근감사로 복사본자립성증명 원칙을 활용할 수 있다. 해당프로젝트 코드를 변경하지 않았다.

## 전체 산출물
standalone_output_manifest_43.csv에 원본프로젝트 안의 신규보고서/테스트 절대경로·크기·SHA256을 기록한다. 자기해시순환을 피하기 위해manifest자체는 제외한다. 복사본 파일은 copy_manifest_43.csv에 별도 기록했고 .verification 감사/제어자료는 시험용 부속자료이다. source_change_hashes_43.json은 허용된원본소스1개 전후해시, preservation_after_43.json은 전체기존보존검사다.
''')
    write('standalone_brief_43.md',f'''# 43단계 요약
- 다른 이름/공백 경로 `{project}`에서 IntelliJ 없이 외부 cwd로 실제HTTP10개 정상 실행.
- 원본프로젝트 파일 접근0, 자기CSV22/가중치54 파일 읽기, 복사파일 해시 동일.
- 기본실행 {s['required_files']}파일/{s['required_bytes']:,}bytes. 선택포함 복사 {s['copied_runtime_files']}파일/{s['copied_runtime_bytes']:,}bytes. 시험부속포함 {s['trial_all_bytes']:,}bytes.
- 첫 분석을 통합으로 실행: cold HTTP {t['cold_first_full_HTTP']:.3f}초, 두번째 {t['second_full_HTTP']:.3f}초. 최초54개 로딩/후속0개 추가로딩.
- 실제회귀15표/기존109테스트/추가검사{s['passed']}개 통과. 7일예측 {f['total_predicted_kg']:.2f}kg, 재고·부분발주결과 동일.
- 저장예측 경로소스1개만 허용범위로 수정. 나머지기존 {s['preservation']['unchanged']}파일 보존, 데이터/모델/기존보고서/ZIP 변경없음. 학습없음.
- 기존 HTTP elapsed_seconds 헤더가0으로 초기화되는 표시문제는 미수정. 실측 HTTP/api_timing을 사용했고 수량에는 영향없음.
- 새가상환경/다른PC/다른OS는 미검증. 현재환경의 이동가능성 검증 완료,44단계 이후는 진행하지 않음.
''')
