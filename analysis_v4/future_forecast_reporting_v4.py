"""39단계 결과 보존/집계/그래프/보고서. 학습/재고 분석/DB 쓰기 없음."""
from pathlib import Path
import json,hashlib,shutil,time
from decimal import Decimal,ROUND_HALF_UP
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import operational_forecast_v4 as e


def save(frame,path):frame.to_csv(path,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
def md(df):
    lines=['| '+' | '.join(map(str,df.columns))+' |','| '+' | '.join(['---']*len(df.columns))+' |']
    for row in df.itertuples(index=False,name=None):lines.append('| '+' | '.join(f'{v:.4f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)

def aggregate(product,columns):
    keys=['forecast_base_date','model','model_version']+columns
    daily=product.groupby(keys+['forecast_date','horizon_day'],as_index=False).predicted_kg.sum();daily['period']='DAILY'
    weekly=product.groupby(keys,as_index=False).predicted_kg.sum();weekly['period']='WEEKLY';weekly['forecast_date']=pd.NaT;weekly['horizon_day']=np.nan
    return pd.concat([daily,weekly],ignore_index=True)


def graph_files(p,farm,product,weekly,tables,folder):
    folder.mkdir(exist_ok=True);plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white'})
    paths=[];header=f"기준일 {p['forecast_base_date']} | {p['forecast_from']} ~ {p['forecast_to']} | {e.MODEL_NAME}"
    def finish(fig,name):
        fig.suptitle(header,fontsize=10);fig.tight_layout();path=folder/name;fig.savefig(path,dpi=140,bbox_inches='tight');plt.close(fig);paths.append(path)
    totals=tables['future_demand_totals_v4.csv'];d=totals[totals.period=='DAILY'].sort_values('forecast_date')
    fig,ax=plt.subplots(figsize=(12,6));ax.bar(d.forecast_date,d.predicted_kg,label='예상 주문량(확정 아님)');ax.set(ylim=(0,None),xlabel='예측 날짜',ylabel='kg',title='전체 향후 7일 수요');ax.legend();finish(fig,'18_01_total_daily.png')
    for number,file,group,title in [(2,'future_demand_by_business_v4.csv','business_id','사업자별 일별 예상 수요'),(3,'future_demand_by_feed_type_v4.csv','feed_type','사료 종류별 일별 예상 수요'),(4,'future_demand_by_stage_v4.csv','feeding_stage','성장 단계별 일별 예상 수요')]:
        fig,ax=plt.subplots(figsize=(12,6))
        for label,g in tables[file].query("period=='DAILY'").groupby(group):ax.plot(g.sort_values('forecast_date').forecast_date,g.sort_values('forecast_date').predicted_kg,marker='o',label=str(label))
        ax.set(ylim=(0,None),xlabel='예측 날짜',ylabel='kg',title=title);ax.legend();finish(fig,f'18_{number:02d}_{group}.png')
    w=weekly.copy();w['label']='B'+w.business_id.astype(str)+':'+w.product_code;w=w.sort_values('predicted_weekly_kg')
    fig,ax=plt.subplots(figsize=(13,10));ax.barh(w.label,w.predicted_weekly_kg,label='7일 예상 합계');ax.set(xlim=(0,None),xlabel='예상 주문량 kg',ylabel='사업자:상품 코드',title=f'전체 {len(w)}개 상품별 7일 예상 수요');ax.legend();finish(fig,'18_05_product_weekly.png')
    h=product.copy();h['label']='B'+h.business_id.astype(str)+':'+h.product_code;matrix=h.pivot(index='label',columns='forecast_date',values='predicted_kg')
    fig,ax=plt.subplots(figsize=(12,10));im=ax.imshow(matrix.to_numpy(),aspect='auto',vmin=0,cmap='YlOrRd');ax.set(yticks=np.arange(len(matrix)),yticklabels=matrix.index,xticks=np.arange(len(matrix.columns)),xticklabels=[d.strftime('%m-%d') for d in matrix.columns],xlabel='예측 날짜',ylabel='사업자:상품',title='날짜별 상품 수요 히트맵');fig.colorbar(im,ax=ax,label='예상 kg');finish(fig,'18_06_product_date_heatmap.png')
    sample=farm[farm.product_code=='P002-G'].sort_values(['business_id','farm_id']).iloc[0] if farm.product_code.eq('P002-G').any() else farm.iloc[0]
    g=farm[(farm.farm_id==sample.farm_id)&(farm.product_id==sample.product_id)].sort_values('forecast_date')
    fig,ax=plt.subplots(figsize=(12,6));ax.bar(g.forecast_date,g.predicted_kg,alpha=.5,label='최종 예상 kg');ax.set(ylim=(0,None),xlabel='예측 날짜',ylabel='예상 kg',title=f'대표 농가 {sample.farm_id} / {sample.product_code} 주문 발생과 양')
    second=ax.twinx();second.plot(g.forecast_date,g.order_probability,color='red',marker='o',label='주문 발생 확률');second.axhline(.5,color='red',linestyle='--',label='분류 기준 0.5');second.set(ylim=(0,1.05),ylabel='확률');handles,labels=ax.get_legend_handles_labels();hh,ll=second.get_legend_handles_labels();ax.legend(handles+hh,labels+ll,loc='upper left');finish(fig,'18_07_farm_probability_quantity.png')
    return paths


def oracle_mapping(p,folder):
    m=p['model_metadata'];configs=pd.read_csv(e.ROOT/'data/oracle_v4/forecast_configs.csv');rf=configs[configs.model_code=='RANDOM_FOREST'].set_index('product_id')
    config_mapping=[]
    for product in sorted(p['product'].product_id.unique()):
        if product not in rf.index:config_mapping.append(dict(product_id=int(product),config_id=None,status='CONFIG_MISSING'))
        else:config_mapping.append(dict(product_id=int(product),config_id=int(rf.loc[product,'config_id']),status=p['Oracle_mapping_status']))
    version=e.MODEL_NAME+'@'+m['version'];e.require(len(version)<=100,'VERSION_TOO_LONG','applied_model_version 길이 초과')
    info=dict(actual_insert_performed=False,table_structure_changed=False,model_code='RANDOM_FOREST',implementation=e.MODEL_NAME,applied_model_version=version,forecast_base_date=p['forecast_base_date'],training_from=m['training_from'],training_to=m['training_to'],horizon=p['horizon'],training_data_source='SIMULATED' if m['is_simulated'] else 'REVIEW_ACTUAL_OR_MIXED',run_ids='Oracle identity를 향후 실제 적재 경로에서 부여. 지금 ID 생성 안 함',evaluation_metrics='현재 운영 버전 독립 평가 없음: NULL. 기존 평가용 모델 지표를 옮기지 않음',status=p['Oracle_mapping_status'],product_configs=config_mapping,result_mapping='forecast_date=예측 날짜, predicted_demand_kg=사업자상품별 합산 예상량을 최종 HALF_UP 소수2자리. run_id는 실제 run 참조',precision='계산은 float64 합산 유지. 저장 경계에서만 Decimal(str(value)).quantize(0.01, HALF_UP)')
    e.atomic_json(folder/'future_oracle_mapping_v4.json',info)
    text=f'''# Oracle 연동 대응 검토 (실제 적재 미실시)

기존 model_code RANDOM_FOREST와 세부 구현명 TWO_STAGE_RF_HARD를 구분한다. forecast_runs.applied_model_version은 {version}, config_id는 상품의 기존 RANDOM_FOREST 설정을 참조한다. forecast_base_date={p['forecast_base_date']}, training_from={m['training_from']}, training_to={m['training_to']}, applied_horizon_days={p['horizon']}다. 원본 테이블/컬럼/설정을 바꾸지 않았다.

상태: **{p['Oracle_mapping_status']}**.

HWP는 학습 종료일이 예측 기준일보다 이전(training_to < forecast_base_date)이어야 한다. 이번 최초 운영 학습은 승인대로 기준일까지 전체 정답을 사용하므로 두 날짜가 같다. Python 직접 예측에서는 미래 목표값을 사용한 것이 아니지만, 기존 Oracle 날짜 규칙에는 충돌한다. 날짜를 하루 앞/뒤로 허위 조정하지 않았고 INSERT용 실행을 하지 않는다.

대응안: (1) 최초 결과를 외부 CSV로 유지하고 Oracle run 저장은 보류한다. (2) 실제 새 완료일이 추가된 후 이 저장 모델로 예측하면 training_to가 새 기준일보다 자연히 과거가 된다. (3) 동일 기준일 적재가 반드시 필요하면 학습을 전날까지만 한 별도 버전을 승인받아 만들거나 팀이 규칙을 재검토해야 한다. 이번에는 대체 재학습/규칙 변경을 하지 않는다.

forecast_results는 각 product/config의 실제 run_id가 생긴 뒤 날짜와 합산 수량을 대응한다. run_id를 임의 생성하지 않는다. 최종 저장 정밀도는 NUMBER(12,2)에 맞춰 HALF_UP 2자리로 변환하되 내부 예측·집계는 반올림하지 않는다. 운영 버전의 미래 실제량이 없으므로 evaluation_mae/rmse는 NULL이며 과거 평가 모델 점수를 운영 버전의 독립 평가처럼 입력하지 않는다.
'''
    (folder/'future_oracle_mapping_v4.md').write_text(text,encoding='utf-8');return info


def publish_forecast(p,model_root=e.MODEL_ROOT):
    started=time.monotonic();farm=p['farm'];product=p['product'];weekly=p['weekly'];m=p['model_metadata']
    run_id=e.token('forecast');archive=e.DATA/'future_demand_runs_v4'/m['version']/p['forecast_base_date']/run_id;archive.mkdir(parents=True,exist_ok=False)
    tables={'future_farm_demand_forecast_v4.csv':farm,'future_product_demand_forecast_v4.csv':product,'future_weekly_demand_forecast_v4.csv':weekly,'future_demand_by_business_v4.csv':aggregate(product,['business_id']),'future_demand_by_feed_type_v4.csv':aggregate(product,['feed_type']),'future_demand_by_stage_v4.csv':aggregate(product,['feeding_stage']),'future_demand_totals_v4.csv':aggregate(product,[]),'future_data_completeness_v4.csv':pd.DataFrame(p['selection']['completeness_by_combo'])}
    farm_total=aggregate(farm,['business_id','farm_id']);tables['future_demand_by_farm_v4.csv']=farm_total
    for name,frame in tables.items():save(frame,archive/name)
    mapping=oracle_mapping(p,archive);graphs=graph_files(p,farm,product,weekly,tables,archive/'figures')
    data=dict(status='PASS',run_id=run_id,archive_directory=str(archive),forecast_base_date=p['forecast_base_date'],forecast_from=p['forecast_from'],forecast_to=p['forecast_to'],model_name=e.MODEL_NAME,model_version=m['version'],model_training_to=m['training_to'],total_predicted_kg=p['total_predicted_kg'],farm_rows=len(farm),product_rows=len(product),weekly_products=len(weekly),prediction_seconds=p['prediction_seconds'],trained_during_prediction=False,Oracle_mapping_status=p['Oracle_mapping_status'],future_accuracy_metrics=None,input_completion_selection=p['selection'],graphs=len(graphs),archive_preserved=True)
    e.atomic_json(archive/'future_demand_run_metadata_v4.json',data)
    reports(p,archive,tables,graphs)
    # 최상위 파일은 최신 뷰이며 버전/기준일/실행ID별 원본 결과는 보존한다.
    for path in archive.glob('*'):
        if path.is_file():
            target=e.DATA/path.name;tmp=target.with_suffix(target.suffix+'.tmp');shutil.copyfile(path,tmp);tmp.replace(target)
    destination=e.DATA/'figures';destination.mkdir(exist_ok=True)
    for path in graphs:shutil.copyfile(path,destination/path.name)
    e.atomic_json(e.DATA/'future_latest_forecast_v4.json',dict(run_id=run_id,archive_directory=str(archive),model_version=m['version'],forecast_base_date=p['forecast_base_date'],forecast_from=p['forecast_from'],forecast_to=p['forecast_to'],total_predicted_kg=p['total_predicted_kg'],is_confirmed_order=False,inventory_analysis_performed=False))
    data['publication_seconds']=round(time.monotonic()-started,3);e.atomic_json(e.DATA/'future_demand_execution_v4.json',data)
    manifest();return data


def reports(p,folder,tables,graphs):
    m=p['model_metadata'];weekly=p['weekly'];product=p['product'];farm=p['farm'];top=product.loc[product.predicted_kg.idxmax()];topw=weekly.loc[weekly.predicted_weekly_kg.idxmax()]
    business=tables['future_demand_by_business_v4.csv'].query("period=='WEEKLY'")[['business_id','predicted_kg']];feed=tables['future_demand_by_feed_type_v4.csv'].query("period=='WEEKLY'")[['feed_type','predicted_kg']];stage=tables['future_demand_by_stage_v4.csv'].query("period=='WEEKLY'")[['feeding_stage','predicted_kg']]
    notes=[];specs=[('전체 7일','날짜','kg','요일/주기별 수요 피크','전체 공급 준비의 입력'),('사업자별','날짜/사업자','kg','사업자별 피크가 같은지','사업자별 계획을 구분'),('사료별','날짜/사료','kg','사료별 물량 차이','사료별 수요 계획'),('성장 단계별','날짜/단계','kg','같은 주문일을 공유하는 모의 단계의 연동','단계별 상품 계획'),('상품별 주간','사업자:상품','7일 kg','주간 예상 물량의 큰 상품','개별 상품별 검토'),('날짜/상품 히트맵','날짜 및 상품','kg 색상','상품·날짜 조합의 집중','일별 대응 우선순위'),('대표 농가','날짜','kg/확률','0.5 발생 기준과 조건부량의 차이','모델 판단 설명')]
    for i,(title,axis,unit,focus,use) in enumerate(specs,1):notes.append(f'''### 그래프 {i}: {title}

목적은 {title} 예상 수요의 구조를 보는 것이다. 축은 {axis}, 수치는 {unit}이다. {focus}를 읽는다. 전체 예상 {p['total_predicted_kg']:.4f}kg, 최대 상품/일은 {top.product_code} {pd.Timestamp(top.forecast_date).date()} {top.predicted_kg:.4f}kg다. 기존 분석에서 주기 위치·최근 주문·소비가 중요했으며 새 학습 버전에도 같은 계약을 적용했다. {use}에 참고하되 확정 주문/가용 재고/발주량으로 해석하지 않는다. 실제 미래값을 만들지 않았고 좋은/나쁜 정확도를 새로 계산할 수 없다.
''')
    daily=product.groupby('forecast_date').predicted_kg.sum();peak_day=daily.idxmax()
    sample=farm[farm.product_code=='P002-G'].sort_values(['business_id','farm_id']).iloc[0] if farm.product_code.eq('P002-G').any() else farm.iloc[0]
    sample_days=farm[(farm.farm_id==sample.farm_id)&(farm.product_id==sample.product_id)]
    observations=[f"전체 일별 최대는 {peak_day.date()}의 {daily.max():,.2f}kg다. 막대 높이의 합이 주간 총량과 같다.",
        '사업자별 주간 예상량: '+', '.join(f"사업자 {int(r.business_id)} {r.predicted_kg:,.2f}kg" for r in business.itertuples())+'.',
        '사료별 주간 예상량: '+', '.join(f"{r.feed_type} {r.predicted_kg:,.2f}kg" for r in feed.itertuples())+'. 포장 중량 환산은 적용하지 않았다.',
        '단계별 주간 예상량: '+', '.join(f"{r.feeding_stage} {r.predicted_kg:,.2f}kg" for r in stage.itertuples())+'. 같은 주문일을 공유하는 원본 분할 구조가 반영될 수 있다.',
        f"주간 최대 상품은 사업자 {topw.business_id}의 {topw.product_name}({topw.product_code}), {topw.predicted_weekly_kg:,.2f}kg다.",
        f"가장 진한 셀은 사업자 {top.business_id}, {top.product_code}, {pd.Timestamp(top.forecast_date).date()}의 {top.predicted_kg:,.2f}kg다. 같은 색은 같은 kg이며 정확도를 뜻하지 않는다.",
        f"대표 농가 {int(sample.farm_id)}, {sample.product_code}는 7일 중 {int(sample_days.predicted_order_occurs.sum())}일에 주문이 예상된다. 최종 합계는 {sample_days.predicted_kg.sum():,.2f}kg이며 확률이 0.5 미만인 날은 조건부량이 있어도 최종량은 0이다."]
    notes=[note+'\n주요 관측: '+fact+'\n' for note,fact in zip(notes,observations)]
    text=f'''# V4 39단계 운영 수요 예측 상세 보고서

## 구현 목적과 모델

최종 TWO_STAGE_RF_HARD를 별도 운영 모델로 구축했다. 사업자/상품별 농가 표본을 결합한 분류기와 양수량 회귀기를 각각 학습한다. 확률>=0.5이면 조건부량을 쓰고 아니면 0이다. RF-B의 21변수 순서/float32, 기존 트리100/max_depth12/min_samples_leaf5/seed42/n_jobs=-1을 유지했다. 설명변수는 {', '.join(e.FEATURES)}다. 월별 사육 두수는 직접 넣지 않았다. 두수는 기존 모의 소비/주문 생성에 간접 반영됐고 37-1에서 추가 모델 성능이 악화됐으나 일반적인 정보 무용성을 증명하지 않는다.

## 평가용과 운영용의 구분

과거 평가 모델은 기존 학습/평가 구간을 분리한 모델이다. 이번 {m['version']}은 확보된 전체 기간 {m['training_from']}~{m['training_to']}를 이력으로 사용한 최초 운영 버전이며 실제 정답 표본의 시작은 {m['first_training_target_date']}, 마지막은 {m['last_training_target_date']}다. 기준일 이후 목표값은 없다. 운영 모델 {m['model_count']}개는 별도 data/operational_models_v4/버전에 저장했고 기존 평가용 모델/분석/OracleCSV/ZIP을 수정하지 않았다.

참고 과거 성능 MAE 63.24kg/RMSE 111.31kg/7일 누적 MAE 237.64kg/물량 WAPE 4.55%는 과거 평가 모델의 연구 구간 결과다. 전체 자료로 재학습한 이번 운영 버전의 독립 성능이 아니다. 미래 실제량이 없어 새 MAE/RMSE/WAPE는 계산하지 않았다.

## 자동 기준일과 자료 확보

자동 선택 기준일: **{p['forecast_base_date']}**, 대상: **{p['forecast_from']}~{p['forecast_to']}**. 현재 날짜나 마지막 주문 사건일을 쓰지 않는다. 기존 V4 재현성 해시가 입력 5개 파일과 일치하고 원 생성의 전체 일별 범위가 인증된 경우 그 범위를 사용한다. 새 파일은 명시한 source별/사업자별/농가상품별 수집 완료 JSON이 필요하다. 주문 무발생일은 그 수집 완료 구간에서만 0으로 집계한다. 소비 날짜가 없으면 관측 0으로 바꾸지 않는다.

기준일은 모든 조합의 주문/소비 공통 인증 구간 중 마지막 연속 완료일의 최솟값이다. 원 자료 종료가 다르면 짧은 쪽에 맞춘다. 내부 결측 이후 자료를 자동 접합하지 않는 보수적 정책이며, 누락 때문에 기준일을 늦출 수 없으면 원인/제한을 반환한다. 최소 30일 이력이 필요하다. 범위·선택 근거는 future_data_completeness 및 run_metadata에 저장했다. 달력상 과거가 된 날이라도 최신 완료 자료보다 뒤이고 실제값이 없으면 자료 기준 미래다.

## 현재 예측 결과 (모의 자료 기반, 확정 주문 아님)

총 {p['total_predicted_kg']:.6f}kg. 농가/상품 {farm[['farm_id','product_id']].drop_duplicates().shape[0]}조합×{p['horizon']}일={len(farm)}행, 상품 {len(weekly)}개×{p['horizon']}일={len(product)}행이다. 농가/사업자상품/일별/주간 합계는 반올림 전 값으로 대조했다.

### 사업자별 주간 kg
{md(business)}

### 사료별 주간 kg
{md(feed)}

### 성장 단계별 주간 kg
{md(stage)}

### 개별 상품별 주간 kg
{md(weekly[['business_id','product_code','product_name','predicted_weekly_kg']])}

최대 상품/일: 사업자 {top.business_id}, {top.product_code} {top.product_name}, {pd.Timestamp(top.forecast_date).date()}, {top.predicted_kg:.6f}kg. 최대 주간 상품은 사업자 {topw.business_id}, {topw.product_code}, {topw.predicted_weekly_kg:.6f}kg다. 이 수치는 가용 재고/미입고/확정 주문과 합산한 발주 권장량이 아니며 40단계 계산은 하지 않았다.

## 학습/예측 분리와 실행

최초 학습:
`C:\\Users\\User\\.conda\\envs\\condamin\\python.exe analysis_v4/18_future_demand_forecast.py train`

학습과 무관한 반복 예측:
`C:\\Users\\User\\.conda\\envs\\condamin\\python.exe analysis_v4/18_future_demand_forecast.py predict`

새 자료 예측:
`... 18_future_demand_forecast.py predict --input-dir <CSV폴더> --coverage <완료범위.json> --model-version <저장버전>`

별도 재학습은 train 명령을 명시 실행한다. 매 train은 새 버전을 만들고 최신 포인터만 갱신한다. 중단 모델은 training_progress의 버전을 --resume-version으로 지정해 완료 모델을 재사용한다. 신규 상품/사업자 모델이 없으면 MODEL_RETRAIN_REQUIRED이며 다른 모델로 대체하지 않는다. 학습 종료일보다 과거 기준일에는 MODEL_TRAINED_AFTER_BASE를 반환한다. 새 실제 자료로의 출처 전환도 별도 정책 검토가 필요하다.

일반 predict에는 fit가 없다. Python API는 read_csv_input과 분리된 train(frames,metadata), predict(frames,metadata,version)이며 DataFrame 사전 5개로 재사용한다. API/Oracle 연결은 구현하지 않았다. coverage 예시는 future_input_contract_v4.md를 따른다. 입력/특징/목표가 같은 구조로 유지되면 날짜를 추가해도 코드 수정 없이 최신 완료일이 바뀐다.

## 저장과 40단계 연결

기준일/모델버전/실행ID별 경로에 전체 결과를 보존한다. 최상위 future_*.csv는 최신 뷰지만 이전 결과는 future_demand_runs_v4에 남는다. 모델은 별도 버전 경로에 immutable하게 보존한다. latest 포인터는 완료 모델만 가리킨다. 데이터 지문/모델 SHA/라이브러리 버전/출처/특징 순서/학습일/기준값을 metadata에 기록했다.

40단계는 future_latest_forecast_v4.json의 forecast_base_date와 해당 archive 결과를 함께 전달받아야 한다. 재고 분석과 수요 기준일을 따로 추정하지 않는다. 이번에는 가용 재고/미입고/출고 예정/안전재고/권장 발주를 계산하지 않았다.

## Oracle 제약 충돌

{p['Oracle_mapping_status']}. 최초 모델의 training_to와 forecast_base_date가 같다. HWP는 학습 종료일<기준일을 요구하므로 최초 run의 실제 Oracle 저장은 차단한다. 날짜를 허위 변경하지 않았다. RANDOM_FOREST 계열과 세부 구현명을 구분하고 기존 applied_model_version에 구현/버전을 대응하는 방안을 별도 문서에 기록했다. 새 완료일 이후 저장 모델로 예측하면 자연히 training_to<새 기준일이 될 수 있다. 별도 날짜 절단 재학습이나 제약 변경은 하지 않았다.

## 결측/운영 한계 및 검증

소비 내부 결측이나 완료 증명 없는 주문 공백은 0이 아니다. 최소 이력/중복/FK/사업자/수량/특징 계약을 검사한다. 데이터 부족/미완료/모델 부재/미래 학습/무결성 오류는 코드와 상세 원인으로 반환한다. 첫 주문 이력이 모자라면 기존 특징 정의의 -1/0 표식을 유지하며 모델의 학습 분포 밖일 수 있다. 실제 수집 지연 시각이 없으므로 업무일 자료는 마감에 확인됐다는 계약이 필요하다.

고정 주문 주기 및 단계 분할의 모의 구조가 강하다. 예측 피크는 주기와 최근 소비의 패턴을 반영할 수 있지만 인과적 실제 업무 검증은 아니다. 새 버전이 더 좋아졌다는 독립 성능 주장을 하지 않는다. 신규 날짜 테스트는 독립적인 메모리 fixture/메타데이터만 쓰며 운영 모의 거래를 생성하지 않는다. 최종 상세 테스트 결과는 future_demand_validation_v4.md에 기록한다.

학습 경과 {m['elapsed_seconds']:.3f}초, 순수 예측 호출 {p['prediction_seconds']:.3f}초다. 모델 저장/재로딩 비교, no-fit 예측, 미래 변조/삭제, 합계/기간/행 수 및 날짜 경계 검증을 별도로 수행한다. 검증 항목을 수행하지 않은 경우 완료로 보고하지 않는다.

## 그래프별 해설

{''.join(notes)}
'''
    (folder/'future_demand_forecast_report_v4.md').write_text(text,encoding='utf-8')
    brief=f'''# 39단계 요약

TWO_STAGE_RF_HARD 운영 학습과 재학습 없는 predict를 분리했다. 현재 날짜 대신 수집 완료 범위를 사용하며 기준일은 {p['forecast_base_date']}, 예측은 {p['forecast_from']}~{p['forecast_to']}다. 분류확률 0.5 이상에서 조건부량을 쓰고 농가별로 계산해 합산한다.

7일 예상 총량은 **{p['total_predicted_kg']:.4f}kg**이며 확정 주문이 아니다.

{md(business)}

{md(feed)}

신규 데이터는 CSV+완료범위 JSON 또는 DataFrame+메타데이터로 전달해 predict한다. 신규 상품 모델이 없거나 출처/특징 계약이 바뀌거나 운영 드리프트에 따라 재학습 검토가 필요하면 별도 train을 실행한다. predict는 자동 재학습하지 않는다. 버전·기준일별 이전 결과는 보존한다.

최초 전체 자료 학습 종료일과 기준일이 같아 Oracle의 엄격한 날짜 조건에는 충돌한다. INSERT하지 않고 별도 대응 문서에 차단 사유를 남겼다. 다음 재고 단계는 latest 포인터와 같은 forecast_base_date의 product/weekly 결과를 받는다. 40단계 기능은 구현하지 않았다. 미래 실제 주문량이 없어 새 정확도 지표는 계산하지 않았다.
'''
    (folder/'future_demand_brief_v4.md').write_text(brief,encoding='utf-8')
    validation=f'''# 39단계 현재 실행 구조 검증

- 자료 완료 근거와 공통 범위 검증 후 기준일 {p['forecast_base_date']} 선택.
- {len(farm)}개 농가 예측/ {len(product)}개 상품 일별 예측/ {len(weekly)}개 주간 상품 합계.
- NaN/무한대/음수/중복/예측기간/합계 및 저장 모델 특징 계약 검증 PASS.
- predict 호출의 재학습 없음: {not p['trained_during_prediction']}.
- Oracle 날짜 규칙 상태: {p['Oracle_mapping_status']} (알려진 저장 차단 사유이며 날짜를 허위 수정하지 않음).
- 독립 날짜/재로딩/no-fit/미래 변조 등 전체 테스트는 별도 validate 명령의 결과를 추가한다.
'''
    (folder/'future_demand_validation_v4.md').write_text(validation,encoding='utf-8')


def input_contract():
    text='''# 운영 입력/완료 범위 계약

코어는 farms/products/orders/order_items/farm_daily_consumptions의 pandas DataFrame 사전과 메타데이터를 받는다. CSV/서비스/DB 조회 계층은 데이터를 전달하는 어댑터이며 코어에서 특정 입력 파일 경로를 열지 않는다. 출처·농가/상품 소속·PK/FK/수량·소비 UK를 검사한다.

현재 인증 V4는 5개 입력 파일 해시 및 기존 전체 생성 기간으로 완료 범위를 확인한다. 한 행이라도 바뀐 새로운 입력은 자동 V4 인증을 사용하지 않고 명시적인 coverage JSON을 요구한다. 실제 수집기가 완료 여부를 보장해야 하며 마지막 주문 발생일만으로 complete_through를 만들지 않는다.

예시(날짜는 실제 수집기의 값으로 전달):
```json
{
  "coverage": {
    "orders": {"complete_from": "YYYY-MM-DD", "complete_through": "YYYY-MM-DD", "incomplete_dates": []},
    "consumption": {"complete_from": "YYYY-MM-DD", "complete_through": "YYYY-MM-DD", "incomplete_dates": []}
  },
  "data_policy": {"order_sources": ["SIMULATED"], "consumption_sources": ["SIMULATED"]},
  "evidence": {"kind": "COLLECTOR_CLOSE_MANIFEST", "source": "수집기/배치 식별 정보"}
}
```
각 source 아래 by_business 배열의 business_id별 동일 날짜 필드를 둘 수 있고, by_farm_product 배열은 farm_id/product_id별 범위를 덮어쓴다. 실제 출처 ACTUAL/REPORTED로 바꾸려면 모델의 source policy와도 호환/검토되어야 한다. 출처를 조용히 혼합하지 않는다.

일별 무주문은 인증된 전체 수집 범위에서만 0으로 채운다. 소비 결측은 0으로 대체하지 않는다. 내부 결측이 있으면 처음 빠진 날짜 이전까지만 연속 확보를 인정하는 보수적 정책이다. 누락을 해결하지 않은 채 이후 자료가 있다고 최신일을 확정하지 않는다. 모든 조합의 공통 완료일을 쓰며 최소 30일 이력, 학습에는 추가 7일 정답이 필요하다.

동일 날짜의 다른 주문 ID는 한 농가/상품/일 사건으로 합산한다. 중복 PK/소비 UK는 오류다. 미래 날짜의 미완료/인증 범위 밖 자료는 특징과 학습에 넣지 않는다. 요청 as-of는 공통 완료 범위 안에 있어야 하고 model.training_to보다 앞서면 사용을 거부한다.

신규 사업자/상품은 대응 모델이 없으면 MODEL_RETRAIN_REQUIRED다. 임의로 다른 ID의 모델을 대용하지 않는다. 신규 농가는 사업자/상품 공통 모델의 입력 이력/완료 범위를 충족해야 하고 학습 분포와 다를 수 있어 운영 품질 확인이 필요하다.

모델 저장 구조: data/operational_models_v4/<version>/metadata.json, business-product별 classifier/regressor와 SHA. latest.json은 완료 버전만 가리킨다. 이전 버전은 덮어쓰지 않는다. 예측 구조: data/processed_v4/future_demand_runs_v4/<version>/<base>/<run_id>/, latest 뷰는 별도 복사본이다.
'''
    (e.DATA/'future_input_contract_v4.md').write_text(text,encoding='utf-8')


def manifest():
    input_contract();paths=[p for p in (e.ROOT/'analysis_v4').glob('*.py') if p.name in e.NEW_SOURCES]
    paths += [p for p in e.MODEL_ROOT.rglob('*') if p.is_file()]
    paths += [p for p in e.DATA.rglob('*') if p.is_file() and (p.name.startswith('future_') or 'future_demand_runs_v4' in p.parts or (p.parent.name=='figures' and p.name.startswith('18_'))) and p.name!='future_demand_output_manifest_v4.csv']
    frame=pd.DataFrame([dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=e.digest(p)) for p in sorted(set(paths))]);save(frame,e.DATA/'future_demand_output_manifest_v4.csv');return len(frame)+1
