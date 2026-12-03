import ast,csv,json,hashlib,socket
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/launcher_stage_57'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(n,v):(O/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
    before=read(O/'preservation_before_57.json');changed=[];missing=[]
    for n,s in before['stat'].items():
        p=R/n
        if not p.is_file():missing.append(n)
        elif (p.stat().st_size,p.stat().st_mtime_ns)!=(s['bytes'],s['mtime_ns']):changed.append(n)
    assert not changed and not missing,(changed,missing)
    for n,h in before['sha256'].items():assert sha(R/n)==h,n
    checks=read(O/'launcher_checks_57.json');assert len(checks)==15 and all(c['passed'] for c in checks)
    smoke=read(O/'final_smoke_57.json');assert all(c['passed'] for c in smoke)
    unit=(O/'control_tests_57.log').read_text(encoding='utf-8-sig');assert 'Ran 9 tests' in unit and '\nOK\n' in unit
    for p in (R/'launcher').glob('*.py'):ast.parse(p.read_text(encoding='utf-8'))
    with socket.socket() as s:s.settimeout(1);assert s.connect_ex(('127.0.0.1',8000))!=0
    dump('preservation_after_57.json',dict(passed=True,baseline_files=len(before['stat']),baseline_code_hashes=len(before['sha256']),changed=[],missing=[],method='기존 전체파일 size/mtime_ns 및 기존 코드/AGENTS SHA256 대조. 기존 대용량 모델/자료 전체를 새로 해시 계산하지 않음.',original_server_stopped=True,copy_server_stopped=True,port8000_free=True))
    dump('browser_validation_57.json',dict(method='BAT의 기본 브라우저 자동 열기 후 실제 Windows Edge 접근성 트리 확인; 검증자가 새 브라우저 URL로 이동시킨 것이 아님',application='Microsoft Edge',address='http://127.0.0.1:8000/',page_title='FeedForecast · AI 분석',heading='종합 대시보드',scope='전체 사업자3개/상품27개',saved_predicted_kg='282,379.09',new_analysis_executed_on_load=False,passed=True))
    copy=read(O/'copy_launch_state_57.json');running=next(c for c in checks if c['name']=='active_analysis_safe_completion')
    created=['FeedForecast_Start.bat','FeedForecast_Stop.bat','README_KR.md','launcher/FeedForecast.ps1','launcher/launcher.py','launcher/server_runner.py']
    filelines='\n'.join('- `'+str(R/n)+'`' for n in created)
    report=f'''# FeedForecast 57단계 실행·종료 BAT 검증 완료

## 생성 파일과 동작

{filelines}

기존 AGENTS와56단계 완료 보고서·launch_requirements_56.json을 재사용했다. 기존 run_api.py·API·웹·분석 코드·모델·CSV·연구 결과는 수정하지 않았다. Python 환경 설치/패키징, Oracle 연결, 모델 재학습은 수행하지 않았다.

두 BAT는 `%~dp0`로 실행 보조 PowerShell 파일을 찾고, 보조 파일은 자신의 위치에서 프로젝트 루트를 결정한다. 공백 경로를 인수로 안전하게 전달하며 BAT의 지연 확장은 비활성화했다. Windows 기본 PowerShell을 사용한다. 실행 정책 옵션은 해당 자식 프로세스에만 적용하며 PC/사용자 전역 정책은 변경하지 않는다.

시작은 프로젝트 가상환경·Conda의 표준 등록 목록에 있는 condamin·활성 Conda·PATH·Python Launcher를 확인한다. FEEDFORECAST_PYTHON으로 명시한 경우 그 환경을 검사한다. 특정 사용자명·C:\\PythonStudy·현재 PC Python 경로는 실행 코드에 고정하지 않았다. 현재 세션의 Python 경로는 정상 종료를 위한 관리 기록에 저장하며, 다른 경로/다른 PC의 과거 기록을 살아 있는 서버로 재사용하지 않는다.

Python3.12 64-bit, 필수 모듈 import, Asia/Seoul 시간대, 저장 모델의 NumPy/pandas/sklearn/joblib 검증 버전을 검사한다. 부족하면 항목을 출력하고 종료하며 pip/Conda 설치나 환경 변경은 하지 않는다. 프레임워크 최소/주 버전 조건과 실제 앱 준비 검사도 사용한다. 모든 다른 버전의 호환성을 보장하는 것은 아니다.

서버 보조 모듈은 기존 `run_api.main()`을 호출한다. Uvicorn 실행 호출을 같은 인수의 Server로 감싸 준비/종료 상태만 감독한다. 기존 HOST/PORT·worker·모델 설정을 변경하지 않는다. `/health`, `/web-api/config`, `/api/v1/status`가 정상 응답한 다음 기본 브라우저로 http://127.0.0.1:8000/ 을 연다. 직접 실행한 IntelliJ 서버나 다른 프로그램이 포트를 사용하면 중단하며 해당 프로세스를 종료하지 않는다.

관리 상태는 새 `.feedforecast_runtime` 디렉터리에 기록한다. PID·커널 생성 시각·인터프리터·프로젝트 루트·임의 실행 토큰을 확인한다. 종료는 일치하는 관리 서버에만 토큰 파일로 요청하며, 프로세스 강제 종료 API나 모든 Python 종료 명령은 사용하지 않는다. Uvicorn이 신규 연결을 닫고 진행 중 HTTP를 정리한 뒤, 기존 lifespan의 WebJobs.close(wait=True)가 분석과 저장 완료를 기다린다. 종료 BAT의 대기는120초이며 초과해도 강제 종료하지 않고 계속 대기 중이라고 안내한다. IntelliJ 직접 실행은 해당 콘솔에서 Ctrl+C로 종료한다.

## 실제 검증 결과

| 검증 | 결과 |
|---|---|
| 루트 BAT 실제 시작 | condamin 자동 탐색, 서버/웹/분석 준비 확인 성공 |
| 브라우저 자동 접속 | BAT가 연 기본 Microsoft Edge에서 URL·종합 대시보드·전체3사업자/27상품 확인 |
| 중복 실행 | PID와 토큰이 유지되며 두 번째 서버 생성 없음 |
| 정상 종료 | 루트 서버 정상 종료, 별도 Python 시험 프로세스 생존 |
| 재사용/잘못된 PID | 생성 시각 불일치 기록 거부, 다른 Python 보호 |
| 포트8000 충돌 | 시험 점유 프로세스 생존, 시작 거부, 종료 BAT도 해당 프로세스를 건드리지 않음 |
| 환경 누락 | 없는 Python 명시 경로 오류, 실제 일반 Python의8개 라이브러리/시간대 누락 안내, 설치 없음 |
| 다른 프로젝트 보호 | 원 프로젝트의 종료 BAT가 복사본 서버를 종료하지 않음 |
| 공백 경로/외부cwd | 실제 복사본의 BAT 실행·브라우저 열기·종료 성공 |
| 분석 중 종료 | RUNNING 실행 ID를 안내하고 COMPLETED·결과 저장 후 정상 종료 |
| 저장 무결성 | 신규 시험 결과 파일 SHA256과 이력의 해시 일치 |
| 신원/잠금/대기 단위 테스트 |9개 통과 |
| 최종 파일 재확인 | 공백 경로에서 시작/종료2건 추가 통과 |

BAT 실제 동작 검사15건과 단위 테스트9건이 통과했다. 마지막 완성본의 복사본 시작·준비·브라우저 요청은{smoke[0]['seconds']:.2f}초, 유휴 종료는{smoke[1]['seconds']:.2f}초였다. 이 시간은 Python 환경 탐색과 프로세스 시작/준비 검사를 포함하며 AI 예측 시간은 아니다.

분석 중 종료 시험은 복사본에서 기존 무학습 data_check 한 번만 실행했다. 실행 ID `{running['run_id']}`의 실제 분석/검사/저장 경과는{running['analysis_seconds']:.2f}초, 종료 BAT 대기는{running['seconds']:.2f}초였다. 완료 표와 원정밀도 결과를 보존한 뒤 서버가 종료됐다. 기존 AI 연구·예측 모델의 학습/성능 검증은 반복하지 않았다.

검증 경로는 `{copy['project']}`, 외부 작업 디렉터리는 `{copy['cwd']}` 이다.56단계의 독립 복사본을 재사용하고 새 런처/안내/실행조건 자료만 추가했다. 기존 연구 자료를 다시 구축하거나 대용량 복사 작업을 반복하지 않았다. 모든 시험 서버와 별도 시험 프로세스는 종료했고 포트8000의 해제를 확인했다.

## 보존·제한·다른 컴퓨터에서 확인할 사항

기존{len(before['stat'])}개 파일의 변경0·누락0이다. 기존 코드/AGENTS의 SHA256과 모든 기존 파일의 크기/mtime_ns를 확인했다. 전체 대용량 연구 자료를 다시 해시 계산했다고 주장하지 않는다. 이번에는 새 실행 파일·보조 모듈·안내서·검증 자료만 생성했다. 기존56단계의 전체 웹/AI 검증 결과를 재사용했다.

실제 다른 PC, 새 Python 가상환경, 별도 Python 패키징, USB 드라이브 자체에서의 실행, 조직 보안 정책 환경은 미검증이다. 다른 컴퓨터에서는 다음을 확인해야 한다.

- 전체 폴더 복사와 파일 누락 여부, 현재 모델54개 및 metadata/포인터/증빙 자료 유지
- Python3.12 64-bit와 README의 라이브러리/시간대, 모델 역직렬화 버전 호환성
- Conda 등록 또는 활성 환경/PATH/FEEDFORECAST_PYTHON 선택 결과
- 프로젝트 관리 디렉터리 및 신규 분석 결과 디렉터리의 쓰기 권한
- 포트8000 사용 가능 여부, 기본 브라우저 연결, 조직 PowerShell/실행 제한 정책
- 실제 저장 조회·선택한 신규 분석 및 종료 후 결과 재조회

모의 자료의 높은 성능이 현장 성능을 보장하지 않으며, 상대 재고와 부분 권장 발주는 실제 거래가 아니다. 미확정 운영 정책과 NULL/PARTIAL 제한은 기존 그대로이다. 실행 방법·IntelliJ 직접 실행·오류 확인·필수 버전·분석 한계는 루트 README_KR.md에 작성했다.

검증 세부 항목/시간/출력은 launcher_checks_57.json, control_tests_57.log, final_smoke_57.json 및 개별 BAT 로그에 있다. 브라우저 관찰과 보존 증거도 이 폴더에 있다. 파일별 절대경로·용량·SHA256은 output_manifest_57.csv에 기록한다.57단계 완료 후 종료하며 이후 단계는 수행하지 않았다.
'''
    (O/'launcher_validation_report_57.md').write_text(report,encoding='utf-8')
    (O/'progress_57.md').write_text('57단계 완료.루트 Start/Stop BAT·README_KR·보조3파일 생성.실제BAT15건+단위9건+최종복사본시작/종료2건통과.기본Edge자동접속확인.분석완료/저장후정상종료·다른Python보호·포트/환경안내검증.기존2907파일변경/누락0.모든시험서버종료.다른PC/신환경미검증.후속단계미진행.\n',encoding='utf-8')
    targets={R/n for n in created}|set((R/'tests/stage57').glob('*.py'))|{p for p in O.rglob('*') if p.is_file() and p.name!='output_manifest_57.csv'}
    rows=[dict(absolute_path=str(p),relative_path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(targets)]
    with (O/'output_manifest_57.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(dict(passed=True,baseline=len(before['stat']),new_product_files=len(created),manifest_files=len(rows))))
if __name__=='__main__':main()
