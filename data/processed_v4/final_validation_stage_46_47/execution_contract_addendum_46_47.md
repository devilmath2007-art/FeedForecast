# 실행 및 저장 규약 보완 — 46·47단계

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
