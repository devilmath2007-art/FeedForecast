# 경로 조사 — 43단계
실행 소스의 원 프로젝트/사용자 절대경로 문자열 정적 검색 결과: 0개.
```json
[]
```
문서 예시의 C:\Users\User/condamin 경로는 안내용이며 소스의 인터프리터 하드코딩과 다르다. 기본 데이터/스키마/모델 루트는 __file__/Path 또는 Settings 주입값이다. 독립 시험은 Python -I로 PYTHONPATH와 현재 디렉터리 import 영향을 제외하고 복사본 root만 명시 추가했다. 실행 cwd `C:\FeedForecast_Standalone_Test_43\External Working Directory`는 프로젝트 밖이다. 공백 포함 실제 root `C:\FeedForecast_Standalone_Test_43\FeedForecast Portable Copy`.

## 확인한 문제와 최소 수정
기존 load_saved_forecast(directory=None)는 latest_forecast_39_1.json의 archive_directory 원 PC 절대경로를 읽었다. 기본 계산은 정상 이동하지만 이 선택 옵션을 단순 복사하면 원 프로젝트 자료를 읽을 수 있었다. 사용자 허용 범위에 따라 feedforecast/data_loader.py 한 파일에서 현재 root/data/processed_v4/date_rule_39_1/runs/version/base/실행폴더명으로 결정하도록 변경했다. 경로 이탈도 거부한다. 명시 directory 인자는 유지한다. 거래/예측/metadata/모델/하이퍼파라미터와 기존 결과 파일은 바꾸지 않았다.

변경 전 소스 source_before/data_loader.py, 차이 path_fix_43.diff, 전후 해시 source_change_hashes_43.json. 기존109개 테스트 재통과, 시험 복사본의 선택 저장예측 재사용 HTTP3개도 통과했다. 원래 pointer JSON의 절대경로 문자열을 그대로 복사해도 원본 프로젝트에 접근하지 않는 것을 감사로 확인했다.

## 실제 접근 감사
시험 서버는 sys.addaudithook로 원 프로젝트의 open/listdir/scandir 및 수정 접근을 즉시 거부하도록 했다. 원 프로젝트 접근 시도0, 실행 입력/모델/소스 쓰기 시도0, 자기 CSV22개와 모델54개 실제 파일 open 확인. module_origins도 복사본/공유 Python 환경이고 원 프로젝트 모듈을 불러오지 않았다. Python audit는 별도 프로세스 안에서 적용한 검증 수단이며 OS 전체 수준 보안 샌드박스라는 주장은 하지 않는다. 비교용 원 결과를 읽는 원본 측 검증 프로세스는 이 차단 대상이 아니며 시험 서버의 입력과 구분했다.
