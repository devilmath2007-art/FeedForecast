# FeedForecast V4 — 46·47단계 오류 수정 및 최종 통합 검증

## 결과

기존 운영 알고리즘·21개 특징·7일 기간·기준값0.5·모델 가중치·학습 설정을 유지하고 시간 표시, 문자열/정수 보존, 운영 결과 저장·로딩 경로만 수정했다. 최종 기존 단위 테스트74+35개와 수정 테스트14개가 통과했다. 실제 독립 Uvicorn HTTP10개, 회귀15표 및 신규 저장 형식 시험을 포함해 검증 체크 652개가 통과했다. 체크 수에는 파일별 해시 비교가 포함되며 endpoint 또는 독립 테스트 개수와 다르다.

AGENTS.md 및 지정된43·44·45단계 보고서/문제 목록을 읽었다. 기존 검사1051개를 다시 수행하거나 독립적인 전 영역 조사를 하지 않았다. 예비 테스트 이후 자료형 변환을 보완했으므로 최종 코드로 기존/신규 테스트를 다시 실행했다. 현재 보고서는 이 단계의 유일한 종합 보고서다.

신규 저장 형식의 초기 왕복 시험에서는 model_training_to 문자열을 날짜 객체로 바꾸는 호환성 차이가 발견됐다. 기존 형식의 날짜 변환 컬럼 목록을 그대로 적용하도록 보완했고, 해당 시험 통과 후 최종 전체 검증을 다시 실행했다. 초기 실패와 재확인 로그를 남겼으며 최종 결과와 구분한다.

## 수정 파일과 이유

- `C:\PythonStudy\FeedForecast\feedforecast\contracts.py`: 응답용 child 복제에서 실제 실행 시간 보존
- `C:\PythonStudy\FeedForecast\feedforecast\data_loader.py`: Oracle 매핑에 따른 무손실 CSV/records 변환, 신규·기존 저장 예측 분기 및 로딩 시간
- `C:\PythonStudy\FeedForecast\feedforecast\data_validation.py`: 정수 검증의 float64 우회 제거
- `C:\PythonStudy\FeedForecast\feedforecast\outputs.py`: 운영 예측 명시 저장 시 신규 상대참조 manifest 작성
- `C:\PythonStudy\FeedForecast\feedforecast\value_types.py`: 정확한 Oracle 정수 변환·범위 및 nullable 처리 공통화
- `C:\PythonStudy\FeedForecast\feedforecast\saved_forecast.py`: 상대경로·해시·입력·모델 검증과 형식2 소비

새 시험 코드는 `C:\PythonStudy\FeedForecast\tests\stage46_47`에 있다. 과거 연구 코드, Oracle 설계/스키마, HTTP DTO 및 기존 명세는 수정하지 않았다. 현재 OpenAPI와45단계 JSON의 완전 일치를 실제 HTTP로 확인했다. 실행 시간 의미와 신규 저장 규약만 별도 실행 안내 보완본에 기록했다.

## 문제별 처리

전체16개 ID를 누락 없이 final_issue_resolution_46_47.csv에 기록했다. 시간·CSV 문자열 문제는 해결했다. Python 정수 보존과 운영 범위 경로 문제는 해결했고, Java/JSON 전송 계약과 연구 도구 범위는 남겨 두었다. 22표 요구는 context의 전 표 스키마·PK·FK 검증 때문에 유지했다. 논리 계산16표와 입력22표를 구분했으며 외부 입력 형식을 새로 만들지 않았다.

DB NN 불일치, View SQL, 외부 수신 adapter, 실자료 출처/마감 정책, Oracle PK/모델 대응, 저장 범위, MOQ·발주배수·검토주기, 반올림 합계, 인증·권한 및 이력 조회 범위는 팀 협의 사항이다. 최종 권장 발주량 null/PARTIAL은 의도된 제한으로 유지했다. 잘못된 스키마나 미확정 정책을 임의로 확정하지 않았다.

## 분석 결과 회귀

농가/상품일/상품주간 예측3표와 LOT/가용재고/예정입고/미출고/7시나리오 재고/위험/발주 관련12표, 총15표가 기존39-1·40단계 원 CSV와 일치했다. 기존74개 테스트 안의 코어 회귀15표 검증과 실제 HTTP 응답의15표 비교를 모두 수행했다. HTTP 비교는 기존43단계와 동일하게 API 투영뷰가 반환한 공통 컬럼을 비교하며, 내부 전 컬럼을 HTTP가 반환한다고 가정하지 않는다. 수량 rtol=0, atol=1e-7kg, 날짜·키·업무 상태는 정확 비교했다. HTTP 비교의 최대 수량 차이는 7.27595761418e-12kg다. 총 예측282379.08949029783kg과 기존 부분 발주 해석을 유지했다. 날짜 training_to < forecast_base_date와7일 범위는 기존 테스트에서 재검증했다. 자세한 HTTP 행/컬럼 수는 final_regression_results_46_47.csv에 있다.

## 독립 실행 및 저장 형식

시험 프로젝트: `C:\FeedForecast_Final_Test_46_47_ff6d8f42\Portable Project`

외부 작업 디렉터리: `C:\FeedForecast_Final_Test_46_47_ff6d8f42\External CWD`

같은 Python 환경의 새 프로세스를 -I/-B로 실행했다. HTTP 서버의 원본 프로젝트 open/listdir/scandir 접근과 복사본 입력·모델·코드 쓰기를 차단했다. 원본 접근 시도0, runtime 쓰기0을 확인했다. 새 프로세스의 시작 시 데이터·운영 backend·모델 캐시는 비어 있었고 첫 통합 요청에서54개 모델을 로딩했다. 후속 요청의 신규 로딩은0이었다. 원본 정답 CSV는 비교 프로세스만 읽었으며 서버에는 전달하지 않았다.

기존 저장 예측을 복사본에서 재사용했고, 명시 export_result로 시험용 폴더에 형식2를 생성했다. 이를 이동하여 이전 저장 위치가 없어진 상태에서 다시 로딩했다. 감사용 절대경로를 차단된 원본 위치로 바꿔도 실행에 사용하지 않았다. 구·신 형식으로 전체 분석을 실행한 17개 DataFrame이 일치했다. 입력 불일치, 파일 변조, 상위/절대경로 참조, 알 수 없는 버전을 거부했다. 이 시험은 예측 재계산과 학습을 차단한 상태에서 수행했다. 임시 시험 결과는 운영 pointer·모델·기존 CSV를 덮어쓰지 않았다.

## 실제 실행 시간

| 작업 | 초 | 범위 |
|---|---:|---|
| server_start | 0.813851 | new_process_until_ready |
| health | 0.078839 | actual_local_HTTP_including_body_read |
| cold_full_HTTP | 25.664960 | actual_local_HTTP_including_body_read |
| warm_full_HTTP | 12.816318 | actual_local_HTTP_including_body_read |
| cold_service | 16.625000 | service_input_and_computation |
| cold_pipeline | 25.575249 | input_service_and_render |
| cold_json | 0.752758 | render_to_dict |
| warm_service | 11.938000 | service_input_and_computation |
| warm_pipeline | 12.750624 | input_service_and_render |
| warm_json | 0.758067 | render_to_dict |
| /api/v1/status | 1.891743 | actual_local_HTTP_including_body_read |
| /api/v1/data/status | 1.973250 | actual_local_HTTP_including_body_read |
| /api/v1/models/current | 0.200945 | actual_local_HTTP_including_body_read |
| /openapi.json | 0.026669 | actual_local_HTTP_including_body_read |
| demand_HTTP | 5.666681 | actual_local_HTTP_including_body_read |
| inventory/projection_reuse_HTTP | 12.089235 | actual_local_HTTP_including_body_read |
| inventory/risk_reuse_HTTP | 11.188921 | actual_local_HTTP_including_body_read |
| purchase/recommendation_reuse_HTTP | 13.355006 | actual_local_HTTP_including_body_read |
| evaluation_HTTP | 0.041941 | actual_local_HTTP_including_body_read |

elapsed_seconds는 서비스 구간이며 전체 HTTP 시간과 동일하지 않다. cold/warm 두 요청에서 0 < 서비스시간 <= 입력·분석·렌더 pipeline <= 전체 HTTP 시간을 확인했다. cold는 새 프로세스의 데이터/모델/backend 미로딩 상태이고 OS 디스크 캐시를 비우지 않았다. 후속 통합 요청도 결과 캐시 조회가 아닌 동일 알고리즘의 재계산이다. 과거43단계22.816/15.070초는 당시 환경의 참고값이며 이번 측정과 단순 속도 개선률을 계산하지 않는다.

## 보존·제한·다음 작업

기존 2562개 중 승인된 운영 파일4개만 수정했고 나머지 2558개는 SHA256 동일하다. 예상외 변경0, 누락0이다. 기존 원본/V2/V3/V4 CSV·모델·분석 결과·42~45 보고서·기존 ZIP·AGENTS.md를 보존했다. 신규 운영 모듈2개와 신규 시험/증빙 파일은 별도 산출물이다. 기존 모델 학습은 하지 않았으며 시험 서버의 학습3개 진입점 차단도 확인했다. 실제 Oracle 연결/적재, Spring/React/adapter/인증 구현은 하지 않았다.

49단계의 **현재 내부 V4 로컬 분석 범위 전달용 ZIP 제작은 가능**하다. 실행 파일·현재 가중치·입력·증빙·신규 모듈·실행 안내와 선택적 저장 재사용 자료를 함께 포함해야 한다. 실자료 Oracle 연동 완성품이나 다른 PC/OS 검증 완료 패키지로 표현하면 안 된다. 실제 외부 운영 전에는 위 팀 협의 사항을 해결해야 한다. 신규 환경 설치, 다른 PC/OS, 외부 운영 부하·보안은 미검증이다. 고정 주문 주기를 가진 모의 데이터의 일반화 한계도 유지된다.

필수 산출물은 이 폴더의 final_validation_report_46_47.md, final_issue_resolution_46_47.csv, final_regression_results_46_47.csv, final_output_manifest_46_47.csv다. 실행 규약 보완본과 세부 테스트/HTTP/접근/보존 증빙도 함께 제공한다. manifest는 자기 자신을 제외한 신규 파일 및 수정 운영 파일의 절대경로·용량·SHA256을 기록한다. 48단계 보고서와49단계 ZIP은 생성하지 않았다.
