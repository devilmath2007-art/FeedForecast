# FastAPI 구조 — 42단계
## 통신 흐름
외부 프로그램/Swagger → localhost Uvicorn → FastAPI Router → Pydantic Request → Resources Dependency → 기존 AnalysisService → AnalysisResult.to_dict → JSON Response. 앞으로 Spring Boot가 HTTP client가 될 수 있지만 이번에는 Spring Boot/React 코드를 작성하지 않았다.

| 절대경로 | 역할 |
|---|---|
| `C:\PythonStudy\FeedForecast\api\__init__.py` | 패키지 선언 |
| `C:\PythonStudy\FeedForecast\api\config.py` | 표시 이름/버전/로컬 주소 |
| `C:\PythonStudy\FeedForecast\api\schemas.py` | Pydantic 요청/응답 및 금지 필드 |
| `C:\PythonStudy\FeedForecast\api\dependencies.py` | 수명별 리소스/읽기 전용 입력 캐시/모델 캐시/계산 직렬화/출력 필터·요약 |
| `C:\PythonStudy\FeedForecast\api\error_handlers.py` | 오류 분류/HTTP 매핑/내부 정보 비노출 |
| `C:\PythonStudy\FeedForecast\api\routes.py` | 기능별 태그의 10개 endpoint와 서비스 호출 |
| `C:\PythonStudy\FeedForecast\api\main.py` | 애플리케이션 팩토리/수명/Router 등록 |
| `C:\PythonStudy\FeedForecast\run_api.py` | IntelliJ와 콘솔 직접 실행 진입점 |

제안의 routers 7개 파일은 현재 10개 endpoint 규모에서 중복 보일러플레이트를 줄이기 위해 api/routes.py 하나로 묶고 태그를 기능별로 구분했다. API 패키지는 7개 Python 파일과 별도 run_api.py다. 계산은 기존 package를 호출하고 재구현하지 않았다. 내부 render 함수는 결과 필터·합계 표시만 하며 예측/재고/발주 정책 계산이 아니다.

## 수명/동시성
lifespan 시작은 서비스와 빈 캐시만 만들며 데이터/모델/전체 분석은 요청 시 지연 로딩한다. 종료 시 메모리 리소스를 해제한다. 동기 def endpoint는 FastAPI threadpool에서 실행하므로 CPU 계산을 event loop에서 직접 수행하지 않는다. 단일 프로세스 RLock으로 동시에 한 개 계산만 진행한다. 같은 분석의 반복 요청 결과 자체를 캐시하지 않고 재계산/직렬화하며 통합 요청 내부에서는 예측 한 번만 실행한다. 기다리는 시간과 계산 시간을 구분한다. 대기열 제한·취소·시간 제한·대규모 부하·다중 프로세스 캐시 일관성은 후속 검토 사항이다.

## 입력/모델 재사용
입력은 byte 해시가 같은 경우만 같은 원본 스냅샷을 사용하고 서비스가 복사한다. 모델은 기존 manager 키를 그대로 사용하며 파일 해시를 재확인한다. data_id와 model_version은 별도다. 저장39-1 예측 재사용은 명시적으로 reuse_saved_forecast=true를 준 경우만 가능하며 인증5표·마감/출처·현재 모델/기준일을 확인한다. 서버가 예측 결과를 임의로 보존/대체하지 않는다. 농가/상품 필터는 전체 검증된 결과에 적용하며 필터 단위만 학습하거나 다른 사업자의 재고로 부족을 해소하지 않는다.

## 보안 범위
localhost 내부 분석 전용. 임의 파일/모델 경로, SQL, 학습/교체, 거래 생성 API 없음. Pydantic extra=forbid, 예외 경로/스택은 클라이언트에 숨기고 개발자 로그만 기록한다. CORS middleware를 추가하지 않았다. 인증/실제 접근 권한은 미구현이므로 사업자 필터는 보안 경계가 아니다. 향후 서비스 간 접근 보호와 요청 크기/대기열 제한은 별도 설계해야 한다. Oracle은 연결하지 않았다.
