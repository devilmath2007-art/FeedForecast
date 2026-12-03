# 60-4 공통 그래프·용어·대시보드 개선 검증

## 완료 범위

- U06: 월별 MAE/RMSE/MAE_7days/Bias/WAPE 그림5개에 A=파랑 막대, B=주황 막대 범례를 명시했다. 회색0 기준선은 범례에서 제외했다. 기존 월별 지표18행만 읽었으며 WAPE는 all_product_cases_micro, 나머지는 product_macro_mean이라는 기존 범위를 유지했다. 원본PNG·지표·연구 코드·모델은 수정하지 않았다. 정정본은 이 폴더 figures에 별도 저장하고 기존 등록ID5개를 연결했다. 두카탈로그는 이5개 항목만 의미상 변경했다.
- U08: 안전재고/부족/미충족량/부분발주4개 용어의 BASE 전용 산식을 현재 선택한 사업자·상품·시나리오 기준으로 바꿨다. 대시보드가 BASE를 사용한다는 업무 의미와 수치·NULL은 유지했다. 단일 사전을 툴팁·하단·전체 사전에서 계속 재사용한다.
- A01: 공통 테마 버튼으로 라이트/다크 전환·로컬 선택 보존을 제공한다. 그래프는 양쪽 모두 흰색 표면·명시적 글자/축 색상을 사용한다. 정적 PNG도 같은 표면을 사용한다.
- A02: 대시보드 사업자 비교 축은 동일 저장 기준일의 전체 사업자·전체 상품 최대값으로 고정한다. 조회 범위에 따른 실제 합계는 그대로 표시한다. M07과 동일한 forecastGraph 함수 및 기존 /web-api/forecast/view의 legacy 저장 결과로 일별7일 그래프를 표시한다. 기준일·모델·예측 실행ID가 대시보드와 일치하는지 확인하며 불일치는 기존 QueryState 실패 정리 경로를 따른다. 새 분석이나 추론은 하지 않는다. 농가/기간 상세 표와 요약 그래프의 의도된 범위 차이는 유지·표시한다.
- A09: 공통 조회형 SVG 그래프의 범례 클릭·터치 또는 Enter/Space로 각 계열을 숨기고 다시 표시한다. 다른 계열과 공통 축·수치는 변하지 않는다. 확대 복제본에도 조작을 다시 연결한다. 정적 원본/정정PNG는 확대·다운로드만 지원하며 범례 조작 미지원임을 화면에 명시한다.153개 저장PNG를 동적 그래프로 재구축하지 않았다.
- A11: 요일 축은 월요일~일요일로 표시한다. 관측점14개 이하의 짧은 기간은 모든 실제 날짜를 표시하고 긴 구간은 중복 없는 대표 눈금을 사용한다. 없는 관측을0으로 생성하지 않는다.
- A12: 예측·재고의 metrics 컨테이너에 공통 반응형 그리드를 적용했다. 넓은 화면 다열, 좁은 화면2열, 매우 좁은 화면1열로 변경한다. 값의 원정밀도와 표시 반올림 규칙은 유지했다.

## 변경 파일

- `C:\PythonStudy\FeedForecast\tests\stage55\test_research_web.py` (modified)
- `C:\PythonStudy\FeedForecast\tests\stage60_4\correct_figures.py` (new)
- `C:\PythonStudy\FeedForecast\tests\stage60_4\test_graph.mjs` (new)
- `C:\PythonStudy\FeedForecast\tests\stage60_4\test_visual.py` (new)
- `C:\PythonStudy\FeedForecast\web\catalog\datasets.json` (modified)
- `C:\PythonStudy\FeedForecast\web\catalog\graph_gallery.json` (modified)
- `C:\PythonStudy\FeedForecast\web\glossary\terms_ko.json` (modified)
- `C:\PythonStudy\FeedForecast\web\static\css\app.css` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\app.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\components\graph.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\execution.js` (modified)
- `C:\PythonStudy\FeedForecast\web\static\js\history.js` (modified)
- `C:\PythonStudy\FeedForecast\web\templates\layout.html` (modified)

정정PNG5개의 정확한 경로·원본/정정본SHA256·저장 지표 문자열·범례는 correction_manifest.json에 기록했다. 코드/카탈로그 변경SHA256은 change_manifest.csv, 차이는 changes.patch, 변경 전 파일은 backup에 있다.

## 실제 검증

- 자동 테스트 총78개 통과: 신규 그래프6개, 신규 저장자료/HTTP/용어 계약4개, 기존51단계32개,55단계 연구조회15개,60-1 상태11개 및 빈결과/OpenAPI1개,60-2 조건6개,60-3 ID3개. 각 로그는 이 폴더에 저장했다. 연구 Evaluation/Pipeline 실행기는 다시 실행하지 않았다. 변경JS4개 syntax 검사도 통과했다.
- 초기55단계 검사는 원본경로만 허용하는 기존1개 단정 때문에 실패했다. 정정본 연결이라는 승인된 계약 변경에 맞춰 original_path를 원본목록과 대조하고 실제 resolve는 현재 path와 대조하도록1줄만 수정했다. 초기 실패 로그(research55_initial.log)와 최종15개 통과 로그를 모두 보존했다. 신규 계약 검사는 별도로5개 정정본의 실제파일·원본 해시·수치·HTTP/다운로드바이트까지 확인한다.
- 브라우저 라이트/다크: 대시보드·확대·일별 예측·재고·비BASE 용어 상세·월별 정정 그림을 실제 화면에서 확인했다. 흰색 그래프 배경과 진한 글자·색상·범례·축·kg/% 단위를 확인했다. 확대125%, 범례 숨기기와 확대창 Enter/Space 복원, MA7만 숨기고 나머지3개 계열 유지가 정상이다.
- 대시보드 전체 합계282379.0894902978267kg, 사업자2 합계96324.8787527387389kg. 필터 전후 축 최대값99798.2765388981kg 유지. 일별 그래프는2026-11-22~28의7개 날짜를 모두 표시한다. API검사는 전체/사업자1/사업자2·상품10의 대시보드 합계와 M07 저장 합계·기준일·실행ID·모델이 일치함을 검증했다(수량차1e-9kg 미만).
- M06 요일7개 이름, M15 NO_FUTURE_RECEIPTS 안전재고 미달25개 및 현재 시나리오 산식을 상세창/하단에서 확인했다.560px 실제 브라우저에서 재고12카드2열·예측2카드2열, 기본 폭에서 재고4열을 확인하고 viewport를 복구했다.
- 정정PNG5개는 합성 검수 이미지 correction_review.png로 전부 시각 확인했다. Bias 음수 부호 및0선, 나머지 kg/WAPE%·월별A/B 막대와 범례가 일치한다. 브라우저에는 MAE 정정본의 올바른 범례를 확인했고 모아보기의 미리보기·확대·정정본 다운로드 연결을 확인했다. 모든5개 HTTP/다운로드 응답은 정정파일 바이트와 일치한다.
- 연결 검증 중 Windows 경로 구분자 차이로 카탈로그가 원본을 가리킨 문제를 수정했다. 기존 이미지 URL의 브라우저 캐시가 남는 것도 실제 확인하여 공통 이미지/미리보기/다운로드에 같은 revision=60-4를 적용했다. 최종 화면에서 정정본 표시를 다시 확인했다. 브라우저 console error/warn0건.

## 보존·미검증·종료

기존 파일은 허용한10개(웹/카탈로그/용어9개와 기존테스트1개) 외 변경·삭제·예상 밖 추가0건이다. 기존자료 보존은 크기/수정시각 대조, 원본PNG5개는SHA256 대조로 확인했다. 전 대용량 데이터·모델을 새로 해시한 것은 아니다. 신규 코드/테스트3개와 이 폴더의 정정/검증 자료만 추가했다. Oracle CSV·원본/V2/V3/V4·모델·기존연구결과·연구코드·ZIP·AGENTS·기존 점검보고서·60-1~3 기록을 보존했다.

실제 연구 재실행·추론·모델 재학습·Oracle 접속·라이브러리 설치0회. 검증서버는 분석/학습/작업 제출을 메모리에서 차단하고 저장GET만 허용했으며 정상 종료했다. 타 컴퓨터·실물 모바일·외부 강제 다크 확장 프로그램·153개PNG 전체 시각 검수는 수행하지 않았다. 정적PNG 계열 토글은 지원 범위에서 제외하고 화면에 명시했다.

미해결: U04/U09/U10/U11/U13, A03/A04/A05/A06/A07/A08/A10. 이들은 이번 단계에서 구현하지 않았다. 60-4 지정 범위까지만 완료하고 종료한다.
