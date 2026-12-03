"""기존 등록 규약으로 누락 원문만 보완한다. 연구 실행 없음."""
import csv,json
from pathlib import Path
R=Path(__file__).resolve().parents[2]
def load(n):return json.loads((R/n).read_text(encoding='utf-8'))
def save(n,d):(R/n).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
    ds=load('web/catalog/datasets.json');basic=load('web/catalog/basic_pages.json');research=load('web/catalog/research_pages.json')
    sources=[
        ('cycle','data/processed_v4/farm_cycle_statistics_v4.csv','M07','농가·상품·평가 기준일별 주문 주기 원문','V4 연구 · 예측 기준일까지의 통계'),
        ('herd','data/original/farm_monthly_herd.csv','M06','원본 월별 사육 두수 · 원본 농가 코드/날짜','원본 V2 생성 보조 자료 · V4 날짜 아님'),
        ('profiles','data/original/stage_profiles.csv','M06','원본 성장 단계별 모의 생성 계수','원본 V2 모의 생성 참고 계수 · 학습 계수와 구분'),
        ('availability','data/processed_v4/extended_herd_availability_v4.csv','M06','두수 정보 이용 가능 시점 · 과거 기준일별','V4 두수 날짜 대응 · 원본 월과 V4 이용 가능일 구분'),
        ('training','data/processed_v4/farm_herd_coefficient_training_audit_v4.csv','M06','농가 두수 계수 학습기간 감사 원문','V4 과거 연구 학습 감사 · 평가기간 학습 제외 근거'),
        ('guide','data/processed_v4/api_documentation_stage_45/api_integration_guide_45.md','M21','45단계 API 연동 원문 · 이후 수정 안내와 함께 확인','과거45단계 명세 · 현재46/47 보완 안내 우선')]
    for key,path,menu,title,version in sources:
        id='supplement56_'+key
        if any(d['id']==id for d in ds):continue
        d=dict(id=id,title=title,path=path,kind='text' if key=='guide' else 'csv',data_version=version,menu_id=menu,unit='원문 단위',term_ids=['cycle','herd','date-shift','training-to','provenance'])
        if key!='guide':
            with (R/path).open(encoding='utf-8-sig',newline='') as f:cols=next(csv.reader(f))
            d.update(columns=cols,filter_support=[c for c in ['business_id','product_id','farm_id'] if c in cols] if key not in ['herd','training'] else [],numeric_columns=[c for c in cols if c.endswith(('_kg','_days','_count')) or c in ['head_count','growing','early_fattening','late_fattening']],column_terms={'origin_date':'origin','source_month':'source-month','training_last_date':'training-to','farm_id':'identifier'},column_precision={})
        if menu=='M07':
            d.update(research55=True,streaming=True,origin_support=True,model_column=None,model_values=[],scope_support=False,scope_values=[])
            next(p for p in research if p['menu_id']==menu)['datasets'].append(id)
        elif menu=='M06':
            d.update(basic=True)
            next(p for p in basic if p['menu_id']==menu)['datasets'].append(id)
        else:
            d.update(research55=True)
            next(p for p in research if p['menu_id']==menu)['documents'].append(id)
        ds.append(d)
    save('web/catalog/datasets.json',ds);save('web/catalog/basic_pages.json',basic);save('web/catalog/research_pages.json',research)
    p=R/'web/static/js/basic.js';s=p.read_text(encoding='utf-8');s=s.replace("syncKind(){const id=$('dataset').value;", "syncKind(){const id=$('dataset').value;if(id.startsWith('supplement56_'))$('plot-kind').value='none';")
    p.write_text(s,encoding='utf-8')
if __name__=='__main__':main()
