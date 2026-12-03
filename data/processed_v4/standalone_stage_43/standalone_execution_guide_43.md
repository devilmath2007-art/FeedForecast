# 실행 안내 초안 — 43단계
이 문서는45/49단계 최종 전달 명세/ZIP이 아니다. 시험 복사본 자체도 최종 배포본이 아니다.
검증 Python3.12.16(현재 설치환경)과 dependency 문서/requirements 후보를 참고한다. 새 환경 설치는 아직 검증하지 않았다. 모델은 동일 numpy/pandas/sklearn/joblib 버전으로 검증했다.

필수 구조: run_api.py, api/, feedforecast/, 분석 순수정의4파일을 둔 analysis_v4/, etl/oracle_v3_schema.json, data/oracle_v4의22CSV와 인증/정책 증빙, data/oracle_v3/reports/date_checks.csv, data/operational_models_v4_39_1/latest.json 및 현재 version/metadata.json·54가중치. 선택 CLI/출력2모듈과 저장예측 pointer/실행JSON/3CSV는 copy manifest에 별도로 표시했다. 모델명/버전을 바꿔 요청을 억지로 충족하거나 자동 재학습하지 않는다.

실제 시험 주소: http://127.0.0.1:8122, Swagger http://127.0.0.1:8122/docs (검증 후 서버 종료).

현재 사용자 환경의 직접 실행 예시:
```powershell
Set-Location -LiteralPath 'C:\FeedForecast_Standalone_Test_43\External Working Directory'
& 'C:\Users\User\.conda\envs\condamin\python.exe' -B -X utf8 'C:\FeedForecast_Standalone_Test_43\FeedForecast Portable Copy\run_api.py'
```
위 진입점 기본 포트는8000이다. 실제 검증 서버는 충돌 방지를 위해 빈 임시 포트8122에서 같은 app을 실행했다.

임의 사용자/다른 Python 위치에 적용하는 일반 예시:
```powershell
# 아래 이름은 자리표시자이므로 전달받은 실제 경로로 바꾼다.
& '<Python interpreter path>\python.exe' -B -X utf8 '<Copied project>\run_api.py'
# 프로젝트 외부 cwd + 포트 변경:
& '<Python interpreter path>\python.exe' -I -B -X utf8 -m uvicorn api.main:app --app-dir '<Copied project>' --host 127.0.0.1 --port 8001
```
기본 주소127.0.0.1:8000, /docs, /redoc, /openapi.json. 외부 공개0.0.0.0을 사용하지 않는다. Ctrl+C로 자신이 시작한 서버만 종료한다. 포트 충돌은 `Get-NetTCPConnection -LocalPort 8000 -State Listen`으로 확인하고 다른 프로그램을 종료하지 말고 다른 빈 포트를 지정한다.

IntelliJ를 쓰려면 Script path를 복사본 run_api.py로, 인터프리터를 본인의 호환 Python으로 설정한다. Working directory는 복사본 root가 편리하지만 __file__ 기준 동작으로 외부 cwd도 가능하다. Python 모듈 Uvicorn을 직접 실행하면 --app-dir를 복사본으로 지정한다. 별도 IDE 파일은 필요하지 않다.


Swagger에서 Try it out → body {} → Execute로 통합 분석. 첫 요청에는 모델/데이터 준비 시간이 포함된다. `detail:"farm"`은 농가/LOT 등 상세를 늘리고 `reuse_saved_forecast:true`는 같은 입력/모델/기준일의 복사된 저장예측 옵션이다. PARTIAL/최종 발주량 null은 정상 업무 제한이며 실제 거래 생성이 아니다.
모델 누락: latest.json → version/metadata.json → model_mapping 각 file과 sha256 확인. 데이터 누락:22CSV/헤더/인증 reports/두 정책CSV/스키마 확인. /health는 서버 생존만 의미하고 /api/v1/status 및 /api/v1/data/status의503은 실제 분석 미준비를 나타낸다. 상세 스택은 개발 로그에만 있고 API는 내부경로를 노출하지 않는다.
