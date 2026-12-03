# 기존 코드 구조 조사 — 41단계

각 항목은 실제 파일을 AST로 읽어 조사했다. 함수 이름과 줄 번호는 현재 원본 기준이다. 전체 연구 코드는 실행하지 않았다.


## 16_3_two_stage_rf_forecast.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\16_3_two_stage_rf_forecast.py`

연구용 2단계 RF 학습/예측. Oracle5표와 가공 학습/평가, common 특징을 사용하고 연구 CSV/모델 저장. 운영 요청에서는 실행하지 않음.

외부 호출 가능 정의: classification:L10, main:L14

의존 import: `from pathlib import Path; import importlib.util, json, time; import numpy as np; import pandas as pd; from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor; from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix, brier_score_loss`

최상위 호출 표현(정의 본문 제외):

- `L8 spec = importlib.util.spec_from_file_location('additional_common', Path(__file__).with_name('16_additional_common.py'))`
- `L8 a = importlib.util.module_from_spec(spec)`
- `L8 spec.loader.exec_module(a)`

학습/저장/그래프/진입 호출 위치 조사: `a.fitted, a.save, a.write_json, json.dumps, main, models.mkdir`


## 17_model_comparison.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\17_model_comparison.py`

기존 16개 모델 결과를 읽어 종합 비교/선정 보고. 비교 연구용 파일 저장과 그래프는 운영 계산에서 제외.

외부 호출 가능 정의: read:L32, save:L33, write:L34, check:L35, preserve:L41, verify:L54, measures:L57, macro_metrics:L68, attach_errors:L71, sum_first:L74, md:L76, load_and_validate:L82, comparison_tables:L122, bootstrap:L173, operational:L212, make_figures:L244, graph_notes:L290, reports:L323, main:L466

의존 import: `from pathlib import Path; import hashlib, json, time, re; import numpy as np; import pandas as pd; from sklearn.metrics import mean_absolute_error, mean_squared_error; import matplotlib; import matplotlib.pyplot as plt`

최상위 호출 표현(정의 본문 제외):

- `L10 matplotlib.use('Agg')`
- `L13 ROOT = Path(__file__).resolve().parent.parent`
- `L27 MODELS = [m for ms in REGISTRY.values() for m in ms]`

학습/저장/그래프/진입 호출 위치 조사: `(DATA / 'model_comparison_completion_v4.json').write_text, (DATA / 'model_selection_decision_v4.json').write_text, (DATA / name).write_text, FIG.mkdir, ax.plot, df.to_csv, fig.savefig, json.dumps, macro.loc[TOP, metric].plot.bar, main, matplotlib.use, path.write_text, plt.subplots, save, write`


## 18_future_demand_forecast.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\18_future_demand_forecast.py`

39단계 운영 예측 진입점. operational 및 reporting 연결. 원래 실행 진입점 보존.

외부 호출 가능 정의: 진입점 위임만 있음

의존 import: `import sys; from date_rule_revision_v4 import main`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `main`


## operational_forecast_v4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\operational_forecast_v4.py`

CSV5표/마감 metadata → 정규화·완료일·배열·21변수·모델·농가/상품/주간 표. 학습/저장 함수는 명시 실행 전용. 예측 계산 재사용.

외부 호출 가능 정의: now:L21, token:L22, digest:L23, atomic_json:L24, ForecastError:L26, require:L29, snapshot:L32, verify_preserved:L46, read_csv_input:L52, normalize:L71, coverage_for:L95, choose_origin:L111, prepare:L128, feature_adapter:L141, base_features:L148, expand:L151, scope_pairs:L162, load_metadata:L163, load_pair:L172, training_window:L180, train:L190, predict:L230

의존 import: `from pathlib import Path; from datetime import datetime, timezone, timedelta; from decimal import Decimal, ROUND_HALF_UP; import importlib.util, json, hashlib, uuid, sys, time, platform; import numpy as np; import pandas as pd; import sklearn, joblib; from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor`

최상위 호출 표현(정의 본문 제외):

- `L13 ROOT = Path(__file__).resolve().parent.parent`
- `L17 PARAMS = dict(n_estimators=100, max_depth=12, min_samples_leaf=5, random_state=42, n_jobs=-1)`

학습/저장/그래프/진입 호출 위치 조사: `(data['fingerprint'] + json.dumps(PARAMS, sort_keys=True) + FEATURE_CONTRACT + str(forecast_base) + str(_inclusive_research)).encode, combos.to_csv, combos.to_csv(index=False).encode, directory.mkdir, estimator.fit, hashlib.sha256((data['fingerprint'] + json.dumps(PARAMS, sort_keys=True) + FEATURE_CONTRACT + str(forecast_base) + str(_inclusive_research)).encode()).hexdigest, joblib.dump, json.dumps, path.parent.mkdir, root.mkdir, tmp.write_text`


## future_forecast_reporting_v4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\future_forecast_reporting_v4.py`

예측/메타데이터 → CSV/Markdown/그래프. import 시 matplotlib backend 설정도 있어 기본 계산에서 제외.

외부 호출 가능 정의: save:L13, md:L14, aggregate:L19, graph_files:L26, oracle_mapping:L48, publish_forecast:L72, reports:L93, input_contract:L213, manifest:L244

의존 import: `from pathlib import Path; import json, hashlib, shutil, time; from decimal import Decimal, ROUND_HALF_UP; import numpy as np; import pandas as pd; import matplotlib; import matplotlib.pyplot as plt; import operational_forecast_v4 as e`

최상위 호출 표현(정의 본문 제외):

- `L8 matplotlib.use('Agg')`

학습/저장/그래프/진입 호출 위치 조사: `(e.DATA / 'future_input_contract_v4.md').write_text, (folder / 'future_demand_brief_v4.md').write_text, (folder / 'future_demand_forecast_report_v4.md').write_text, (folder / 'future_demand_validation_v4.md').write_text, (folder / 'future_oracle_mapping_v4.md').write_text, archive.mkdir, ax.plot, destination.mkdir, fig.savefig, folder.mkdir, frame.to_csv, matplotlib.use, plt.subplots, save, second.plot`


## date_rule_revision_v4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\date_rule_revision_v4.py`

39-1 엄격 날짜 학습/예측·보존·검증 흐름. 기존 결과 생성 진입점 보존, stage41에서 main 호출하지 않음.

외부 호출 가능 정의: save:L12, preserved:L16, record_changes:L22, metrics:L38, metric_tables:L44, historical_actual:L56, predict_and_publish:L64, compare_future:L85, study:L104, audit_existing_evaluation:L128, main:L138

의존 import: `from pathlib import Path; import argparse, ast, copy, difflib, json, time, hashlib; import numpy as np; import pandas as pd; import operational_forecast_v4 as e`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `(OUT / (source.stem + '_changes_39_1.diff')).write_text, df.to_csv, folder.mkdir, json.dumps, main, path.parent.mkdir, save`


## date_rule_revision_reports_v4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\date_rule_revision_reports_v4.py`

39-1 결과 보고서/그래프 저장. 운영 계산에서 제외.

외부 호출 가능 정의: md:L15, validate:L21, graphs:L124, manifest:L144, report:L151

의존 import: `from pathlib import Path; from unittest.mock import patch; import copy, json, time; import numpy as np; import pandas as pd; import matplotlib; import matplotlib.pyplot as plt; import operational_forecast_v4 as e; import date_rule_revision_v4 as r`

최상위 호출 표현(정의 본문 제외):

- `L8 matplotlib.use('Agg')`

학습/저장/그래프/진입 호출 위치 조사: `(OUT / 'date_rule_revision_brief_39_1.md').write_text, (OUT / 'date_rule_revision_report_39_1.md').write_text, (OUT / 'validation_report_39_1.md').write_text, axes[1].plot, fig.savefig, folder.mkdir, matplotlib.use, plt.subplots, r.save`


## 19_inventory_projection.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\19_inventory_projection.py`

inventory_analysis.main(1) 실행 진입점. 계산과 연구 출력이 묶여 있어 순수 함수만 재사용.

외부 호출 가능 정의: 진입점 위임만 있음

의존 import: `from inventory_stage40_runner import main`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `main`


## 20_inventory_risk_analysis.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\20_inventory_risk_analysis.py`

inventory_analysis.main(2) 실행 진입점. 기존 보고서 보존.

외부 호출 가능 정의: 진입점 위임만 있음

의존 import: `from inventory_stage40_runner import main`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `main`


## 21_purchase_recommendation.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\21_purchase_recommendation.py`

inventory_analysis.main(3) 실행 진입점. 실제 발주를 생성하지 않음.

외부 호출 가능 정의: 진입점 위임만 있음

의존 import: `from inventory_stage40_runner import main`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `main`


## inventory_analysis_v4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\inventory_analysis_v4.py`

22표+예측+마감 metadata → 컨텍스트/LOT/예정/7시나리오/위험/발주 후보. import 최상위 스키마 읽기와 bare import 의존. 순수 정의만 연결.

외부 호출 가능 정의: require:L14, sha:L16, json_write:L17, save:L19, preserved:L21, date:L25, cents:L26, known_by:L27, read_inputs:L36, context:L57, current_and_pending:L91, schedules:L133, simulate_product:L155, project:L173, risk:L185, supplier_candidates:L193, recommend:L202

의존 import: `from pathlib import Path; from datetime import datetime, timezone, timedelta; import json, hashlib, copy, math; import numpy as np; import pandas as pd; import operational_forecast_v4 as demand`

최상위 호출 표현(정의 본문 제외):

- `L9 ROOT = Path(__file__).resolve().parent.parent`
- `L11 TABLES = list(json.loads((ROOT / 'etl/oracle_v3_schema.json').read_text(encoding='utf-8')))`

학습/저장/그래프/진입 호출 위치 조사: `back.remaining_kg.ge, back.remaining_kg.ge(0).all, back[back.remaining_kg > 0].copy, df.to_csv, g.expired_remaining_kg.sum, json.dumps, path.parent.mkdir, path.write_text, pending.remaining_kg.ge, pending.remaining_kg.ge(0).all, pending[pending.remaining_kg > 0].copy`


## inventory_stage40_tests.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\inventory_stage40_tests.py`

별도 거래 fixture와 과거 검증. fixture 함수만 읽어 메모리 테스트에 사용, 원본 테스트 main은 실행하지 않음.

외부 호출 가능 정의: fixture:L7, run_tests:L28

의존 import: `import copy, json; import numpy as np; import pandas as pd; import inventory_analysis_v4 as a`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `sim.expired_remaining_kg.sum`


## 22_model_stability_validation.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\22_model_stability_validation.py`

40-4 전체 연구 실행, 모델 학습·통계·보고서 연결. stage41에서 실행하지 않음.

외부 호출 가능 정의: main:L7

의존 import: `import argparse, json, time; from pathlib import Path; import pandas as pd; import model_stability_core_40_4 as c`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `c.save, c.write, json.dumps, main, stream.write`


## model_stability_core_40_4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\model_stability_core_40_4.py`

월별 검증용 모델/예측 연구. 기존 162개 검증 모델 및 연구 결과 보존.

외부 호출 가능 정의: save:L12, read:L13, write:L14, check:L15, preserved:L16, plan:L18, origins_for:L19, audit:L23, train_months:L59, prepare_shared:L73, batch_predict:L79

의존 import: `from pathlib import Path; import json, time, hashlib; import numpy as np; import pandas as pd; import joblib; import operational_forecast_v4 as e`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `(OUT / 'existing_validation_audit_40_4.md').write_text, df.to_csv, json.dumps, root.mkdir, save, write`


## model_stability_stats_40_4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\model_stability_stats_40_4.py`

검증 예측 → measures/sum_first/지표/부트스트랩 등. measures/sum_first 두 순수 함수만 재사용.

외부 호출 가능 정의: measures:L10, sum_first:L17, metrics_tables:L20, class_and_quantity:L53, distributions_and_examples:L66, bootstrap:L76, validate:L102

의존 import: `import time, json; import numpy as np; import pandas as pd; from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, brier_score_loss, mean_absolute_error, mean_squared_error; import model_stability_core_40_4 as c`

최상위 호출 표현(정의 본문 제외):

- 없음

학습/저장/그래프/진입 호출 위치 조사: `c.save, c.write`


## model_stability_reporting_40_4.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\model_stability_reporting_40_4.py`

40-4 연구 그림/보고서 저장. 자동 실행/재생성하지 않음.

외부 호출 가능 정의: md:L12, figures:L17, manifest:L62, report:L66

의존 import: `from pathlib import Path; import json, time; import numpy as np; import pandas as pd; import matplotlib; import matplotlib.pyplot as plt; import model_stability_core_40_4 as c; from model_stability_stats_40_4 import METRICS`

최상위 호출 표현(정의 본문 제외):

- `L7 matplotlib.use('Agg')`

학습/저장/그래프/진입 호출 위치 조사: `(c.OUT / 'model_stability_brief_40_4.md').write_text, (c.OUT / 'model_stability_report_40_4.md').write_text, (c.OUT / 'model_stability_validation_40_4.md').write_text, ax.plot, axes[0].plot, axes[1].boxplot, c.save, cls[['Accuracy', 'Precision', 'Recall', 'F1', 'Brier']].T.plot.bar, cls[['FP', 'FN']].T.plot.bar, d.groupby(['model', 'feature']).importance.mean().unstack('model').plot.bar, d.pivot(index='group', columns='arm', values='MAE').plot.bar, fig.savefig, folder.mkdir, json.dumps, matplotlib.use, matrix.plot.bar, plt.subplots, reg[['MAE', 'RMSE']].T.plot.bar, sample.groupby(['month', 'arm']).seconds.sum().unstack('arm').plot.bar`


## 16_additional_common.py

절대경로: `C:\PythonStudy\FeedForecast\analysis_v4\16_additional_common.py`

기존 rolling/compute_base 특징 정의. import 최상위 WORK.mkdir가 있으므로 원본 AST 함수 정의만 컴파일하여 계산 본문 그대로 사용.

외부 호출 가능 정의: save:L17, read:L18, write_json:L19, snapshot:L21, verify_protection:L34, source_signature:L39, rolling:L45, compute_base:L52, load_shared:L80, expanded:L110, design:L117, mutation_design:L125, fitted:L142, probe_indices:L151, probe_x:L152, finish_results:L161, grouped_metrics:L174, markdown:L187

의존 import: `from pathlib import Path; import importlib.util, json, hashlib, time, warnings; import numpy as np; import pandas as pd; import joblib; from sklearn.metrics import mean_absolute_error, mean_squared_error`

최상위 호출 표현(정의 본문 제외):

- `L9 ROOT = Path(__file__).resolve().parent.parent`
- `L10 WORK.mkdir(exist_ok=True)`
- `L11 spec = importlib.util.spec_from_file_location('additional_prior371', ROOT / 'analysis_v4/16_1_extended_rf_forecast.py')`
- `L12 prior = importlib.util.module_from_spec(spec)`
- `L12 spec.loader.exec_module(prior)`
- `L13 PARAMS = prior.PARAMS.copy()`

학습/저장/그래프/진입 호출 위치 조사: `WORK.mkdir, estimator.fit, hashlib.sha256(json.dumps({str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, sort_keys=True).encode()).hexdigest, info.write_text, joblib.dump, json.dumps, json.dumps({str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, sort_keys=True).encode, meta.write_text, np.save, prior.save, save, tmp.write_text, write_json`


## 공통 함수와 중복 처리
operational.normalize/choose_origin/training_window/prepare/base_features/predict/load_metadata/load_pair/train이 데이터·날짜·모델의 기준이다. inventory.context/current_and_pending/project/risk/recommend가 거래와 위험/발주의 기준이다. 연구 실행 진입점들은 같은 자료 읽기/모델 로딩/출력 흐름을 반복하지만 새 서비스는 입력을 한 번 준비하고 예측을 한 번만 계산한다.

## import 부수 효과 판단과 대응
기존 연구 파일을 일괄 import하지 않는다. 16_additional_common의 최상위 WORK.mkdir와 reporting의 matplotlib backend 설정이 확인되어 이를 실행하지 않는다. operational은 최초 요청에서만 로딩하며 import만으로 fit/predict/파일 생성이 발생하는 구조가 아니다. 신규 패키지 전체 모듈을 새 프로세스에서 import하면서 mkdir/write_text/write_bytes를 차단하고 연결부 캐시가 빈 상태인지 확인한다.

_legacy는 원본 함수 AST 정의를 읽어 그대로 컴파일하며 알고리즘 본문을 재작성하지 않는다. operational.predict/base_features/train은 원래 코드 객체에 로딩 함수 등 외부 의존만 주입한 별도 함수로 호출한다. 원본 전역 변수 monkeypatch와 sys.path 변경을 하지 않는다. 기존 함수명/변수 계약이 달라지면 회귀 검증을 다시 해야 한다.
