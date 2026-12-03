"""V4 공유용 정책 문서와 검증 보고서를 현재 실행 결과로 작성한다."""
import shutil,json,hashlib
from v4_common import *

def mdtable(df):
    columns=list(df);lines=['| '+' | '.join(columns)+' |','| '+' | '.join(['---']*len(columns))+' |']
    for row in df.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.4f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)
def write(path,text):path.write_text(text+'\n',encoding='utf-8')

def main():
    validation=json.loads((REPORT/'validation_summary.json').read_text(encoding='utf-8'));ai=json.loads((REPORT/'ai_validation_summary.json').read_text(encoding='utf-8'))
    assert validation['status']==ai['status']=='PASS'
    products=read('products',OUT);mapping=pd.read_csv(REPORT/'product_id_mapping.csv');po=read('purchase_order_items');newpo=read('purchase_order_items',OUT);oldsp=read('supplier_products').set_index('supplier_product_id');oldproducts=read('products').set_index('product_id')
    source_multiple={'P001':1000,'P002':2000,'P003':2000};rows=[]
    lineage=pd.read_csv(REPORT/'transaction_id_mapping.csv');links=lineage[lineage.table=='purchase_order_items'];newparent=links.set_index('new_id').old_id
    split=newpo.assign(old_id=newpo.purchase_order_item_id.map(newparent),stage=newpo.supplier_product_id.map(read('supplier_products',OUT).set_index('supplier_product_id').product_id).map(products.set_index('product_id').feeding_stage)).pivot(index='old_id',columns='stage',values='ordered_qty_kg').fillna(0)
    for r in po.itertuples():
        p=int(oldsp.loc[r.supplier_product_id,'product_id']);code=oldproducts.loc[p,'product_code'];mult=source_multiple[code];stages=split.loc[r.purchase_order_item_id]
        rows.append(dict(old_purchase_order_item_id=r.purchase_order_item_id,purchase_order_id=r.purchase_order_id,old_product_id=p,product_code=code,business_id=oldproducts.loc[p,'business_id'],supplier_id=oldsp.loc[r.supplier_product_id,'supplier_id'],original_multiple_kg=mult,v3_ordered_kg=r.ordered_qty_kg,v4_total_kg=float(stages.sum()),GROWING_kg=stages.GROWING,EARLY_FATTENING_kg=stages.EARLY_FATTENING,LATE_FATTENING_kg=stages.LATE_FATTENING,original_multiple_valid=cents(r.ordered_qty_kg)%(mult*100)==0,all_stage_quantities_multiple=all(cents(x)%(mult*100)==0 for x in stages)))
    multiples=pd.DataFrame(rows);assert multiples.original_multiple_valid.all() and (cseries(multiples.v3_ordered_kg)==cseries(multiples.v4_total_kg)).all();save(multiples,REPORT/'purchase_multiple_comparison.csv')
    ref=REPORT/'reference';ref.mkdir(exist_ok=True)
    for file in ['stage_profiles.csv','farm_monthly_herd.csv']:shutil.copyfile(ROOT/'data/original'/file,ref/file)
    shutil.copyfile(ROOT/'data/integrated/inventory_policy.csv',ref/'v2_inventory_policy.csv')
    shutil.copyfile(ROOT/'data/oracle_v3/reports/supplier_product_policy.csv',ref/'v3_supplier_product_policy.csv')
    coef=read('stage_coefficients',REPORT);original=pd.read_csv(ROOT/'data/original/stage_profiles.csv');cols=['rice_straw_kg_head_day','concentrate_kg_head_day','corn_silage_as_fed_kg_head_day'];cmp=[]
    for i,stage in enumerate(STAGES):
        for j,p in enumerate(['P001','P002','P003']):
            cmp.append(dict(stage=stage,product_code=p,original_profile_mean=float(original.iloc[i][cols[j]]),replayed_reference_mean=float(coef.iloc[i][p]),rounded_4_matches=round(float(coef.iloc[i][p]),4)==float(original.iloc[i][cols[j]])))
    coefficients=pd.DataFrame(cmp);assert coefficients.rounded_4_matches.all();save(coefficients,REPORT/'stage_coefficient_comparison.csv','%.12f')
    catalog='# 성장 단계별 상품명·상품 코드\n\n같은 코드는 서로 다른 사업자에게 허용되며 UNIQUE(business_id,product_code)를 유지한다. 전체 product_id는 1~27로 중복되지 않는다. 축종은 한우, 포장 중량은 테스트 설정이다. kg 수량에 포장 중량을 다시 곱하거나 나누지 않는다.\n\n'+mdtable(mapping[['business_id','old_product_id','new_product_id','product_code','product_name','feeding_stage','package_weight_kg','safety_stock_kg']])
    write(OUT/'product_catalog.md',catalog)
    allocation='''# 생성 및 수량 배분 기준

## 원본 재현 근거

원본 generate.py 파일을 수정하거나 실행하여 원본을 덮어쓰지 않았다. 별도 replay_original_v4.py에서 원본 코드를 메모리에서 읽고 write 함수를 메모리 수집으로 바꾸었다. 난수 시드 20261125, 난수 호출 순서, 단계별 reference 행 무작위 추출, 월별 배합사료 계수, 일별 잡음과 원래 반올림을 그대로 유지했다.

farm_daily_consumption, farm_orders, farm_monthly_herd, farms, stage_profiles의 값과 행 순서가 원본과 정확히 일치했다. 재현 결과는 data/processed_v4/replay_validation_v4.csv에 별도 저장했고 공유본에는 reports/replay_validation.csv로 제공한다. 회귀 추정 계수 1.7818 등은 사용하지 않았다.

원본 평균 계수(육성기/비육 전기/비육 후기)는 볏짚 1.7951/1.4044/1.0061, 배합사료 3.9493/7.4363/10.2107, 사일리지 12.9811/13.1334/12.9359다. 실제 원 생성은 이 평균을 단순 곱한 방식이 아니라 단계별 개체 모의 자료를 무작위 추출한 방식이다. V4는 재현에서 추출한 단계별 중간 기여를 우선 사용하므로 단순 두수×평균 가중치 방식보다 원래 난수 변동을 반영한다. 계수 대조는 stage_coefficient_comparison.csv, 평균 전체 정밀도는 stage_coefficients.csv에 기록한다.

## 소비와 주문

V3 0.01kg 소비량 각각을 원본 단계별 중간 기여 비율로 나누고 최대 잔여법으로 정수 센트를 배분한다. 소수 잔여 동률은 G/E/L 순이다. 단계 합계는 V3 각 행과 정확히 같다. 원본 농가·원본 날짜를 먼저 연결하므로 이동된 연월로 두수를 잘못 연결하지 않는다. 두수가 0인 단계의 직접 소비는 0이다.

농가/기존 사료별로 직전 주문 다음 날부터 이번 주문 당일까지 단계별 소비를 누적한다. 최초 주문은 원본 2018-01-01부터 누적한다. 해당 누적 비율로 V3 주문량을 나눈 후 누적값을 비운다. 원 주문 날짜와 주문 주기는 그대로 유지한다. 월 경계를 넘는 주문은 이전 달의 소비 단계도 포함할 수 있으므로 주문일 현재 두수가 0이라는 이유만으로 그 단계의 주문을 강제로 0으로 만들지 않는다. 미래 소비량은 주문 배분에 쓰지 않는다.

V4에서 0kg 소비 행은 관측된 0의 의미로 유지하되 주문·발주·입고·출고 상세와 원장은 0kg 행을 만들지 않는다. 소수 둘째 자리 합계의 차이는 0이다. rounding_differences.csv는 원 소비 비율의 이상적 센트와 실제 배분 센트의 차이이며 재고 조정 기록이 아니다.

## 거래 및 재고 연결

주문의 단계별 한도 안에서 기존 출고 상세 수량을 나눈다. LOT별 단계 유입량은 그 LOT에서 배분된 모든 출고량과 단계별 기말잔량의 합으로 정한다. 원 LOT 기말잔량은 최초 30일 사업자/기존 사료별 단계 기여 비율로 배분한다. 이를 입고 상세와 초기 원장에 연결한다. 발주 상세는 해당 발주의 단계별 입고량과 원 미입고량의 단계별 배분을 합산한다. 헤더 ID/날짜는 V3와 바이트 단위로 유지한다. 공급업체 소속 및 발주 업체는 바뀌지 않는다.

이는 기존 실적을 일관된 모의 성장 단계 상품에 귀속하는 사후 분류 방식이며 당시의 실제 제조·구매 의사결정을 재현한 사실은 아니다. 미래 출고 이력이 LOT 분류에 반영되므로 이 분류를 인과적인 재고 추천 모형의 과거 설명변수로 해석하면 안 된다. AI 수요 예측은 주문 배분으로 만든 타깃과 기준일 이전 주문 이력만 사용하며 LOT/미래 두수/미래 소비를 설명변수로 사용하지 않는다.

안전재고는 기존 사업자/사료의 설정 합계가 유지되도록 최초 30일 단계별 기여로 나눈다. 기존 원본의 초기 정책 자체가 최초 30일 평균을 이용한 모의 준비용 정책이라는 한계를 유지하며, 이를 과거 실시간 정책 평가에 쓰지 않는다. 포장 중량과 공급 상태는 기존 설정을 계승하고 재고량/안전재고를 3배 복제하지 않는다.

## 발주 배수와 검토 기간

기존 볏짚 1000kg, 배합사료/사일리지 2000kg는 원 상품 단위 발주의 정책이다. 하나의 원 발주를 성장 단계 상세로 나눈 뒤 상세마다 이 배수를 다시 강제하면 총발주량이 증가하므로 적용하지 않았다. 각 신규 상세는 배수 미만 또는 배수의 정수가 아닐 수 있지만 원 발주별 세 단계 합계는 기존 수량과 원 발주 배수 조건을 정확히 만족한다. purchase_multiple_comparison.csv에 모든 발주의 원 배수와 신규 단계별 수량을 기록한다. supplier_products 설계에 발주 배수 컬럼을 추가하지 않았다. 향후 새 성장 단계 상품의 독립 발주 MOQ/묶음 발주 정책은 개발자 C·D와 팀 협의가 필요하다.

원본 검토 기간 replenishment_cycle_days=5, 안전재고 정책, 공급업체별 납기/발주 배수 및 원 월별 사육 두수는 reports/reference에 읽기 전용 참고 사본으로 보존한다. 이 사본은 Oracle 22개 테이블 적재 대상이 아니다.

## 날짜와 유통기한

V4는 이미 1421일 이동된 V3 업무 날짜를 재이동하지 않는다. 원본 날짜/두수 연결 때만 V3 날짜에서 1421일을 뺀다. 제조일은 NULL을 유지하고 유통기한·품질 상태·상태 시각은 각 원 LOT에서 그대로 계승한다. V3 모의 유통기한은 원 입고일부터 볏짚 365일, 배합사료 180일, 사일리지 365일이다. 과거 출고 당시 유통기한, 전 원장 순서의 음수 재고 및 원 LOT 기말잔량을 검증한다. 가상 조정 원장을 추가하지 않는다.
'''
    write(OUT/'allocation_policy.md',allocation)
    changes='''# V3 → V4 변경 사항

- 사업자별 3개 상품에서 성장 단계별 9개 상품, 전체 9→27상품으로 확장했다.
- 상품 코드는 P001/P002/P003에 -G/-E/-L을 붙이고 feeding_stage ALL을 GROWING/EARLY_FATTENING/LATE_FATTENING으로 바꿨다.
- 공급업체는 6개를 유지하고 공급 관계만 18→54로 확장했다.
- 소비·거래·LOT·원장을 단계별로 분할했으며 원 거래 수량과 날짜를 변경하지 않았다. 원거래/신규 상세 ID 대응은 transaction_id_mapping.csv에 기록한다.
- 소비량 164340→493020행, 일별 수요 16434→49302행, 예측 설정 18→54행이다.
- 사업자/농가/공급업체 및 거래 헤더와 빈 5개 테이블은 기존 파일을 그대로 재사용했다. 실제 행 수는 validation_report.md 참조.
- Oracle 22개 테이블과 HWP에 정의된 6개 View의 구조를 변경하지 않았다. 별도 최종 DDL 파일은 제공되지 않아 실제 최종 DDL과의 대조·Oracle 적재 검증은 미실시다.
- 기존 analysis 및 data/processed의 V3 결과는 보존하고 analysis_v4, data/processed_v4, V4 전용 etl 파일만 추가했다. 원본 분석 01~03은 원본 분석이므로 재작성하지 않았고 03은 현재 빈 파일이다. 04~15 V4 사본을 실행해 Random Forest까지 재검증했으며 37단계 이후는 수행하지 않았다.
'''
    write(OUT/'v3_v4_changes.md',changes)
    load=(V3/'reports/oracle_load_order.md').read_text(encoding='utf-8').replace('column_mapping.csv','동일한 HWP 테이블 명세 및 이 문서의 기본값 규약').replace('# Oracle 입력 순서 및 기본값/IDENTITY 전략','# Oracle V4 입력 순서 및 기본값/IDENTITY 전략')
    load+='\n성장 단계 세 상품은 기존 하나의 상품과 다른 ID를 갖는다. V3와 V4를 같은 테이블에 단순 append하면 PK/UK 충돌과 중복 거래가 생기므로 별도 빈 테스트 스키마에서 적재한다. reports/reference의 참고 CSV는 적재하지 않는다.\n'
    write(REPORT/'oracle_load_order.md',load)
    shutil.copyfile(PROC/'replay_validation_v4.csv',REPORT/'replay_validation.csv')
    perf=pd.read_csv(REPORT/'ai_model_performance.csv');same=pd.read_csv(REPORT/'ai_same_feed_summary.csv');importance=pd.read_csv(REPORT/'rf_feature_importance_summary.csv')
    ai_report=f'''# AI 분석 재검증 (Random Forest까지)

검증 {ai['checks']}개 PASS. 학습 2021-11-22~2025-11-20, 평가 2025-11-21~2026-11-21. 학습 39420행, 평가 9882행. 360개 기준일 × 향후 7일. 이동평균 272160행, Random Forest 68040행, RF 모델 27개를 실제 학습했다. 기존 12변수, n_estimators=100, max_depth=12, min_samples_leaf=5, random_state=42, n_jobs=-1을 유지했다. 각 기준일까지 확인한 실제 주문량만 특징에 사용한다. 예측 호출은 같은 특징 행렬을 일괄 처리하여 스레드 반복 비용만 줄였다.

기존 코드 04~15의 V4 사본 12개가 모두 정상 종료했다. 원래의 원본 분석 01~03과 V3 결과는 보존했다. 제공된 작업 지침에서 말한 36단계 범위인 Random Forest까지 수행했으며 37단계 이후 기능은 수행하지 않았다. 별도의 1~36 개별 단계 번호 목록은 제공되지 않았다.

## 성장 단계 상품별 점수의 동일 비중 평균 (kg)

{mdtable(perf)}

## V3와 동일한 기존 9개 사업자/사료 단위로 합산한 비교 (kg)

{mdtable(same)}

성장 단계별로 수량이 작아진 점수를 V3와 단순 비교해 개선이라고 주장하지 않는다. 동일 사료로 합산하면 RF 일별 MAE/RMSE는 V3보다 증가하고 7일 누적 MAE는 감소했다. 이동평균은 선형 합산으로 동일 점수가 된다. 따라서 모든 지표에서 개선된 모델이 아니다.

## 설명변수 중요도 평균

{mdtable(importance)}

## 해석의 한계

데이터는 실제 관측값이 아닌 모의 자료다. 원본의 고정 주문 주기, 이미 탐색한 평가 자료, 성장 단계별 생성 구조를 반영한다. 회귀계수를 이용한 재배분은 하지 않았지만, 생성 구조를 재현한 모의 자료를 대상으로 한 회귀 설명력도 독립적인 실측 검증 성과가 아니다. 모델 튜닝·새 변수 추가·평가 기간 재선택을 하지 않았다. 변수 중요도는 인과효과가 아니다. 운영 예측 실행이 아니라 오프라인 평가이므로 forecast_runs/results는 계속 빈 CSV로 유지한다.
'''
    write(REPORT/'ai_validation_report.md',ai_report)
    tables=pd.read_csv(REPORT/'table_summary.csv');comparison=pd.read_csv(REPORT/'v3_v4_comparison.csv');totals=comparison.groupby('metric',as_index=False)[['v3_kg','v4_kg','difference_kg']].sum();inv=pd.read_csv(REPORT/'inventory_summary.csv')
    report=f'''# Oracle V4 실제 검증 보고서

상태: PASS. 구조/자료형/PK/FK/UK/NOT NULL/수량/일자/사업자/원 거래 연결 검증 {validation['checks']}개 통과, 오류 0개. 기본값이 있는 빈 CSV 필드는 INSERT에서 컬럼 생략하는 규약으로 검증했으며 실제 Oracle 접속·DDL 실행·적재는 하지 않았다. 기준은 HWP의 22개 테이블 명세이며 테이블/컬럼/제약조건/6개 View의 구조를 변경하지 않았다.

## 실제 테이블 행 수

{mdtable(tables)}

## 주요 수량: V3와 V4 정확 비교 (kg)

{mdtable(totals)}

모든 구사료/사업자별 소비·주문·발주·입고·출고 합계, 원 거래별 상세 합계, 원 LOT별 기말재고 및 완료/미이행 상태를 센트 정수로 대조했다. V3 대비 수량 차이는 0이다. 양수 상세 및 원장에 0kg 행 없음, 원장 전체 거래 순서별 음수 없음, idempotency_key 중복 없음, 한 원장의 입고·출고 양쪽 참조 없음, 과거 출고일의 만료 초과 없음, 공급업체·농가·상품·사업자 및 발주/입고/LOT/출고 연결이 모두 통과했다.

안전재고는 기존 합계를 세 상품에 나눴으며 3배 증가시키지 않았다. 원 발주 배수 유효 {int(multiples.original_multiple_valid.sum())}건/{len(multiples)}건. 단계별 세 상세가 각각 원 배수의 정수가 아닌 발주 {int((~multiples.all_stage_quantities_multiple).sum())}건이다. 이는 원발주 분할 결과로, 개별 단계에 배수를 다시 강제하지 않은 정책이다. 새 독립 발주 MOQ 정책은 팀 협의 대상으로 남긴다.

## 재고 기준일 시나리오

- 전체 재고: {inv.balance_kg.sum():.2f}kg.
- 2026-11-26 가용: {inv['available_2026-11-26_kg'].sum():.2f}kg, 만료 잔량: {inv['expired_2026-11-26_kg'].sum():.2f}kg.
- 2026-12-03 가용: {inv['available_2026-12-03_kg'].sum():.2f}kg, 만료 잔량: {inv['expired_2026-12-03_kg'].sum():.2f}kg.
- 기준일 이후 거래/소비를 생성하지 않은 11월 21일 마감 재고 고정 시나리오다. 단계별 가용량은 inventory_summary.csv를 따른다.

## 보존·재현·미해결 사항

작업 시작 시 기존 원본/V2/V3/분석 코드/분석 결과/HWP/V3 ZIP 등 {validation['protected_files']}개 파일의 SHA-256을 기록하고 검증 시 동일함을 확인했다. V3 ZIP은 덮어쓰지 않는다. V4 핵심 CSV 22개를 1회 재실행한 결과 SHA-256이 모두 동일했다. 상세는 reproducibility.json이며 포장 전 이를 필수 검사한다.

데이터 검증 실패/미해결 오류는 없다. accounts(개발자 G: 계정·해시), product_substitutes(개발자 A: 대체 적합성), farm_feed_profiles(개발자 B: 농가 보고잔량)는 팀 협의 후 근거 있는 테스트 자료를 입력한다. forecast_runs/results(개발자 D)는 실제 운영 예측 실행 경로에서 생성한다. 현재 5개 테이블은 헤더만 있는 빈 CSV다.

팀 협의 사항은 새 독립 상품 발주 MOQ/묶음 정책(C·D), 실제 제품 보관조건/만료 당일 출고 기준(C·D·F), 최종 DDL·IDENTITY 동기화 및 실제 적재 검증(팀 공동)이다. 사후 LOT 분류와 모의 데이터 한계는 allocation_policy.md에 명시했다. Oracle 적재 전 이 항목을 확인한다.

## AI 범위와 산출물

AI 평가 검증 {ai['checks']}개 통과. 상세는 ai_validation_report.md. 중간 수요/학습/평가 데이터·전체 예측 행·그래프·분석 로그는 data/processed_v4에 별도 저장하며 팀 공유 ZIP에는 포함하지 않는다. 분석 사본은 analysis_v4, V4 전용 변환/검증 도구는 etl의 v4 파일이다. 파일 목록은 output_manifest.csv 참조.
'''
    write(REPORT/'validation_report.md',report)
    guide='''# 한우 Oracle 초기 데이터 V4 팀원 사용 안내

## 성장 단계별 상품 분류

Oracle 테이블 CSV 22개를 제공한다. 사업자 3개, 농가 30개, 공급업체 6개, 사업자별 9상품으로 전체 27상품이다. 볏짚 P001, 배합사료 P002, 사일리지 P003에 -G(육성기/GROWING), -E(비육 전기/EARLY_FATTENING), -L(비육 후기/LATE_FATTENING)를 붙인다. 상품명·ID는 product_catalog.md 및 reports/product_id_mapping.csv를 확인한다. 상품코드는 사업자별 UK이므로 다른 사업자가 같은 코드를 사용할 수 있다.

## 원본 계수와 V4 배분

원본 평균 계수 G/E/L은 볏짚 1.7951/1.4044/1.0061, 배합사료 3.9493/7.4363/10.2107, 사일리지 12.9811/13.1334/12.9359다. 원본은 단계별 모의 개체 자료를 시드 20261125로 무작위 추출한다. 별도 재현 코드에서 소비량·주문량·두수를 정확 재현한 뒤 단계별 중간 기여를 추출했다. 회귀 추정 계수는 쓰지 않았다. 실제 측정량이 아니라 생성한 모의 자료다.

V3의 소수 둘째 자리 총량을 정수 센트/최대 잔여법으로 나눈다. 주문은 원 주문 주기의 직전 주문 이후~이번 주문일까지 소비 기여를 누적하여 나눈다. 주문일·거래 수량·요일은 유지하고 날짜를 다시 이동하지 않는다. 발주·입고·LOT·출고는 서로 독립 배분하지 않고 연결해 원 LOT별 잔량까지 보존한다. 자세한 사후 LOT 분류 및 데이터 누출 주의는 allocation_policy.md를 따른다.

포장 중량 20/25/500kg는 테스트 설정이며 기존 kg 수량을 다시 환산하지 않는다. 안전재고는 합계를 유지해 나누므로 3배 증가하지 않는다. 기존 볏짚 1000kg, 배합사료/사일리지 2000kg 발주 배수는 원 발주 합계 단위로 유지한다. 새 단계별 상세에 각각 배수를 강제하지 않는다. 별도 MOQ 컬럼을 추가하지 않았으며 향후 독립 발주 정책은 C·D 담당자와 협의한다. 원 정책의 5일 검토 기간·납기·배수와 원월 두수는 reports/reference에 보존했다.

## 적재와 빈 테이블

reports/oracle_load_order.md를 먼저 읽는다. receipt_items는 lots와 stock_movements 다음에 적재한다. 명시 숫자 PK를 입력하고 적재 후 IDENTITY 자동 채번 충돌을 별도 확인한다. created_at은 빈 문자열/NULL을 명시 INSERT하지 말고 컬럼을 생략해 기본값을 적용한다. farms.delivery_lead_days도 기본값 0을 적용한다. 선택값은 NULL이다. V3와 V4를 같은 스키마에 단순 append하지 않는다. reports의 CSV는 검증/참고 자료이며 Oracle 테이블 적재 대상이 아니다.

현재 빈 테이블은 accounts(비밀번호/계정 정책, G), product_substitutes(검증된 대체 관계 없음, A), farm_feed_profiles(농가 보고 잔량 없음, B), forecast_runs/results(운영 예측 실행 전, D)다. 임의 비밀번호/해시/농가 재고/예측 결과를 채우지 않는다.

## 검증 및 한계

CSV 정합성과 오프라인 AI 평가는 실제 실행했다. 상세 결과는 reports/validation_report.md, ai_validation_report.md 및 검증 CSV/JSON에 기록했다. 실제 Oracle 접속·적재·최종 DDL 실행 검증은 미실시다. HWP의 22개 테이블 및 6개 View 구조를 바꾸지 않았다. 최종 DDL 파일은 제공되지 않아 대상 Oracle 스키마와 별도 대조해야 한다.

자료는 2018~2022 모의 데이터를 1421일 이동한 2021-11-22~2026-11-21 자료다. 요일은 유지되지만 월/계절 경계는 달라진다. LOT는 실물 제조 단위가 아닌 모의 입고 단위다. 유통기한은 V3의 모의 기준을 유지한다. 기준일 재고는 11월 21일 수량을 고정한 시나리오다. 고정 주문 주기·이미 탐색한 평가 자료 및 원 생성 구조의 한계가 있다. 단계별 오차가 작아졌다는 이유만으로 예측 개선을 주장하지 않는다.

Python 분석 코드·학습 중간 파일·모델 파일·전체 예측 행은 이 공유본에 포함하지 않았다. 기존 원본/V2/V3/HWP 및 V3 ZIP은 변경하지 않았다. 36단계 범위의 Random Forest 재검증까지만 수행했으며 37단계 이후는 수행하지 않았다.
'''
    write(OUT/'README.md',guide);(OUT/'README_KR.txt').write_text(guide+'\n',encoding='utf-8-sig')
    # 문서·참고자료도 UTF-8로 읽히는지 확인한다. 사용자 제공 자료 사본은 원 인코딩을 보존한다.
    for p in OUT.glob('*.md'):assert '\ufffd' not in p.read_text(encoding='utf-8')
    assert '성장 단계' in (OUT/'README_KR.txt').read_text(encoding='utf-8-sig')
    print('V4 공유 문서 작성 완료')

if __name__=='__main__':main()
