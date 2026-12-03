"""50단계의 A002~A011 자료만 등록한다. 웹에서 임의 경로를 받지 않는다."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[2];WEB=ROOT/'web';OUT=ROOT/'data/processed_v4/web_stage_52'
def readcsv(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
    cat=[r for r in readcsv(ROOT/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv') if r['menu_id'] in ['M02','M03','M04','M05','M06']]
    registry=[r for r in json.loads((WEB/'catalog/datasets.json').read_text(encoding='utf-8')) if not r.get('basic')]
    term_columns={'demand_kg':'confirmed-order','mean_kg':'mean','variance_kg2':'variance','std_kg':'std','cv_percent':'CV','pearson_r':'correlation','r2':'R2','ma7_kg':'MA7','ma14_kg':'MA14','ma30_kg':'MA30','interval_mean':'cycle','interval_std':'std','qty_mean_kg':'order-quantity','daily_consumption_mean_kg':'consumption','daily_order_mean_kg':'mean','head_mean':'herd','head_interval':'interaction','growing_mean':'feeding-stage','early_mean':'feeding-stage','late_mean':'feeding-stage','growing_coefficient':'coefficient','early_coefficient':'coefficient','late_coefficient':'coefficient','head_count':'herd','source_month':'source-month','available_date':'as-of','source_farm_code':'farm-code','difference_rate_percent':'relative-difference','expected_order_qty_kg':'cycle-quantity','date':'date-shift','order_error_kg':'residual','zero_days':'zero-demand','sample_count':'sample-size','observed_days':'sample-size'}
    specs=[
      ('table_summary','V4 테이블별 저장 검증','data/oracle_v4/reports/table_summary.csv','M02',None,'V4'),
      ('v3_summary','V3 테이블별 저장 검증','data/oracle_v3/reports/table_summary.csv','M02',None,'V3'),
      ('mapping','V3→V4 상품 ID 대응','data/oracle_v4/reports/product_id_mapping.csv','M02',None,'V3→V4 대응'),
      ('quantity_comparison','V3/V4 수량 보존 대조','data/oracle_v4/reports/v3_v4_comparison.csv','M02',None,'V3/V4 대조'),
      ('supplier_policy','공급업체 발주배수 변환 대조','data/oracle_v4/reports/purchase_multiple_comparison.csv','M02',None,'V3/V4 대조'),
      ('coefficients','성장 단계 배분·원본 계수 대조','data/oracle_v4/reports/stage_coefficient_comparison.csv','M02',None,'원본/V4 대조'),
      ('daily','V4 일별 확정 주문 수요','data/processed_v4/daily_demand_v4.csv','M03','date','V4'),
      ('monthly','V4 월별 주문 수요','data/processed_v4/web_stage_52/views/monthly.csv','M03','date','V4'),
      ('yearly','V4 연도별 주문 수요','data/processed_v4/web_stage_52/views/yearly.csv','M03','date','V4'),
      ('statistics','V4 상품별 기초 통계 · 전체 기간','data/processed_v4/web_stage_52/views/statistics.csv','M04',None,'V4'),
      ('moving_average','V4 MA7·MA14·MA30','data/processed_v4/web_stage_52/views/moving_average.csv','M05','date','V4'),
      ('product_correlation','V4 상품쌍 일별 수요 상관 · 전체 기간','data/processed_v4/web_stage_52/views/product_correlation.csv','M05',None,'V4'),
      ('farm_statistics','V4 농가별 주기·주문·소비·두수 연결','data/processed_v4/web_stage_52/views/farm_statistics.csv','M06',None,'V4 + 원본 두수 참조'),
      ('herd_monthly','원본 월별 두수 · V4 ID/날짜 대응','data/processed_v4/web_stage_52/views/herd_monthly.csv','M06','date','원본 두수 / V4 대응'),
      ('herd_mean','원본 농가별 평균 두수 · V4 ID 대응','data/processed_v4/web_stage_52/views/herd_mean.csv','M06',None,'원본 두수 / V4 대응'),
      ('weekday','V4 상품별 요일 주문 패턴','data/processed_v4/web_stage_52/views/weekday.csv','M06',None,'V4'),
      ('regression_saved','기존09 회귀 A/B/C/D · 저장 로그4자리','data/processed_v4/web_stage_52/views/regression_saved.csv','M06',None,'V4 연구 로그'),
      ('trained_coefficients','37-1 학습기간 전용 소비 계수 · 저장값','data/processed_v4/farm_herd_coefficients_v4.csv','M06',None,'V4 연구: 학습기간 한정')]
    for id,title,path,menu,date,version in specs:
        file=ROOT/path;assert file.is_file(),path
        with file.open(encoding='utf-8-sig',newline='') as f:columns=next(csv.reader(f))
        filters=[c for c in ['business_id','product_id','farm_id'] if c in columns]
        if id in ['mapping','quantity_comparison','supplier_policy','coefficients']:filters=[]
        numeric=[c for c in columns if c.endswith(('_kg','_kg2','_percent','_mean','_std','_min','_max','_interval')) or c in ['days','rows','failures','checks','order_days','zero_days','calendar_days','weekday','pearson_r','r2','head_count','growing','early_fattening','late_fattening','sample_count','observed_days','slope','intercept','growing_coefficient','early_coefficient','late_coefficient','coefficient_kg_per_head_day']]
        entry=dict(id='basic_'+id,title=title,path=path,kind='csv',basic=True,menu_id=menu,data_version=version,filter_support=filters,numeric_columns=numeric,column_precision={c:4 for c in ['pearson_r','r2','slope','intercept','growing_coefficient','early_coefficient','late_coefficient','coefficient_kg_per_head_day']},column_terms={c:term_columns[c] for c in columns if c in term_columns},unit='컬럼별 단위',term_ids=['kg','mean','std','NULL'])
        if date:entry['date_column']=date
        if date=='date':entry['column_terms']['date']='date-shift' if id=='herd_monthly' else 'date'
        entry['column_terms']['feeding_stage']='feeding-stage'
        if id=='farm_statistics':entry['column_terms']['qty_per_head_day_kg']='per-head-day'
        if id=='regression_saved':entry['column_terms']['model']='regression'
        registry.append(entry)
    documents={};graphs={}
    for row in cat:
        for path in filter(None,row['saved_results'].split('; ')):
            if Path(path).suffix.lower() in ['.txt','.md','.json'] and not any(x in path for x in ['preservation','protected_hashes']):documents[path]=row['menu_id']
        for path in filter(None,row['saved_graphs'].split('; ')):graphs[path]=row['menu_id']
    for index,(path,menu) in enumerate(sorted(documents.items()),1):
        assert (ROOT/path).is_file();registry.append(dict(id=f'basic_doc_{index:02}',kind='text',title=Path(path).name,path=path,basic=True,menu_id=menu,data_version='V3 설명' if '/oracle_v3/' in path else '원본/V2 설명' if path=='data/README.txt' else 'V4 연구/검증',term_ids=['confirmed-order','simulated','regression']))
    for index,(path,menu) in enumerate(sorted(graphs.items()),1):
        assert (ROOT/path).is_file();name=Path(path).stem
        if name.startswith('07_'):title='상품별 평균 주문 간격과 주문량 · 기존 산점도';axis='가로: 평균 주문 간격(일) / 세로: 평균 주문량(kg)'
        elif name.startswith('10_'):title='상품별 일평균 소비량과 주문량 · 기존 산점도';axis='가로: 일평균 소비량(kg) / 세로: 일평균 주문량(kg)'
        elif name.startswith('08_'):title='농가별 사육 두수·성장 단계 · 기존 그림';axis='가로: 농가 / 세로: 평균 사육 두수(마리)'
        elif name.startswith('09_'):title='사육 두수·주기·주문량 회귀 · 기존 그림';axis='축과 범례는 저장된 원본 그림의 조건을 따릅니다.'
        elif name.startswith('12_'):title='저장된 대표 상품의 이동평균 · 기존 그림';axis='가로: 날짜 / 세로: 주문량·이동평균(kg)'
        elif name.startswith('16_'):title='농가·상품 주문 간격 분포 · 기존 그림';axis='가로/세로: 원본의 주문 간격·빈도 표시'
        else:title='요일별 주문 패턴 · 기존 그림';axis='축/단위: 저장된 원본의 요일·주문량·빈도'
        registry.append(dict(id=f'basic_graph_{index:02}',kind='png',title=title+' / '+name,path=path,basic=True,menu_id=menu,data_version='V4 연구',axis=axis,legend='저장 원본의 범례 참조',unit='원본 그림의 단위',note='기존 연구 원본 그림 · 선택 필터 미반영 · 생성 조건은 함께 제공되는 로그 참조',term_ids=['correlation','scatter','cycle','consumption','herd']))
    descriptions={
      'M02':('데이터 버전·품질·상품 분할과 수량 보존의 근거를 확인합니다.','V4 현재 표와 V3 비교·원본 설명을 별도 자료로 표시합니다. 빈 표는 누락이 아니라 승인된 미입력 상태일 수 있습니다.','새 DB 검증/재구축은 실행하지 않습니다. 원본 설명과 현재 V4 수량을 혼용하지 않습니다.',['PK','FK','allocation','feeding-stage','package-weight','confirmed-order','simulated','NULL']),
      'M03':('확정 주문의 일별·월별·연도별 분포와 합계를 확인합니다.','월/연은 기존 일별 수요를 달력 단위로 합산했습니다. 첫·마지막 달과 해는 부분 기간입니다.','정적 월·연 자료의 기간 필터는 버킷 시작일 기준입니다. 임의 기간 재집계는53단계의 공통 실행/저장 연결 대상입니다.',['confirmed-order','aggregation','calendar-year','partial-period','zero-demand','kg']),
      'M04':('상품별 평균·분산·표준편차·변동계수와 무주문일을 비교합니다.','표본 분산/표준편차는 ddof=1, CV는 std/mean×100입니다. 기존05 로그와 비교할 수 있습니다.','전체 기간 기술통계이며 예측 성능이 아닙니다. 평균0의 CV와 표본 부족의 분산/std는 NULL입니다.',['mean','variance','std','CV','median','sample-size','zero-demand','NULL']),
      'M05':('상품쌍 상관·산점도와 MA7/MA14/MA30을 확인합니다.','상관표는 같은 사업자의 전체 기간 상품쌍을 양방향으로 제공합니다. 새 산점도는 실제 짝지어진 일별 수요, 이동평균은 상품별 과거 관측 창입니다.','상관은 인과관계가 아닙니다. 초기 이동평균의 필요한 관측 부족은 NULL입니다. 정적 그림은 현재 필터를 반영하지 않습니다.',['correlation','scatter','MA7','MA14','MA30','rolling-window','causality','paired-observation','NULL']),
      'M06':('농가별 두수·단계·주문 주기·소비량·회귀 연구를 확인합니다.','동일 날짜 주문은 하나의 일별 사건입니다. 원본 월별 두수는 농가 코드를 연결하고 원본월·1421일 이동 기준일·이용가능일을 함께 표시합니다.','기존09 회귀는 전체 기간 설명용 저장 로그이며 재적합하지 않았습니다. 높은 R²는 미래 예측/인과 보장이 아닙니다. 37-1 학습기간 전용 계수와 구분합니다.',['herd','feeding-stage','farm-code','source-month','date-shift','as-of','cycle','order-quantity','consumption','regression','R2','coefficient','intercept','interaction','residual','relative-difference','cycle-quantity','weekday','causality','simulated'])}
    pages=[]
    for menu,(purpose,interpretation,limits,terms) in descriptions.items():
        rows=[r for r in cat if r['menu_id']==menu];pages.append(dict(menu_id=menu,checklist_ids=[r['item_id'] for r in rows],title=rows[0]['menu_name'],purpose=purpose,interpretation=interpretation,limitations=limits,term_ids=terms,datasets=[r['id'] for r in registry if r.get('basic') and r.get('menu_id')==menu and r['kind']=='csv'],documents=[r['id'] for r in registry if r.get('basic') and r.get('menu_id')==menu and r['kind']=='text'],graphs=[r['id'] for r in registry if r.get('basic') and r.get('menu_id')==menu and r['kind']=='png'],execution='기존 결과 조회가 기본입니다. 기술통계는 별도 조회용 표로 연결했으며, 신규 실행·기간 재집계·새 저장은53단계 연결 대상입니다. 회귀 재적합은 별도 승인 필요.'))
    write(WEB/'catalog/datasets.json',registry);write(WEB/'catalog/basic_pages.json',pages)
    menus=json.loads((WEB/'catalog/menus.json').read_text(encoding='utf-8'))
    for m in menus:
        if m['id'] in descriptions:m['ready']=True
    write(WEB/'catalog/menus.json',menus)
    write(OUT/'resource_summary_52.json',dict(screens=len(pages),checklist_items=sum(len(p['checklist_ids']) for p in pages),csv=len(specs),documents=len(documents),graphs=len(graphs)))
    print(json.dumps(dict(csv=len(specs),documents=len(documents),graphs=len(graphs)),ensure_ascii=False))
if __name__=='__main__':main()
