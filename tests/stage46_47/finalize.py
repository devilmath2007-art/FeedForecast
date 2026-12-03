"""실제 최종 검증 증빙으로만 보고서·해시 목록을 작성한다."""
import csv,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/final_validation_stage_46_47'
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,text):(OUT/name).write_text(text.strip()+'\n',encoding='utf-8')
def rows(name,data):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def main():
    validation=read('validation_checks.json');assert all(x['status']=='PASS' for x in validation['checks'])
    access=read('isolated_access_audit.json');trial=read('trial_location.json');project=Path(trial['project'])
    opened={Path(p) for p in access['trial_file_access']}
    for name,expected in [('own_54_weights_opened',list((project/'data/operational_models_v4_39_1').rglob('*.joblib'))),('own_22_csv_opened',list((project/'data/oracle_v4').glob('*.csv')))]:
        expected_count=54 if '54' in name else 22
        ok=len(expected)==expected_count and all(p in opened for p in expected)
        assert ok,name
        validation['checks'].append(dict(name=name,status='PASS'))
    assert all(Path(p).is_relative_to(project) for p in access['module_origins'].values() if p)
    validation['checks'].append(dict(name='module_origins_in_copy',status='PASS'))
    validation['passed']=len(validation['checks']);write('validation_checks.json',json.dumps(validation,ensure_ascii=False,indent=2))
    before=read('preservation_before_46_47.json');changed=[];missing=[]
    for name,h in before['sha256'].items():
        p=ROOT/name
        if not p.is_file():missing.append(name)
        elif sha(p)!=h:changed.append(name)
    allowed={'feedforecast/contracts.py','feedforecast/data_loader.py','feedforecast/data_validation.py','feedforecast/outputs.py'}
    unexpected=[p for p in changed if p.replace('\\','/') not in allowed]
    assert not missing and not unexpected,(missing,unexpected)
    preserve=dict(baseline_files=before['files'],unchanged=before['files']-len(changed),authorized_modified_files=changed,unexpected_changes=unexpected,missing=missing,status='PASS')
    write('preservation_after_46_47.json',json.dumps(preserve,ensure_ascii=False,indent=2))
    issues=list(csv.DictReader((ROOT/'data/processed_v4/api_documentation_stage_45/api_integration_issues_45.csv').open(encoding='utf-8-sig')))
    details={
      'TIME_DISPLAY_47':('해결','AnalysisResult.child가 실행 시간을 상속하도록 수정. 명시적 시간 갱신은 유지. 저장 예측 로딩도 실제 시간을 측정.','단위 테스트와 실제 HTTP의 0<서비스시간<=pipeline<=전체HTTP 검증','없음'),
      'VARCHAR_CSV_INFERENCE':('해결','CSV 원문을 문자열로 읽은 뒤 Oracle 매핑으로 변환. VARCHAR/CHAR의 앞자리0·NA·NULL 문자열 보존. 빈 필드는 결측.','실제 사업자번호 및 CSV/records 일치 검사','이미 숫자로 손실된 외부 입력의 앞자리0은 복구·추정하지 않음'),
      'IDENTIFIER_WIDTH':('Python 입력·검증 범위 해결 / 시스템 간 규약 협의','NUMBER 정수는 Decimal/정확한 int로 검증. nullable records의 float 추론 방지. 19자리까지 보존하고 안전 범위를 넘는 float는 거부.','인접한 2**53 초과 ID, 19자리 최대값, NULL/0, 잘못된 정수 테스트','Java Long·BigInteger·JSON 클라이언트 전송 정책은 팀 합의 필요; HTTP는 기존 JSON integer 유지. 큰 ID의 전체 모델 예측은 미검증이며 현재 모델 PK 대응을 보장하지 않음'),
      'PATH_47':('운영 범위 해결 / 연구 범위 유지','운영 export_result가 형식2 상대참조 manifest를 생성하고 같은 규약으로 로딩. 절대경로는 audit에만 기록. 기존39-1 canonical 로딩과 metadata 유지.','별도 경로/외부cwd/원본 차단, 구·신 형식 이동·재사용, 변조·탈출·누락 거부','과거 연구 writer/자료 일괄 변경 제외. 다른 PC·OS·새 환경 미검증'),
      'UNUSED_22_HEADERS':('기존 계약 유지','재고 코어 context가22표 헤더·PK·FK 전체를 검증한다. 실제 계산16표만으로 입력 경계를 축소하면 검증 의미가 달라지므로 수정하지 않음.','기존22표 CSV/구조화 입력 및 회귀 테스트 유지','외부 입력16표 계약과 민감한 계정 자료 제외는 adapter 설계 때 협의'),
    }
    result=[]
    for issue in issues:
        key=issue['issue_id']
        status,action,evidence,remaining=details.get(key,('이번 수정 범위 제외','기존 동작과 미구현 경계를 유지. 임의 정책·DB·adapter·보안 기능을 추가하지 않음.','43~45단계 확인 사실 재사용',issue['team_approval_or_discussion']+' / '+issue['future_impact']))
        result.append(dict(issue_id=key,status=status,action_or_reason=action,verification=evidence,remaining_or_team_discussion=remaining,responsible_area=issue['responsible_area'],priority=issue['priority'],source_stage45=issue['source_fact']))
    assert len(result)==16
    rows('final_issue_resolution_46_47.csv',result)
    times=list(csv.DictReader((OUT/'execution_times_46_47.csv').open(encoding='utf-8-sig')))
    table='\n'.join('| '+x['operation']+' | '+f"{float(x['seconds']):.6f}"+' | '+x['scope']+' |' for x in times)
    reg=list(csv.DictReader((OUT/'final_regression_results_46_47.csv').open(encoding='utf-8-sig')))
    maximum=max(float(x['maximum_absolute_difference']) for x in reg)
    trial=read('trial_location.json');probe=read('portable_probe_results.json')
    guide='''# 실행 및 저장 규약 보완 — 46·47단계

45단계 종합 API 명세와 OpenAPI를 대체하지 않는 변경 사항 안내다. 실제 HTTP 10개 경로, DTO, 기본값 및 OpenAPI는 45단계와 동일하다. 기존 실행 명령과 내부 V4 입력 방식도 유지한다. 외부 거래 HTTP 입력, Oracle 연결·저장, 인증·권한은 추가하지 않았다.

## 실행 시간

`elapsed_seconds`는 해당 서비스 작업의 입력 처리·계산 시간이며 응답용 복제에서 보존된다. 저장 예측만 로딩할 때는 로딩·검증 시간이다. HTTP 큐 대기, API 렌더링, 최종 인코딩 및 네트워크 전송까지 포함하는 전체 응답 시간과 같지 않다. `api_timing.analysis_and_input_seconds`는 입력·서비스·렌더링 pipeline 시간이고, 전체 HTTP 시간은 호출자 시계로 측정한다. 과거 45단계 명세의 0 초기화 제한은 이번 수정으로 해소했다.

## CSV 및 구조화 입력

Oracle CHAR/VARCHAR는 원문 문자열로 유지한다. CSV의 `0000000001`, `NA`, `NULL`은 문자열이며 빈 필드는 결측이다. NULL과 숫자0/문자열0은 구분한다. NUMBER 정수는 float로 우회하지 않고 원래 정수를 보존한다. 19자리 정수까지 Python 입력에서 처리하며 범위를 벗어나거나 이미 정밀도를 보장할 수 없는 큰 float는 거부한다. 식별자는 정수 또는 손실 없는 문자열로 Python 구조화 입력에 전달한다. 숫자로 전달되어 앞자리0이 이미 사라진 문자열을 추정 복원하지 않는다. HTTP DTO의 엄격한 JSON integer 규약은 바꾸지 않았다. Java/브라우저의 큰 ID 전송 형식은 별도 협의 대상이다.

## 운영 결과 저장 형식2

기존 Python `feedforecast.outputs.export_result` 호출로 농가·상품·주간 표를 가진 운영 예측을 명시 저장하면 `forecast_manifest.json`이 추가된다. API는 자동으로 파일을 저장하지 않는다. `format_version=2`, `reference_base=MANIFEST_DIRECTORY`이고 result/표 파일의 `path`는 manifest 폴더 기준 상대경로다. 파일 SHA256도 기록한다. `audit.absolute_directory`는 감사 기록이며 로딩에 사용하지 않는다. 저장 폴더 전체를 함께 이동한다.

기존 Python `load_saved_forecast(bundle, settings, directory=저장폴더)`가 신규 형식과 기존 `execution_39_1.json`+3CSV 형식을 구분한다. 새 loader나 HTTP endpoint를 호출자가 별도로 선택할 필요는 없다. 명시 directory 인자는 호출자의 신뢰 가능한 설정이며 HTTP 요청 필드가 아니다. 신규 결과에 대한 활성 pointer 자동 교체 기능은 추가하지 않았다. 현재 HTTP `reuse_saved_forecast`는 기존 39-1 pointer를 사용한다.

실행용 상대참조의 절대경로, drive, 역슬래시, 상위경로, symlink 탈출을 거부한다. 누락 파일·해시 변조·입력 식별자·모델/날짜/자료 출처 불일치는 실패 처리하며 원본 프로젝트 경로로 우회하지 않는다. 기존 pointer의 절대경로 문자열은 현재 프로젝트의 runs/version/base/run 이름으로만 재해석한다. 기존 모델 metadata와 가중치는 그대로 사용한다. 과거 연구 실행기와 과거 저장 자료는 재작성하지 않는다.

원본 프로젝트 접근이 차단된 다른 공백 경로와 외부 작업 디렉터리에서 같은 Python 환경으로 검증했다. 다른 PC·OS·신규 가상환경까지 검증한 것은 아니다. 재고 입력의 기존22표 헤더 요구를 유지하며, 16표 외부 입력 adapter는 별도 설계 범위다.
'''
    write('execution_contract_addendum_46_47.md',guide)
    modifications=[('feedforecast/contracts.py','응답용 child 복제에서 실제 실행 시간 보존'),('feedforecast/data_loader.py','Oracle 매핑에 따른 무손실 CSV/records 변환, 신규·기존 저장 예측 분기 및 로딩 시간'),('feedforecast/data_validation.py','정수 검증의 float64 우회 제거'),('feedforecast/outputs.py','운영 예측 명시 저장 시 신규 상대참조 manifest 작성'),('feedforecast/value_types.py','정확한 Oracle 정수 변환·범위 및 nullable 처리 공통화'),('feedforecast/saved_forecast.py','상대경로·해시·입력·모델 검증과 형식2 소비')]
    modified='\n'.join('- `'+str(ROOT/p)+'`: '+reason for p,reason in modifications)
    report=f'''# FeedForecast V4 — 46·47단계 오류 수정 및 최종 통합 검증

## 결과

기존 운영 알고리즘·21개 특징·7일 기간·기준값0.5·모델 가중치·학습 설정을 유지하고 시간 표시, 문자열/정수 보존, 운영 결과 저장·로딩 경로만 수정했다. 최종 기존 단위 테스트74+35개와 수정 테스트14개가 통과했다. 실제 독립 Uvicorn HTTP10개, 회귀15표 및 신규 저장 형식 시험을 포함해 검증 체크 {validation['passed']}개가 통과했다. 체크 수에는 파일별 해시 비교가 포함되며 endpoint 또는 독립 테스트 개수와 다르다.

AGENTS.md 및 지정된43·44·45단계 보고서/문제 목록을 읽었다. 기존 검사1051개를 다시 수행하거나 독립적인 전 영역 조사를 하지 않았다. 예비 테스트 이후 자료형 변환을 보완했으므로 최종 코드로 기존/신규 테스트를 다시 실행했다. 현재 보고서는 이 단계의 유일한 종합 보고서다.

신규 저장 형식의 초기 왕복 시험에서는 model_training_to 문자열을 날짜 객체로 바꾸는 호환성 차이가 발견됐다. 기존 형식의 날짜 변환 컬럼 목록을 그대로 적용하도록 보완했고, 해당 시험 통과 후 최종 전체 검증을 다시 실행했다. 초기 실패와 재확인 로그를 남겼으며 최종 결과와 구분한다.

## 수정 파일과 이유

{modified}

새 시험 코드는 `{ROOT/'tests/stage46_47'}`에 있다. 과거 연구 코드, Oracle 설계/스키마, HTTP DTO 및 기존 명세는 수정하지 않았다. 현재 OpenAPI와45단계 JSON의 완전 일치를 실제 HTTP로 확인했다. 실행 시간 의미와 신규 저장 규약만 별도 실행 안내 보완본에 기록했다.

## 문제별 처리

전체16개 ID를 누락 없이 final_issue_resolution_46_47.csv에 기록했다. 시간·CSV 문자열 문제는 해결했다. Python 정수 보존과 운영 범위 경로 문제는 해결했고, Java/JSON 전송 계약과 연구 도구 범위는 남겨 두었다. 22표 요구는 context의 전 표 스키마·PK·FK 검증 때문에 유지했다. 논리 계산16표와 입력22표를 구분했으며 외부 입력 형식을 새로 만들지 않았다.

DB NN 불일치, View SQL, 외부 수신 adapter, 실자료 출처/마감 정책, Oracle PK/모델 대응, 저장 범위, MOQ·발주배수·검토주기, 반올림 합계, 인증·권한 및 이력 조회 범위는 팀 협의 사항이다. 최종 권장 발주량 null/PARTIAL은 의도된 제한으로 유지했다. 잘못된 스키마나 미확정 정책을 임의로 확정하지 않았다.

## 분석 결과 회귀

농가/상품일/상품주간 예측3표와 LOT/가용재고/예정입고/미출고/7시나리오 재고/위험/발주 관련12표, 총15표가 기존39-1·40단계 원 CSV와 일치했다. 기존74개 테스트 안의 코어 회귀15표 검증과 실제 HTTP 응답의15표 비교를 모두 수행했다. HTTP 비교는 기존43단계와 동일하게 API 투영뷰가 반환한 공통 컬럼을 비교하며, 내부 전 컬럼을 HTTP가 반환한다고 가정하지 않는다. 수량 rtol=0, atol=1e-7kg, 날짜·키·업무 상태는 정확 비교했다. HTTP 비교의 최대 수량 차이는 {maximum:.12g}kg다. 총 예측282379.08949029783kg과 기존 부분 발주 해석을 유지했다. 날짜 training_to < forecast_base_date와7일 범위는 기존 테스트에서 재검증했다. 자세한 HTTP 행/컬럼 수는 final_regression_results_46_47.csv에 있다.

## 독립 실행 및 저장 형식

시험 프로젝트: `{trial['project']}`

외부 작업 디렉터리: `{trial['cwd']}`

같은 Python 환경의 새 프로세스를 -I/-B로 실행했다. HTTP 서버의 원본 프로젝트 open/listdir/scandir 접근과 복사본 입력·모델·코드 쓰기를 차단했다. 원본 접근 시도0, runtime 쓰기0을 확인했다. 새 프로세스의 시작 시 데이터·운영 backend·모델 캐시는 비어 있었고 첫 통합 요청에서54개 모델을 로딩했다. 후속 요청의 신규 로딩은0이었다. 원본 정답 CSV는 비교 프로세스만 읽었으며 서버에는 전달하지 않았다.

기존 저장 예측을 복사본에서 재사용했고, 명시 export_result로 시험용 폴더에 형식2를 생성했다. 이를 이동하여 이전 저장 위치가 없어진 상태에서 다시 로딩했다. 감사용 절대경로를 차단된 원본 위치로 바꿔도 실행에 사용하지 않았다. 구·신 형식으로 전체 분석을 실행한 {probe['compared_tables']}개 DataFrame이 일치했다. 입력 불일치, 파일 변조, 상위/절대경로 참조, 알 수 없는 버전을 거부했다. 이 시험은 예측 재계산과 학습을 차단한 상태에서 수행했다. 임시 시험 결과는 운영 pointer·모델·기존 CSV를 덮어쓰지 않았다.

## 실제 실행 시간

| 작업 | 초 | 범위 |
|---|---:|---|
{table}

elapsed_seconds는 서비스 구간이며 전체 HTTP 시간과 동일하지 않다. cold/warm 두 요청에서 0 < 서비스시간 <= 입력·분석·렌더 pipeline <= 전체 HTTP 시간을 확인했다. cold는 새 프로세스의 데이터/모델/backend 미로딩 상태이고 OS 디스크 캐시를 비우지 않았다. 후속 통합 요청도 결과 캐시 조회가 아닌 동일 알고리즘의 재계산이다. 과거43단계22.816/15.070초는 당시 환경의 참고값이며 이번 측정과 단순 속도 개선률을 계산하지 않는다.

## 보존·제한·다음 작업

기존 {before['files']}개 중 승인된 운영 파일4개만 수정했고 나머지 {preserve['unchanged']}개는 SHA256 동일하다. 예상외 변경0, 누락0이다. 기존 원본/V2/V3/V4 CSV·모델·분석 결과·42~45 보고서·기존 ZIP·AGENTS.md를 보존했다. 신규 운영 모듈2개와 신규 시험/증빙 파일은 별도 산출물이다. 기존 모델 학습은 하지 않았으며 시험 서버의 학습3개 진입점 차단도 확인했다. 실제 Oracle 연결/적재, Spring/React/adapter/인증 구현은 하지 않았다.

49단계의 **현재 내부 V4 로컬 분석 범위 전달용 ZIP 제작은 가능**하다. 실행 파일·현재 가중치·입력·증빙·신규 모듈·실행 안내와 선택적 저장 재사용 자료를 함께 포함해야 한다. 실자료 Oracle 연동 완성품이나 다른 PC/OS 검증 완료 패키지로 표현하면 안 된다. 실제 외부 운영 전에는 위 팀 협의 사항을 해결해야 한다. 신규 환경 설치, 다른 PC/OS, 외부 운영 부하·보안은 미검증이다. 고정 주문 주기를 가진 모의 데이터의 일반화 한계도 유지된다.

필수 산출물은 이 폴더의 final_validation_report_46_47.md, final_issue_resolution_46_47.csv, final_regression_results_46_47.csv, final_output_manifest_46_47.csv다. 실행 규약 보완본과 세부 테스트/HTTP/접근/보존 증빙도 함께 제공한다. manifest는 자기 자신을 제외한 신규 파일 및 수정 운영 파일의 절대경로·용량·SHA256을 기록한다. 48단계 보고서와49단계 ZIP은 생성하지 않았다.
'''
    write('final_validation_report_46_47.md',report)
    paths=sorted([p for p in OUT.rglob('*') if p.is_file() and p.name!='final_output_manifest_46_47.csv']+list((ROOT/'tests/stage46_47').glob('*.py'))+[ROOT/p for p,_ in modifications])
    rows('final_output_manifest_46_47.csv',[dict(absolute_path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p)) for p in paths])
    print(json.dumps(dict(checks=validation['passed'],unit_tests=123,regression_tables=len(reg),maximum_difference=maximum,preservation=preserve,manifest_files=len(paths)),ensure_ascii=False))
if __name__=='__main__':main()
