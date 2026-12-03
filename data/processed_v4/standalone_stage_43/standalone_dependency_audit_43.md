# Python 의존성 조사 — 43단계
현재 Python: `3.12.16 | packaged by Anaconda, Inc. | (main, Oct 26 2026, 20:13:05) [MSC v.1942 64 bit (AMD64)]`
실제 인터프리터: `C:\Users\User\.conda\envs\condamin\python.exe`. 이 경로는 이번 시험에 선택한 환경이며 코드가 이 사용자/환경 이름을 강제하는 것은 아니다.

직접 runtime import: fastapi, uvicorn, pydantic, numpy, pandas, scikit-learn, joblib. 아래는 현재 플랫폼/extra 없는 기본 marker 조건을 평가한 배포 의존성 폐쇄이며 설치된 전체 패키지를 나열한 pip freeze가 아니다.

| 라이브러리 | 현재 설치 버전 |
|---|---|
| annotated-doc | 0.0.6 |
| annotated-types | 0.8.0 |
| anyio | 4.16.0 |
| click | 8.5.1 |
| cloudpickle | 3.1.2 |
| fastapi | 0.163.1 |
| h11 | 0.16.0 |
| httptools | 0.9.0 |
| idna | 3.20 |
| joblib | 1.6.0 |
| narwhals | 2.28.0 |
| numpy | 2.5.5 |
| opentelemetry-api | 1.45.2 |
| pandas | 3.1.1 |
| pydantic | 2.14.3 |
| pydantic-core | 2.50.4 |
| python-dateutil | 4.0.0 |
| scikit-learn | 1.9.1 |
| scipy | 1.18.1 |
| starlette | 1.10.0 |
| threadpoolctl | 3.8.0 |
| typing-extensions | 4.16.0 |
| typing-inspection | 0.4.5 |
| tzdata | 2026.6 |
| uvicorn | 0.54.0 |
| websockets | 17.4 |

설치 후보 standalone_requirements_43.txt는 이 목록의 현재 버전을 pin한다. 패키지 metadata의 Requires-Dist 간선은 dependency_evidence_43.json에 보존했다. Uvicorn auto 설정을 별도 Config.load로 조사한 결과 현재 httptools HTTP와 websockets 프로토콜을 선택했다. 이 두 선택 extra도 측정조건 재현용으로 후보에 구분해 포함했다. core HTTP는 h11 대체가 가능하고 WebSocket endpoint는 없으므로 이 둘을 분석알고리즘의 필수 라이브러리라고 분류하지 않는다. 세부 optional_protocol_probe_43.json. Windows/Python3.12 환경 기준이며 다른 OS/Python에서 marker/바이너리 wheel/시스템 런타임이 달라질 수 있다. packaging은 이번 의존성 조사에 사용했고 httpx는 TestClient 전용, matplotlib는 연구 그래프 전용이다. 런타임 간접 의존성으로 별도 요구될 때만 requirements에 포함된다. 표준라이브러리 asyncio/pathlib/json/unittest/socket/urllib는 pip 패키지가 아니다.

## 모델 호환성
저장 모델 Python: `3.12.16 | packaged by Anaconda, Inc. | (main, Oct 26 2026, 20:13:05) [MSC v.1942 64 bit (AMD64)]`
저장/현재 라이브러리 비교:
```json
{
  "numpy": {
    "saved": "2.5.5",
    "installed": "2.5.5",
    "match": true
  },
  "pandas": {
    "saved": "3.1.1",
    "installed": "3.1.1",
    "match": true
  },
  "scikit_learn": {
    "saved": "1.9.1",
    "installed": "1.9.1",
    "match": true
  },
  "joblib": {
    "saved": "1.6.0",
    "installed": "1.6.0",
    "match": true
  }
}
```
실제로 복사된 현재54개 joblib 모델이 이 환경에서 로딩되고 예측했다. sklearn 다른 버전/다른 Python/OS에서 호환된다는 주장은 하지 않는다. model pickle/joblib 파일은 신뢰된 현재 해시를 확인한 자료만 사용한다. 후보 requirements의 신규 가상환경 설치/실행은 미검증이다. 기존 환경에 설치·업데이트·삭제를 하지 않았다.
