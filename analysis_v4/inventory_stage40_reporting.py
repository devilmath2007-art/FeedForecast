"""40단계 한국어 보고/12개 비교 그래프. 기존 산출물은 수정하지 않는다."""
from pathlib import Path
import json,shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import inventory_analysis_v4 as a

def md(d):
    lines=['| '+' | '.join(d.columns)+' |','| '+' | '.join(['---']*len(d.columns))+' |']
    for row in d.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{x:,.3f}' if isinstance(x,float) else str(x) for x in row)+' |')
    return '\n'.join(lines)

def figures(ctx,state,folder):
    plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white'})
    plots=folder/'figures';plots.mkdir(exist_ok=True);paths=[]
    header=f"기준일 {ctx['base'].date()} | {ctx['days'][0].date()}~{ctx['days'][-1].date()} | 모의자료 / 미래는 예상값"
    def finish(fig,name):fig.suptitle(header,fontsize=10);fig.tight_layout();p=plots/name;fig.savefig(p,dpi=140,bbox_inches='tight');plt.close(fig);paths.append(p)
    stock=state['available'];daily=pd.read_csv(folder/'inventory_daily_projection_v4.csv',parse_dates=['analysis_date']);risks=pd.read_csv(folder/'inventory_risk_by_product_v4.csv');rec=pd.read_csv(folder/'purchase_recommendation_v4.csv');effect=pd.read_csv(folder/'purchase_recommendation_projection_v4.csv',parse_dates=['analysis_date'])
    b=stock.groupby('business_id')[['book_stock_kg','available_stock_kg']].sum();fig,ax=plt.subplots(figsize=(11,6));b.plot.bar(ax=ax);ax.set(xlabel='사업자',ylabel='kg',title='사업자별 현재 장부·가용 재고 (기준일 스냅샷)');ax.legend(['장부','가용']);finish(fig,'40_01_business_current.png')
    s=stock.copy();s['label']='B'+s.business_id.astype(str)+':'+s.product_code;fig,ax=plt.subplots(figsize=(12,10));ax.barh(s.label,s.available_stock_kg,label='현재 가용');ax.set(xlabel='kg',ylabel='사업자:상품',title='상품별 현재 가용 재고');ax.legend();finish(fig,'40_02_product_current.png')
    g=daily.groupby('analysis_date')[['future_order_kg','planned_demand_kg','incoming_kg']].sum();fig,ax=plt.subplots(figsize=(12,6));g.plot(ax=ax,marker='o');ax.set(xlabel='계획 날짜',ylabel='kg',title='BASE: 신규 주문 예측·MAX 계획 수요·입고 가정');ax.legend(['39-1 주문 예측','설계 MAX 계획 수요','가용 입고 예정']);finish(fig,'40_03_demand_receipts.png')
    fig,ax=plt.subplots(figsize=(12,6))
    for b,g in daily.groupby('business_id'):s=g.groupby('analysis_date').net_stock_kg.sum();ax.plot(s.index,s,marker='o',label='사업자 '+str(b))
    ax.axhline(0,color='gray');ax.set(xlabel='분석 날짜',ylabel='순재고 kg',title='BASE: 사업자별 일별 예상 순재고 (상품 간 대체 아님)');ax.legend();finish(fig,'40_04_business_projection.png')
    businesses=sorted(daily.business_id.unique());fig,axes=plt.subplots(len(businesses),1,figsize=(13,5*len(businesses)),squeeze=False)
    for ax,b in zip(axes[:,0],businesses):
        for code,g in daily[daily.business_id==b].groupby('product_code'):g=g.sort_values('analysis_date');ax.plot(g.analysis_date,g.net_stock_kg,label=code)
        ax.axhline(0,color='gray');ax.set(xlabel='분석 날짜',ylabel='순재고 kg',title=f'BASE 사업자 {b}: 상품별 예상 순재고');ax.legend(ncol=3)
    finish(fig,'40_05_product_projection.png')
    d=daily.assign(margin=lambda d:d.net_stock_kg-d.safety_stock_kg);matrix=d.pivot(index='product_id',columns='analysis_date',values='margin');fig,ax=plt.subplots(figsize=(12,10));im=ax.imshow(matrix,aspect='auto',cmap='RdYlGn');ax.set(yticks=np.arange(len(matrix)),yticklabels=[stock.set_index('product_id').loc[i,'product_code']+' B'+str(stock.set_index('product_id').loc[i,'business_id']) for i in matrix.index],xticks=np.arange(len(matrix.columns)),xticklabels=[pd.Timestamp(x).strftime('%m-%d') for x in matrix.columns],xlabel='날짜',ylabel='상품',title='BASE: 순재고 - 기존 안전재고 (음수=미달)');fig.colorbar(im,ax=ax,label='안전재고 여유 kg');finish(fig,'40_06_safety_margin.png')
    matrix=daily.pivot(index='product_id',columns='analysis_date',values='carry_unmet_kg');fig,ax=plt.subplots(figsize=(12,10));im=ax.imshow(matrix,aspect='auto',vmin=0,cmap='YlOrRd');ax.set(xticks=np.arange(len(matrix.columns)),xticklabels=[pd.Timestamp(x).strftime('%m-%d') for x in matrix.columns],yticks=np.arange(len(matrix)),yticklabels=matrix.index,xlabel='날짜',ylabel='상품 ID',title='BASE: 이월 미충족 수요 위험 (0은 미충족 없음)');fig.colorbar(im,ax=ax,label='이월 미충족 kg');finish(fig,'40_07_shortage_heatmap.png')
    fig,ax=plt.subplots(figsize=(12,6));v=stock.groupby('product_name').expiring_stock_kg.sum();v=v[v>0]
    if len(v):v.plot.bar(ax=ax,label='7일 내 만료 예정 현재 잔량');ax.legend()
    else:ax.text(.5,.5,'향후 7일 내 만료 예정 가용 잔량 없음',ha='center',va='center',transform=ax.transAxes)
    ax.set(xlabel='상품',ylabel='기준일 가용 잔량 kg',title='유통기한 임박 현황 (예상 만료 손실과 다름)');finish(fig,'40_08_expiring.png')
    comp=pd.read_csv(folder/'inventory_scenario_comparison_v4.csv');fig,ax=plt.subplots(figsize=(13,7));ax.bar(comp.scenario,comp.unmet_at_due_kg,label='기한 내 미충족 합계');ax.tick_params(axis='x',rotation=30);ax.set(xlabel='확률 없는 가정 시나리오',ylabel='kg',title='공급/수요 정책별 예상 미충족 수요');ax.legend();finish(fig,'40_09_scenarios.png')
    fig,ax=plt.subplots(figsize=(12,10));r=rec[rec.scenario=='BASE'].copy();r['label']='B'+r.business_id.astype(str)+':'+r.product_code;ax.barh(r.label,r.recommended_7d_kg,label='최단납기 도착 가정의 7일 순수 kg 부분량');ax.set(xlabel='kg (최종 발주량 미확정)',ylabel='사업자:상품',title='BASE: 권장 발주 검토량 (실제 발주 아님)');ax.legend();finish(fig,'40_10_recommendation.png')
    fig,ax=plt.subplots(figsize=(12,6));x=daily.groupby('analysis_date').net_stock_kg.sum();y=effect[effect.scenario=='BASE'].groupby('analysis_date').net_stock_kg.sum();ax.plot(x.index,x,marker='o',label='신규 권장 입고 없음');ax.plot(y.index,y,marker='s',label='권장량 입고 가정');ax.axhline(0,color='gray');ax.set(xlabel='날짜',ylabel='전체 순재고 kg',title='BASE: 권장 입고 전후 (총량 상쇄로 개별 부족을 숨길 수 있음)');ax.legend();finish(fig,'40_11_recommendation_effect.png')
    fig,ax=plt.subplots(figsize=(12,8));r=r[r.pure_required_7d_kg>1e-8]
    if len(r):
        for i,row in enumerate(r.itertuples()):
            if pd.notna(row.safety_order_date):ax.scatter(pd.Timestamp(row.safety_order_date),i,color='blue',label='안전재고 권장 발주일' if i==0 else None)
            if pd.notna(row.target_receipt_date):ax.scatter(pd.Timestamp(row.target_receipt_date),i,color='red',marker='x',label='목표 입고일' if i==0 else None)
            if pd.notna(row.assumed_receipt_date):ax.scatter(pd.Timestamp(row.assumed_receipt_date),i,color='orange',marker='^',label='효과 시뮬레이션 입고일' if i==0 else None)
        ax.set(yticks=np.arange(len(r)),yticklabels=r.label);ax.legend()
    else:ax.text(.5,.5,'7일 BASE에서 신규 발주 검토 대상 없음\n전체 보호기간의 무발주 확정은 아님',ha='center',va='center',transform=ax.transAxes)
    ax.set(xlabel='달력 날짜 (기준일 당시 판단)',ylabel='상품',title='BASE: 권장 발주·목표 입고 일정 (실행 시 재산정)');finish(fig,'40_12_order_timing.png')
    return paths

def publish(ctx,state,folder,execution):
    paths=figures(ctx,state,folder);base=pd.read_csv(folder/'inventory_daily_projection_v4.csv');risk=pd.read_csv(folder/'inventory_risk_by_product_v4.csv');rb=risk[risk.scenario=='BASE'];rec=pd.read_csv(folder/'purchase_recommendation_v4.csv');br=rec[rec.scenario=='BASE'];scenarios=pd.read_csv(folder/'inventory_scenario_comparison_v4.csv');effect=pd.read_csv(folder/'purchase_recommendation_effect_v4.csv');candidates=pd.read_csv(folder/'purchase_supplier_candidates_v4.csv');stock=state['available'];shipment=state['shipment_stats']
    protected=a.preserved();checks=pd.read_csv(folder/'independent_unit_validation_v4.csv').to_dict('records')
    for label,condition in [('최신39-1 예측 범위와 재고 동일 기준일',set(ctx['pf'].forecast_base_date)=={ctx['base']}),('학습일 엄격 이전',pd.Timestamp(ctx['model']['training_to'])<ctx['base']),('원장 장부/가용/사용불가 관계',np.allclose(stock.book_stock_kg,stock.available_stock_kg+stock.unavailable_stock_kg)),('BASE 상품×날짜 행수',len(base)==len(ctx['products'])*len(ctx['days'])),('전체 시나리오 모든 상품 포함',len(risk)==len(ctx['products'])*len(a.SCENARIOS)),('권장 수량 비음수',br.recommended_7d_kg.ge(0).all()),('공급업체 사업자 연결',candidates.business_id_supplier.eq(candidates.business_id_product).all()),('기존 파일 전체 SHA 일치',protected>0),('비교 그래프12개',len(paths)==12),('신규 실거래/모델 학습 없음',execution['actual_order_created']==False and execution['model_training_performed']==False)]:
        a.require(condition,'FINAL_VALIDATION_FAILED',label);checks.append(dict(check=label,status='PASS'))
    from PIL import Image
    for path in paths:
        with Image.open(path) as img:img.verify()
    checks.append(dict(check='12개 PNG 무결성',status='PASS'))
    validation=dict(status='PASS_WITH_DOCUMENTED_LIMITATIONS',checks=len(checks),failed=0,protected_files=protected,complete_asof_reconstruction=False,final_procurement_policy_confirmed=False,actual_oracle_access=False,actual_purchase_created=False,model_training=False)
    a.save(pd.DataFrame(checks),folder/'validation_checks_v4.csv');a.json_write(folder/'validation_summary_v4.json',validation)
    total_seconds=sum(execution.get(k,0) for k in ['stage1_seconds','stage2_seconds','stage3_seconds']);short=rb[rb.inventory_risk=='부족'];attention=rb[rb.first_safety_breach.notna()];review=br[br.pure_required_7d_kg>1e-8]
    brief=f'''# 40-1~40-3 요약 (모의 운영 시나리오)

기준일 {ctx['base'].date()}, 대상 {ctx['days'][0].date()}~{ctx['days'][-1].date()}. 39-1 {ctx['model']['version']}의 CSV를 읽었다. 39단계 구버전 예측을 혼용하지 않았고 모델을 로드하거나 학습하지 않았다.

- 장부 {stock.book_stock_kg.sum():,.2f}kg, 가용 {stock.available_stock_kg.sum():,.2f}kg, 사용불가 {stock.unavailable_stock_kg.sum():,.2f}kg.
- 7일 신규 주문 예측 {ctx['pf'].predicted_kg.sum():,.2f}kg, BASE MAX 계획 수요 {base.planned_demand_kg.sum():,.2f}kg.
- 7일 정상 일정 입고 {base.scheduled_receipt_kg.sum():,.2f}kg. 기존 지연 미입고 {execution['overdue_receipts_kg']:,.2f}kg는 BASE에서 제외.
- 안전재고 미달 {len(attention)}상품, 수요 미충족 {len(short)}상품. 최초 부족일 {short.first_shortage_date.min() if len(short) else '없음'}.
- BASE 신규 발주 검토 {len(review)}상품, 최단 납기 입고 가정의 7일 부분 수량 {br.recommended_7d_kg.sum():,.2f}kg. 대상이 0이면 7일 안에서만 추가 필요가 확인되지 않았다는 뜻이다.
- 전체 보호기간 발주량은 현재 운영 검토 주기와 단계 상품별 단위/MOQ가 미확정이므로 최종 확정하지 않았다. 원본5일/1000·2000kg는 참고이며 포장중량은 발주 단위로 사용하지 않았다.
- 미래 입고의 LOT 유통기한/품질 및 과거 상태 이력이 부족하다. 예정 입고는 납품 보장이 아니며, 가용성은 7일 분석 가정이다.
- 기존 {protected}파일 보존, 실행 검증 {len(checks)}개 통과. 단계 계산 합계 {total_seconds:.3f}초(보고/그림 저장시간 별도). 실제 주문·Oracle 적재·모델 재학습 없음.

## BASE 발주 검토 상품

{md(review[['business_id','product_code','pure_required_7d_kg','recommended_7d_kg','safety_order_date','target_receipt_date','status']]) if len(review) else '없음. 전체 보호기간의 최종 무발주를 확정한 것은 아니다.'}

## 시나리오별 결과

{md(scenarios)}

향후 API 입력은 22개 DataFrame/완료 메타데이터/39-1 예측·모델 메타데이터이고 반환은 LOT 재고, 상품 일별, 위험, 후보·부분 권장량 및 제한 상태다. 이번에는 실제 API를 만들지 않았다.
'''
    text=f'''# FeedForecast V4 40-1~40-3 통합 분석

## 목적·범위·출처

39-1 수요 예측을 재고와 발주 의사결정에 활용했다. 예측 자체를 새로 학습/최적화하지 않았다. 사전 가설은 기록돼 있지 않으며 수치 해석은 사후 분석이다. 작업 전 analysis_policy_before_v4.json에 계산 정책만 기록했다. 입력 22CSV의 정확한 경로는 {execution['provenance']['input_dir']}, 예측 원본은 {execution['provenance']['forecast_run']}, 모델 메타데이터는 {execution['provenance']['model_metadata']}다. execution_v4.json의 파일별 SHA로 연결했다. 현재 기준일 {ctx['base'].date()}, 예측 범위 {ctx['days'][0].date()}~{ctx['days'][-1].date()}, 모델 {ctx['model']['version']}, 학습 종료 {ctx['model']['training_to']}다. 총 예측량은 CSV 합계이며 하드코딩한 입력이 아니다.

## 설계 원문과 계산 정책 구분

{a.ROOT/'data/기말 프로젝트 1차 데이터베이스 설계.hwp'} 및 {a.ROOT/'etl/design_extracted.txt'}를 확인했다. TABLE14~19와 6-1(301~307행)은 원장합 LOT 잔량, 활성·출고가능·미만료 가용 재고, 확정 발주-확정 입고, 확정 주문-확정 출고의 의미를 정의한다. 8-3(341~347행)은 “일별 계획 출고량 = MAX(해당 날짜의 확정 미출고 주문량, 해당 날짜의 AI 예측 수요량)”과 기준일 다음날부터 계획 날짜 대응을 명시한다. 8-4(348~350행)는 납기+검토 기간과 안전재고/미입고/계획 출고를 고려하고 장기 범위 부족 시 계산 불가 안내를 요구한다. 실제 View SQL은 프로젝트에서 확인되지 않았으며 여기서는 동일 의미의 CSV 계산을 구현했다. DB View가 배포됐다고 표현하지 않는다.

FEFO, 만료일 당일 포함, 당일 입고가 출고보다 먼저, 부족분 이월, 지연 납품 다음날 처리, 과거 지연 입고 기본 제외는 별도 분석 정책이다. 문서의 유통기한 당일 경계와 영업일 구분이 확정돼 있지 않으므로 각각 공개했다. 납기는 달력일 가정이며 공휴일 자료를 만들지 않았다. 기존 V4 검증에서 당일 출고를 허용한 경계를 계승하되 실제 제품 보관 기준의 확인이 필요하다.

## 기준일·마감·시점 복원

39-1과 같은 주문/소비 완료 메타데이터의 연속 완료일과 재고 관련 마감일을 함께 확인해 공통 기준일을 사용한다. 인증 V4는 전체22파일 해시 및 생성 범위 근거다. 새 데이터는 inventory_coverage.complete_through와 기존 coverage.orders/consumption을 명시해야 한다. 예측 기준일과 다르면 새 39-1 예측 결과 제공을 요구하고 임의로 날짜를 변경하지 않는다. 거래는 occurred_at/ordered_at/received_at/shipped_at이 기준일 종료 이전인 경우만 포함한다. 등록 시각이 있으면 미래 등록 행은 제외하고, 기준일 이후 수정된 과거 거래는 변경 이력 없이는 오류 ASOF_STATE_UNKNOWN을 반환한다.

현재 created_at/updated_at은 CSV 기본값 규약으로 대부분 비어 있어 등록 시점과 상태 변경 이력을 복원할 수 없다. 현재 확정 상태와 예정일이 기준일에 알려졌다는 인증 모의 스냅샷 가정을 사용한다. 품질/공급 상태 시각 이후로 거슬러 가는 복원은 거부한다. 외부 시스템의 실제 시점 스냅샷과 주문/발주 취소·일정 변경 이벤트가 필요하다. Oracle 기본값0인 농가 delivery_lead_days의 빈값은 실제 관측 납기0이라는 뜻이 아니다. 원 생성 정책과 LOT 분류는 사후 배분을 포함하여 인과적인 과거 재고 운영 성능을 검증한 자료가 아니다.

## 현재 장부·가용 재고와 LOT

원장을 정수0.01kg로 합산하고 거래 순서의 LOT 음수, 원장 키 및 입출고 양쪽 참조, 상세와 원장 부호/LOT/수량 연결을 검증했다. 입고/출고를 장부에 다시 더하지 않았다. 원장 없는 LOT는0으로 조회한다. 장부 = 가용+사용불가다. 사용불가 여부는 상품 비활성/공급차단/품질차단/만료의 합집합으로 한 번만 차감한다. 각 원인 지표는 중복될 수 있어 더해서 총사용불가로 해석하면 안 된다. 임박은 기준일 가용분 중 7일 안에 만료일이 오는 잔량이며, 실제 예상 만료 손실은 FEFO 사용 후 남은 잔량만 산정한다.

{md(stock.groupby('business_id')[['book_stock_kg','available_stock_kg','unavailable_stock_kg','expired_stock_kg','quality_blocked_stock_kg','expiring_stock_kg']].sum().reset_index())}

## 입고 예정·미출고·주문과 출고의 차이

확정 발주 중 ordered_at이 기준일까지인 품목에서 기준일까지 확정 입고 상세를 차감한다. 확정 주문도 같은 방식으로 확정 출고량을 차감한다. 부분 이행·취소·DRAFT·과입고·과출고를 검사한다. 정상 미래 입고는 예정일에 반영하되 공급 보장이 아니다. 예정일<=기준일인 미입고는 지연으로 기본 제외한다. 지연 납품은 다음날 밀어 처리하는 가정이며, 일정 미확정으로 제외하는 비교 시나리오도 제공한다.

농가별 주문→납품 예정 간격은 order_delivery_lead_analysis_v4.csv의 count/평균/중앙값/최소/최대에 저장했다. 사업자·상품별 주문→실제 출고 간격/지연/부분출고는 shipment_history_analysis_v4.csv다. 현재 요약:

{md(shipment)}

39-1의 타깃은 주문 발생일의 신규 주문량이다. 기존 미출고 확정 주문은 기준일 이전에 발생해 논리적으로 별개일 수 있다. 따라서 기본 MAX는 문서의 총수요 가정을 보존한 근사 정책이며 신규 주문 정의와 완전히 일치한다고 단정하지 않는다. SUM_INDEPENDENT는 같은 날짜에서 독립 주문을 합산해 정책 차이를 분리한다. SUM_EMPIRICAL_DELIVERY는 농가별 과거 예정 납기 중앙값을 HALF_UP 정수일로 변환하고 신규 농가별 예측을 이동한 뒤 기존 미출고와 합산한다. 이는 출고일의 확정 예측이 아니라 비교 가정이다. 7일 밖으로 이동한 물량은 forecast_shipping_date_conversion_v4.csv에 그대로 보존하고0으로 누락/앞당기지 않았다. 배송 이동 후 7일 계획에서 제외된 물량과 이후 신규 주문 미예측 구간 때문에 전체 장기 수요가 낮다는 뜻은 아니다.

## 일별 수지·미충족·만료

S(t)=S(t-1)+I(t)-O(t)-E(t), S는 순재고=물리 재고-이월 부족이다. 실제 사용가능 물리는0미만이 되지 않으며 부족은 물리적 음수 원장으로 만들지 않는다. 이월 부족을 먼저 충족하고 당일 신규 수요에 배분한다. new_unmet_kg는 해당 기한에 미충족된 신규 수요만 한 번 계산하고, carry_unmet_kg는 남은 이월 잔량이다. 기한내 미충족 합계는 이후 회복 여부와 구분되므로 최종 미충족은 ending_backlog를 함께 읽는다. 만료 E는 FEFO로 이미 사용한 수량을 제외한 잔량만 해당 첫 미사용일에 차감한다.

미래 입고의 LOT/제조일/유통기한은 미확인이다. ANALYTICAL_INCOMING_UNKNOWN_EXPIRY는 계산 메모리 버킷 표시이며 실물 LOT를 발행한 것이 아니다. 입고 후 7일 범위에서 사용 가능하다는 가정이며 품질/가용성 미확보 시 NO_FUTURE_RECEIPTS를 본다. 공급 차단 상품은 미래 예정 입고를 가용재고에 더하지 않는다.

## 실제 생성 결과·위험·사료/단계

{brief}

BASE 상품별 위험:

{md(rb[['business_id','product_code','current_available_kg','safety_stock_kg','min_net_stock_kg','ending_net_stock_kg','first_safety_breach','first_shortage_date','unmet_at_due_kg','inventory_risk']])}

위험은 정상/주의/부족, 공급 제한은 별도 bool, 자료 제한은 별도 data_status/final_protection_status다. 안전재고는 기존 products 값 그대로다. 순재고가0인 것과 미충족 발생은 다르다. 타 사업자 및 다른 성장 단계의 재고는 이동/자동 대체하지 않는다. product_substitutes를 근거 없이 채우지 않았다. 사료·성장 단계별 결과는 inventory_risk_by_feed_type_v4.csv와 inventory_risk_by_feeding_stage_v4.csv다. 전체 합계는 개별 상품의 부족을 상쇄해서 해결한 값이 아니다.

## 공급업체·발주량·발주 시점

supplier_products·suppliers·products의 활성/소속/공급상태를 모두 통과한 후보만 사용한다. 가격/운송비가 없으므로 가장 빠른 납기의 후보를 긴급 검토 후보로 고르고 최적/최저가라고 표현하지 않는다. 실제 납품 소요일과 지연 건수는 후보 CSV의 과거 확정 입고 관측값이다. 목표일은 첫 안전재고 미달일, 안전재고 발주일=목표일-납기, 부족 방지 최종 발주일=최초 부족일-납기다. 기준일 전에 마감된 발주 시점은 과거 실행 가능한 것처럼 취급하지 않고 경고한다. 실제 실행일은 기준일보다 늦을 수 있으며 현재 V4는 {ctx['base'].date()} 당시 시나리오다. 오늘 즉시 실행하라는 지시가 아니다.

7일 최소 필요량=max(0,안전재고-min(이미 입고/수요/만료를 반영한 순재고))다. 중복으로 입고를 다시 차감하지 않았다. 목표 입고일과 가장 빠른 현재 발주 도착일 중 늦은 날 이후의 최저 순재고를 기준으로 추가량을 산정하여 도착 가정 시뮬레이션을 한 번 실행한다. 신규 입고 전 부족은 권장량으로 해결되지 않을 수 있다. effect CSV의 입고 전 미충족/최종 잔량을 읽는다. 임의 반복 최적화는 하지 않았다.

정기 보호기간은 납기+검토기간이나 운영 검토주기는 미확정이다. 원본 5일은 reference CSV에서만 읽은 모의 참고값이며 운영 승인으로 간주하지 않는다. 참고 보호기간이7일을 넘으면 additional_forecast_from/to로 필요한 추가 날짜를 표시한다. 그 뒤 수요를0으로 가정하지 않았다. 7일 범위 순수kg는 제공하지만 final_recommended_qty_kg는 NULL/NaN, full_protection_calculable은False다. 검토/보호기간이 미확정인 상태에서0kg 결과가 있어도 최종 무발주를 확정하지 않는다.

포장 중량은 테스트 포장 정보다. 기존 원 사료 발주 배수1000/2000kg는 세 단계 합계의 정책으로 신규 단계 품목 각각의 발주 배수나 MOQ가 아니다. reference CSV로 후보의 참고값만 제시하고 독립 단계 상품에 CEIL을 강제하지 않았다. 실제 단위 M이 팀에서 확정된 이후 저장 경계에서 CEIL(q/M)*M을 적용할 수 있다. 묶음 발주 시 단계 간 배분/MOQ 합의가 먼저 필요하다.

발주 효과 비교:

{md(effect[['scenario','product_id','unmet_at_due_kg_before','unmet_at_due_kg_after','ending_net_stock_kg_before','ending_net_stock_kg_after']])}

## 검증·보존·실행·미확인

독립 메모리 소규모 자료로 정상/부족/부분 입고·출고/취소/DRAFT/만료일/FEFO/지연/영업일미확인/보호기간 초과/동적 윤년·연말 등을 실행 검증했다. new_unmet을 이월 중복 누적하지 않는 예제도 포함했다. 전체 검증 {len(checks)}개 통과, 기존 {protected}개 파일 SHA 일치. 실제 Oracle 제약조건/뷰·트리거·적재, 공급업체 실제 약정, 과거 상태 스냅샷, 미래 LOT 가용성, 신규 상품 MOQ/검토주기는 확인하지 못했다. 신규 실제 발주 행/재고 원장/모델 학습은 없다. 41단계/API 작업은 수행하지 않았다.

입력/계산 분리: inventory_analysis_v4.context(frames,product_forecast,farm_forecast,model_metadata,completion_metadata), current_and_pending, project, risk, recommend는 DataFrame 입력/반환이다. 경로 어댑터 read_inputs와 결과 저장 runner는 별도다. 19_inventory_projection.py는40-1, 20_inventory_risk_analysis.py는검증된40-1이후40-2, 21_purchase_recommendation.py는검증된40-2이후40-3이며19번의 --all은 정상 검증 후 자동 진행한다. --input-dir/--forecast-run/--coverage로 새 자료를 전달한다. 새로운 날짜는 입력에서 선택하며 모델 재학습을 자동 호출하지 않는다. 단계 계산 합계 {total_seconds:.3f}초이며 보고/그림/보존 확인은 별도다.

신규 코드: {a.ROOT/'analysis_v4/19_inventory_projection.py'}, {a.ROOT/'analysis_v4/20_inventory_risk_analysis.py'}, {a.ROOT/'analysis_v4/21_purchase_recommendation.py'}. 결과 원본: {folder}. 전체 절대경로·용량·SHA 목록은 {a.OUT/'inventory_stage_40_output_manifest_v4.csv'}다. 루트 최신 뷰와 달리 runs/버전/기준일/실행ID 결과를 보존한다.
'''
    explanations=[('현재 사업자 장부/가용','기준일의 kg 차이를 읽어 사용불가분을 분리한다. 업체 합계는 타 업체 부족 해결 자원이 아니다.'),('상품별 현재 가용','상품·사업자별 가용kg를 확인한다. 성장 단계 간 대체하지 않는다.'),('수요와 입고','신규 주문 예측, 설계 MAX 계획 수요, 입고 가정의 kg 차이를 본다. 예정량은 확정 납품 보장이 아니다.'),('사업자별 순재고','날짜별 합계kg의 감소·증가를 본다. 합계가 양수여도 개별 상품 부족이 있을 수 있다.'),('상품별 일별 순재고','업체별 패널의 9상품 선을 읽는다.0아래는 물리적 음수가 아닌 이월 미충족이다.'),('안전재고 여유','순재고-기존 안전재고의 kg 색상이다. 음수는 안전재고 미달이며 곧바로 수요 미충족을 뜻하지 않는다.'),('부족 히트맵','이월 미충족kg의 날짜·상품 조합을 읽는다. 각 날짜 잔량을 더해 총고유부족으로 해석하지 않는다.'),('만료 임박','현재 가용분의 임박kg다. 향후 소비로 쓰인 양까지 실제 폐기한다고 해석하지 않는다.'),('시나리오 부족','기한 내 미충족kg 합계를 비교한다. 확률 예측이나 신규 실제 지연이 아니다.'),('권장 발주량','상품별7일 순수kg 부분량이다. 최종 보호기간/MOQ 확인 전 실제 주문 수량이 아니다.'),('권장 전후','권장량이 목표일(불가능하면 최단 납기)에 도착한다는 가정의 순재고kg 차이다. 실제 개선 실적이 아니며 입고 전 부족은 남을 수 있다.'),('발주 일정','권장 발주일/목표입고일을 달력일로 표시한다. 과거 날짜의 소급 발주를 권하지 않는다.')]
    text+='\n## 그래프별 목적·읽기·결과·활용\n'
    for i,(title,note) in enumerate(explanations,1):text+=f'\n### {i}. {title}\n\n{note} 주요 수치는 위 상품별/시나리오 표에 대응한다. BASE 부족 {len(short)}상품, 안전재고 미달 {len(attention)}상품, 발주 검토 {len(review)}상품이라는 실제 계산 결과를 그대로 표시했다. 이 그래프를 관리자 검토 우선순위에 활용하되 가정과 미확정 정책을 함께 전달한다.\n'
    (folder/'inventory_stage_40_report_v4.md').write_text(text,encoding='utf-8');(folder/'inventory_stage_40_brief_v4.md').write_text(brief,encoding='utf-8')
    for name,part in [('inventory_projection_report_v4.md','40-1: 기준일 LOT/가용 재고, 입고/미출고 잔량, 일별 수지 검증 완료.'),('inventory_risk_report_v4.md','40-2: 안전재고와 수요 미충족 구분,7개 시나리오 검증 완료.'),('purchase_recommendation_report_v4.md','40-3: 후보별 납기와7일 부분kg, 최종 정책 미확정 및 효과 가정 검증 완료.')]:
        (folder/name).write_text('# '+part+'\n\n'+brief+'\n\n상세 근거/제한/그래프는 같은 디렉터리 inventory_stage_40_report_v4.md 참조.\n',encoding='utf-8')
    (folder/'inventory_stage_40_validation_v4.md').write_text('# 40단계 검증\n\n'+md(pd.DataFrame(checks))+'\n\n'+json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf-8')
    # 기존 단계의 산출물은 건드리지 않고 신규40 경로의 최신 뷰만 갱신한다.
    for path in folder.iterdir():
        if path.is_file():shutil.copyfile(path,a.OUT/path.name)
    figdest=a.OUT/'figures';figdest.mkdir(exist_ok=True)
    for path in paths:shutil.copyfile(path,figdest/path.name)
    manifest()

def manifest():
    files=[p for p in a.OUT.rglob('*') if p.is_file() and p.name!='inventory_stage_40_output_manifest_v4.csv']+list((a.ROOT/'analysis_v4').glob('inventory_*40*.py'))+[a.ROOT/'analysis_v4'/n for n in ['inventory_analysis_v4.py','19_inventory_projection.py','20_inventory_risk_analysis.py','21_purchase_recommendation.py']]
    a.save(pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=a.sha(p)) for p in sorted(set(files))]),a.OUT/'inventory_stage_40_output_manifest_v4.csv')
