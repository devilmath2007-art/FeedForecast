"""52단계에서 실제 사용하는 기술 용어를 단일 사전에 추가한다."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[2];PATH=ROOT/'web/glossary/terms_ko.json'
def first(name):
    with (ROOT/'data/processed_v4/web_stage_52/views'/name).open(encoding='utf-8-sig') as f:return next(csv.DictReader(f))
def main():
    terms=json.loads(PATH.read_text(encoding='utf-8'));ids={t['term_id'] for t in terms};s=first('statistics.csv');farm=first('farm_statistics.csv');h=first('herd_monthly.csv');corr=first('product_correlation.csv');reg=first('regression_saved.csv')
    source='data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv 및 해당 analysis_v4/04~12 기존 코드'
    definitions=[
('PK','Primary Key','Primary=기본, Key=키','기본키','행을 유일하게 식별하는 키입니다.','중복 없음; NULL 없음','table_summary와 V4 검증 보고서의 PK 검증을 확인합니다.','저장된 데이터 품질 확인','행수와 키 유일성은 다른 조건입니다.','현재 Oracle에 실제 적용됐다는 증거와 CSV 검증을 구분합니다.'),
('FK','Foreign Key','Foreign=외부, Key=키','외래키','다른 표의 키를 참조하는 값입니다.','참조값 ∈ 부모표의 키','농가·상품·사업자 연결의 근거를 기존 V4 검증에서 확인합니다.','농가/상품/사업자 자료 연결','같은 ID 형식뿐 아니라 소속 사업자도 일치해야 합니다.','키가 있다고 과거 상태 이력이 확보되는 것은 아닙니다.'),
('identifier','Identifier','Identify=식별하다, -er=식별하는 값','식별번호','사업자·농가·상품을 구분하는 값입니다.','숫자형 키도 웹에서는 손실 없는 문자열로 전달','farms.farm_id와 원본 F코드를 별도로 표시합니다.','표·필터·참조 연결','크기나 평균을 분석할 수량이 아닙니다.','JavaScript Number로19자리 ID를 변환하지 않습니다.'),
('allocation','Quantity Allocation','Quantity=수량, Allocation=배분','수량 배분','기존 사료 수량을 성장 단계별 상품으로 분할한 처리입니다.','단계별 수량 합 = 기존 상품 수량','v3_v4_comparison.csv에서 v3_kg/v4_kg/difference_kg를 비교합니다.','V3→V4 상품 분할','분할했다고 전체 수요가3배가 되는 것이 아닙니다.','모의 배분을 실제 농가 급여량의 독립 관측으로 해석하지 않습니다.'),
('feeding-stage','Feeding Stage','Feeding=급여·사육, Stage=단계','사육 성장 단계','육성기·비육 전기·비육 후기의 분류입니다.','전체 두수 = 육성기 + 비육 전기 + 비육 후기',f"원본월 {h['source_month']} · 농가 {h['source_farm_code']}의 전체 두수 {h['head_count']}를 단계별로 비교합니다.",'두수·상품 분류·배분','GROWING/EARLY_FATTENING/LATE_FATTENING을 구분합니다.','같은 주문이 단계 상품으로 분할되어 주문일을 공유할 수 있습니다.'),
('package-weight','Package Weight','Package=포장, Weight=중량','포장 중량','상품 한 포장에 대응하도록 설정한 테스트 중량입니다.','포장 입력의 kg 환산에 사용','product_id_mapping.csv의 package_weight_kg를 참조합니다.','V4 상품 설명','기존 거래 수량은 이미kg입니다.','기존 수요·소비·거래량에 다시 곱하거나 나누지 않습니다.'),
('confirmed-order','Confirmed Order','Confirmed=확정된, Order=주문','확정 주문','상태가 CONFIRMED인 주문입니다.','주문 수요 = 확정·승인 출처 주문의 일별 수량 합','52단계 표는 V4 확정 SIMULATED 주문과 기존 일별 수요를 사용합니다.','일별 수요·농가 주문 분석','DRAFT/CANCELLED와 구분합니다.','현재 모의 snapshot의 상태이며 과거 확정 시각 복원과 다릅니다.'),
('simulated','Simulated Data','Simulated=모의 생성된, Data=자료','모의 자료','시스템 시험과 분석을 위해 생성한 자료입니다.','data_source = SIMULATED','현재 V4 원자료의 출처 라벨을 유지합니다.','V4 웹 기초/농가 분석','실제 업무 자료나 외부 조사 자료가 아닙니다.','높은 회귀/예측 성능을 실제 현장으로 일반화하지 않습니다.'),
('aggregation','Aggregation','Aggregate=모아서 집계하다','집계','같은 기준의 여러 관측을 합계나 평균 등으로 요약합니다.','월 수요 = 해당 달 일별 수요 합','monthly/yearly 표의 observed_days로 포함 일수를 확인합니다.','일·월·연 수요','합계와 일평균은 다른 단위입니다.','평균의 평균이 가중 평균과 같다고 가정하지 않습니다.'),
('calendar-year','Calendar Year','Calendar=달력, Year=해','달력 연도','1월1일부터12월31일까지의 구분입니다.','연 수요 = 해당 달력 연도의 관측 일별 합','yearly 표는2021~2026의 관측 구간을 포함합니다.','연도별 수요','관측이 시작/종료되는 해는1년 전체가 아닙니다.','부분연도를 완전한 연도처럼 비교하지 않습니다.'),
('partial-period','Partial Period','Partial=일부, Period=기간','부분 기간','달·연도 전체 중 일부 날짜만 관측된 기간입니다.','observed_days < 해당 달/연의 전체 일수','2021-11의 관측은2021-11-22부터 시작합니다.','월·연 자료의 범위 해석','적은 합계가 수요 감소가 아니라 짧은 관측기간 때문일 수 있습니다.','정적 월/연 표의 날짜 필터는 버킷 시작일 기준입니다.'),
('mean','Arithmetic Mean','Arithmetic=산술, Mean=평균','산술평균','값의 합을 관측 수로 나눈 값입니다.','mean = Σx / n',f"상품 {s['product_id']} 전체 기간: {s['total_kg']}kg / {s['days']}일 = {s['mean_kg']}kg/일.",'상품별 평균 수요','모든 확인된0 수요일도 포함합니다.','극단값·분포·관측 범위를 함께 확인합니다.'),
('variance','Sample Variance','Sample=표본, Variance=분산','표본분산','평균으로부터의 제곱 편차를 표본 자유도로 나눈 값입니다.','s² = Σ(x−평균)² / (n−1)',f"상품 {s['product_id']} 조회용 표의 variance_kg2={s['variance_kg2']}kg².",'05 통계 보완: 기존 로그에 없던 분산','단위는kg²이며 표준편차의 제곱입니다.','n<2이면 NULL입니다. 반올림된 로그 std를 제곱해 원분산으로 쓰지 않습니다.'),
('std','Sample Standard Deviation','Sample=표본, Standard=표준, Deviation=편차','표본표준편차','표본분산의 제곱근으로 나타낸 산포입니다.','s = √s² (ddof=1)',f"상품 {s['product_id']} std_kg={s['std_kg']}kg.",'수요·주문 간격의 변동','수요 std의 단위는kg, 간격 std는일입니다.','n<2이면 NULL이며 변동이0인 것과 다릅니다.'),
('CV','Coefficient of Variation','Coefficient=계수, Variation=변동','변동계수','평균 대비 표준편차의 비율입니다.','CV = std / mean ×100%',f"상품 {s['product_id']} CV={s['cv_percent']}%.",'수요 규모가 다른 상품의 상대 변동 비교','평균이 작으면 비율이 크게 나타날 수 있습니다.','평균0에서는 미정의 NULL입니다.'),
('median','Median','Median=가운데 위치','중앙값','정렬된 관측의 가운데 값입니다.','짝수 표본이면 중앙 두 값의 평균','farm_statistics의 interval_median을 실제 주문 간격 중앙값으로 표시합니다.','주문 간격·수요 분포','평균과 함께 보면 극단 간격의 영향을 구분할 수 있습니다.','표본이 적으면 대표성이 제한됩니다.'),
('sample-size','Sample Size','Sample=표본·관측, Size=크기','관측 수','계산에 실제 포함된 관측의 개수입니다.','n = 포함된 관측 수',f"상관표의 선택 상품쌍 sample_count={corr['sample_count']}일.",'통계/상관/부분기간 해석','농가 수·주문 사건 수·날짜 수를 혼동하지 않습니다.','누락 자료를0으로 채워 관측 수를 늘리지 않습니다.'),
('zero-demand','Zero Demand','Zero=0, Demand=수요','무주문일·0 수요','관측된 일별 수요량이 실제0인 날짜입니다.','zero_rate = zero_days / days ×100%',f"상품 {s['product_id']} 무주문일은 {s['zero_days']}일.",'전체 달력일 수요 통계','주문이 없었던 확인 날짜와 자료 미수집은 다릅니다.','누락 날짜를 임의0으로 만드는 용어가 아닙니다.'),
('correlation','Pearson Correlation','Pearson=상관계수 명칭, Correlation=상관','피어슨 상관계수','짝지어진 두 수량의 선형 동반 변화를 나타냅니다.','r = 공분산(x,y) / (std(x)std(y))',f"사업자 {corr['business_id']} 상품 {corr['product_id']}/{corr['other_product_id']} 전체 기간 r={corr['pearson_r']}.",'상품쌍 수요·주문/소비 관계','−1~1 범위이며0은 선형 관계가 약함을 뜻합니다.','인과성을 뜻하지 않으며 상수열·표본 부족에서는 NULL입니다.'),
('scatter','Scatter Plot','Scatter=흩어진, Plot=그림','산점도','짝지어진 두 값의 관측을 점으로 표시한 그래프입니다.','점 하나 = 같은 날짜 또는 같은 농가의(x,y)','상품쌍은 동일 날짜, 농가 분석은 같은 농가·상품의 요약값을 점으로 사용합니다.','상품 상관·주기·소비·두수 연구','축의 단위와 점의 분석 단위를 확인합니다.','점이 가까워 보여도 회귀 학습/인과 검증이 된 것은 아닙니다.'),
('rolling-window','Rolling Window','Rolling=이동하는, Window=관측 창','이동 관측 창','날짜를 전진시키며 최근 일정 관측 구간을 사용하는 방식입니다.','MA n = 최근 n개 확인 관측의 평균','MA7/14/30의 처음 n−1개는 관측 부족 NULL로 보존합니다.','상품별 이동평균','표시 기간 앞의 관측도 평균 계산에 필요할 수 있습니다.','선택 기간만 잘라 평균을 다시 초기화하지 않습니다.'),
('causality','Causality','Cause=원인, Causality=인과성','인과관계','한 변화가 다른 변화를 일으킨다는 관계입니다.','상관/회귀 적합도 ≠ 인과성','두수와 주문량 관계는 모의 생성 구조·다른 변수와 함께 해석합니다.','회귀/상관 연구의 해석 한계','높은 r이나 R²만으로 인과를 확정할 수 없습니다.','이번 조회는 새로운 인과 실험이나 처치 효과 검증이 아닙니다.'),
('paired-observation','Paired Observation','Paired=짝지어진, Observation=관측','짝지어진 관측','같은 키나 날짜에서 두 값이 모두 확보된 관측입니다.','상품쌍: 같은 날짜의 수요 두 값','다른 날짜의 수요를 순서만 맞춰 산점도로 만들지 않습니다.','상품쌍 상관','pairwise complete 관측 수를 함께 표시합니다.','한 값이 없으면 짝을 제외하며0으로 보충하지 않습니다.'),
('herd','Herd Head Count','Herd=사육 집단, Head Count=두수','사육 두수','농가가 사육하는 소의 수입니다.','전체 = 육성기 + 비육 전기 + 비육 후기',f"원본 농가 {h['source_farm_code']} · {h['source_month']}: {h['growing']}+{h['early_fattening']}+{h['late_fattening']}={h['head_count']}마리.",'원본 월별 두수/단계와 V4 ID 연결','kg 단위 수요와 다른 수량입니다.','원본 모의 두수이며 미래 실제 사육 계획이 아닙니다.'),
('farm-code','Original Farm Code','Original=원본, Farm=농가, Code=코드','원본 농가 코드','F001 같은 원본 문자열 식별자입니다.','farm_name 끝의 F코드 ↔ 원본 farm_id',f"원본 {h['source_farm_code']} ↔ V4 farm_id={h['farm_id']}.",'원본 두수와 V4 농가 연결','원본 코드를 숫자 ID와 별도 열에 표시합니다.','앞자리0을 없애거나 코드가 같다고 다른 버전 ID를 그대로 연결하지 않습니다.'),
('source-month','Source Month','Source=원본·출처, Month=월','원본 관측 월','원본 두수 자료의 관측 월입니다.','원본 월 시작일 +1421일 = V4 대응 기준일',f"원본 {h['source_month']} → 대응 기준일 {h['date']}.",'월별 두수 대응','이동 후 날짜는 달력월 첫날이 아닐 수 있습니다.','대응 기준일을 V4 월평균이 측정된 달로 바꾸어 표시하지 않습니다.'),
('date-shift','Date Shift','Date=날짜, Shift=이동','날짜 이동 규칙','원본 날짜와 V4 대응 날짜 사이의 고정 이동입니다.','V4 대응일 = 원본일 +1421일',f"원본월 {h['source_month']}의 대응일 {h['date']}를 표에서 확인합니다.",'원본 두수·생성 기간 설명','원본 날짜와 이동 날짜를 나란히 보여 줍니다.','모든 날짜 문자열을 다시1421일 이동하지 않습니다. 이미 V4인 날짜는 보존합니다.'),
('as-of','As-of Availability','As of=특정 기준 시점, Availability=이용 가능','시점별 이용 가능성','해당 기준일까지 확보됐다고 볼 수 있는 정보의 범위입니다.','월 정보의 보수적 이용일 = 다음 원본월 시작일+1421일',f"원본월 {h['source_month']}의 보수적 이용가능일은 {h['available_date']}.",'원본 월별 두수와 예측의 정보 시점','전체 기간 설명용 두수 평균과 예측 시점 이용정보를 구분합니다.','실제 공개 시각이 기록된 것으로 주장하지 않습니다.'),
('cycle','Order Interval','Order=주문, Interval=간격','주문 간격','연속된 일별 주문 사건 날짜의 차이입니다.','간격 = 다음 주문일 − 이전 주문일',f"농가 {farm['farm_id']} 상품 {farm['product_id']} 평균 간격={farm['interval_mean']}일.",'농가 주문 주기 통계','동일 날짜 복수 주문을 하나의 사건으로 합산합니다.','첫 주문의 이전 간격은 NULL이며 고정 주기 모의 자료라는 한계가 있습니다.'),
('order-quantity','Order Quantity','Order=주문, Quantity=수량','1회 주문량','같은 날짜 주문 사건의 합산 수량입니다.','평균1회량 = 일별 주문 사건 수량 합 / 사건 수',f"농가 {farm['farm_id']} 상품 {farm['product_id']} 평균1회량={farm['qty_mean_kg']}kg.",'간격·주문량 산점도','일평균 주문량과 단위 기간이 다릅니다.','상품 단계 분할로 동일 사건 날짜가 여러 상품에 나타날 수 있습니다.'),
('consumption','Feed Consumption','Feed=사료, Consumption=소비','사료 소비량','농가·상품·날짜에 기록된 소비 수량입니다.','관측일 일평균 = 소비량 합 / 관측일 수',f"농가 {farm['farm_id']} 상품 {farm['product_id']} 일평균={farm['daily_consumption_mean_kg']}kg.",'주문과 소비의 장기 비교','주문은 간헐적이고 소비는 일별 관측입니다.','미수집 날짜를0으로 넣지 않습니다. 현재 자료는 모의 출처입니다.'),
('regression','Linear Regression','Linear=선형, Regression=회귀','선형회귀','설명변수와 반응 수량 사이의 선형 관계를 적합한 방법입니다.','y = 절편 + Σ(계수×설명변수)','기존09 모델 A=간격, B=두수, C=두수×간격, D=단계별 두수×간격의 저장 결과를 표시합니다.','기존 회귀 연구 연결','조회 화면에서 새 계수를 적합하지 않습니다.','전체 기간 설명용 적합과 미래 예측 성능을 구분합니다.'),
('R2','Coefficient of Determination','Coefficient=계수, Determination=설명 정도','결정계수','모형이 반응값의 변동을 설명하는 적합도 지표입니다.','R² = 1−잔차제곱합/전체제곱합',f"기존09 로그: {reg['product_name']} 모델{reg['model']} R²={reg['r2']}.",'저장 회귀 A/B/C/D 비교','1에 가까우면 해당 표본에서 적합도가 높습니다.','음수가 될 수도 있고, 높아도 인과성·독립 예측 성능을 보장하지 않습니다.'),
('coefficient','Regression Coefficient','Regression=회귀, Coefficient=계수','회귀계수','선형식에서 각 설명변수에 곱하는 값입니다.','y = b0 + b1x1 + …','기존09 로그의 단계별 계수와37-1 학습기간 소비 계수를 별도 표로 제공합니다.','기존 회귀/소비 계수 연결','변수 단위와 상관·중복 정보를 함께 봅니다.','표시4자리 로그에서 원래 학습 계수를 복원했다고 주장하지 않습니다.'),
('intercept','Intercept','Intercept=축과 만나는 값','절편','설명변수가0일 때 선형식의 상수항입니다.','y = b0 + … 에서 b0','기존09 C/D의 절편을 로그 표시값 그대로 제공합니다.','저장 회귀 해석','적합 범위 밖의0 두수 의미를 실제로 확정하지 않습니다.','절편이 없는37-1 모형과 구분합니다.'),
('interaction','Interaction Product','Interaction=함께 작용, Product=곱','변수 곱','설명변수 두 개를 곱해 만든 파생량입니다.','두수×간격 = 평균 두수 × 평균 주문 간격','farm_statistics의 head_interval과 단계별 *_interval을 표시합니다.','회귀 모델 C/D의 입력 설명','단위는마리·일입니다.','원인 기여가 독립적으로 식별됐다는 뜻이 아닙니다.'),
('residual','Residual','Residual=남은 차이','잔차·오차 차이','실제값과 모형/기준량 사이의 남은 차이입니다.','이 화면 order_error = 평균 주문량 − 소비 기반 추정 주문량','order_error_kg는 기존10의 수량 차이 정의를 사용합니다.','주문/소비 관계','Bias의 예측−실제 부호와 같은 것으로 단정하지 않습니다.','학습 잔차와 단순 수량 차이의 정의를 화면별로 확인합니다.'),
('relative-difference','Relative Difference','Relative=기준 대비, Difference=차이','상대 차이 비율','기준량에 대한 수량 차이의 비율입니다.','(주문 총량−소비 총량)/소비 총량×100%','farm_statistics의 difference_rate_percent를 표시합니다.','주문·소비량 비교','부호는 주문이 소비보다 큰지 작은지를 뜻합니다.','분모0이면 NULL입니다. 실제 농가 잔량으로 해석하지 않습니다.'),
('cycle-quantity','Consumption-based Cycle Quantity','Consumption-based=소비 기반, Cycle=주기, Quantity=수량','소비 기반 주기 주문량','일평균 소비량에 평균 주문 간격을 곱한 비교용 수량입니다.','예상1회량 = 일평균 소비량 × 평균 간격','expected_order_qty_kg와 qty_mean_kg를 비교합니다.','기존10 주문/소비 연구','평가 예측이 아니라 전체 기간의 설명용 비교입니다.','초기 잔량·배송/입고 시점이 없어 농가 재고를 확정하지 못합니다.'),
('weekday','Day of Week','Day=날, Week=주','요일','월요일부터 일요일까지의 구분입니다.','요일별 일평균 = 해당 요일 수량 합 / 실제 해당 요일 일수','weekday 표는0=월요일~6=일요일입니다.','요일별 주문 패턴','요일별 달력일 수 차이를 보정합니다.','다른 달력/영업일 정책을 임의 적용하지 않습니다.'),
('descriptive-statistics','Descriptive Statistics','Descriptive=자료를 설명하는, Statistics=통계','기술통계','관측 자료의 분포와 관계를 요약한 통계입니다.','합계·평균·분산·상관 등','52단계의 조회용 표/그래프는 기존 관측 자료를 요약합니다.','기초 통계 화면','모델 예측·추가 학습과 구분합니다.','전체 기간을 요약한 수치를 미래 성능으로 제시하지 않습니다.')]
    definitions.extend([
      ('date','Observation / Bucket Date','Observation=관측, Bucket=집계 구간, Date=날짜','관측일·집계 기준일','일별 관측일 또는 월·연 집계 구간의 시작일입니다.','일별: 관측 날짜 / 월·연: 집계 구간 시작일','monthly의2021-11-01은 해당11월의 관측 합계이며 첫 실제 관측일은2021-11-22입니다.','일·월·연 수요와 이동평균 날짜','원본 두수의1421일 이동 기준일과 구분합니다.','이미 V4인 날짜를 다시 이동하지 않습니다.'),
      ('per-head-day','Order Quantity per Head per Day','Quantity=수량, per=당, Head=마리, Day=일','마리·일 환산 주문량','평균1회 주문량을 평균 두수×평균 주문 간격으로 나눈 설명용 비율입니다.','qty_mean_kg / (head_mean×interval_mean)',f"농가 {farm['farm_id']} 상품 {farm['product_id']}의 환산량={farm['qty_per_head_day_kg']}kg/마리/일.",'기존09 두수·주기·주문량 연구','전체 기간 주문량의 환산값이며 관측된 한 마리 급여량과 다릅니다.','분모0이면 NULL이고 미래 예측계수로 그대로 사용하지 않습니다.')])
    for id,en,words,ko,definition,formula,example,usage,interpretation,limits in definitions:
        if id in ids:continue
        terms.append(dict(term_id=id,english=en,word_meanings=words,korean=ko,definition=definition,formula=formula,example=example,project_usage=usage,interpretation=interpretation,limitations=limits,source=source,aliases=[id,en,ko],schema_version=1));ids.add(id)
    PATH.write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding='utf-8')
    pages=json.loads((ROOT/'web/catalog/basic_pages.json').read_text(encoding='utf-8'));assert all(set(p['term_ids'])<=ids for p in pages)
    registry=json.loads((ROOT/'web/catalog/datasets.json').read_text(encoding='utf-8'))
    for item in registry:
        if item.get('basic') and item['kind']=='csv':
            if item.get('date_column')=='date':item['column_terms']['date']='date-shift' if item['id']=='basic_herd_monthly' else 'date'
            item['column_terms']['feeding_stage']='feeding-stage'
            if item['id']=='basic_farm_statistics':item['column_terms']['qty_per_head_day_kg']='per-head-day'
            with (ROOT/item['path']).open(encoding='utf-8-sig') as f:columns=next(csv.reader(f))
            for col in columns:
                if col.endswith('_id') or col in ['old_product_id','new_product_id']:item['column_terms'][col]='identifier'
                elif col in ['slope']:item['column_terms'][col]='coefficient'
                elif col=='intercept':item['column_terms'][col]='intercept'
                elif col.startswith('interval_'):item['column_terms'][col]='cycle'
                elif col.endswith('_kg') and col not in item['column_terms']:item['column_terms'][col]='kg'
                elif col in ['days','rows','checks','failures','order_days','zero_days','calendar_days','sample_count','observed_days','consumption_days','head_count','growing','early_fattening','late_fattening']:item['column_precision'][col]=0
    (ROOT/'web/catalog/datasets.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(total=len(terms),added=len(terms)-18),ensure_ascii=False))
if __name__=='__main__':main()
