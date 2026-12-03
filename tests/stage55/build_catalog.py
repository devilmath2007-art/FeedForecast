"""50단계 자료 목록으로 연구/과거 이력/그래프를 등록한다. 학습·예측 실행 없음."""
import csv,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
from feedforecast.web_result_store import WebResultStore
O=R/'data/processed_v4/web_stage_55'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
    store=WebResultStore(R);old=[d for d in store.registry() if not d.get('research55')];registry=list(old);by_path={store.resolve(d).relative_to(R).as_posix():d for d in old}
    catalog=rows(R/'data/processed_v4/web_design_stage_50/web_analysis_catalog_50.csv');asset=rows(R/'data/processed_v4/web_design_stage_50/source_asset_inventory_50.csv')
    model_sources={r['model']:r['source'] for r in rows(R/'data/processed_v4/model_comparison_input_validation_v4.csv')}
    test=rows(R/'data/processed_v4/test_demand_v4.csv');dates=sorted({r['date'] for r in test})
    targets={'A013','A014','A015','A016','A017','A018','A019','A020','A021','A022','A023','A024','A025','A032','A034'}
    pages={};manifest=[]
    def add(path,menu):
        path=path.replace('\\','/');p=R/path
        if not p.is_file():raise ValueError('목록 자료 없음: '+path)
        if path in by_path:return by_path[path]['id']
        kind='png' if p.suffix=='.png' else 'csv' if p.suffix=='.csv' else 'text'
        if p.suffix not in ['.png','.csv','.json','.md','.txt']:raise ValueError(path)
        d=dict(id=f'research55_{len(manifest)+1:03}',title=p.stem,path=path,kind=kind,research55=True,menu_id=menu,data_version='V4 · 연구 저장 자료',term_ids=[],unit='원문 단위')
        if kind=='csv':
            with p.open(encoding='utf-8-sig',newline='') as f:
                reader=csv.DictReader(f);columns=reader.fieldnames
                if not columns:raise ValueError('헤더 없음: '+path)
                d.update(columns=columns,filter_support=[k for k in ['business_id','product_id','farm_id'] if k in columns],numeric_columns=[c for c in columns if c.endswith(('_kg','_days')) or c in ['MAE','RMSE','MAE_7days','Bias','WAPE','importance','CI95_low','CI95_high','difference_new_minus_reference']],streaming=p.stat().st_size>4*1024*1024,model_column='model' if 'model' in columns else 'arm' if 'arm' in columns else None,scope_support='scope' in columns,origin_support='origin_date' in columns,date_column='forecast_date' if 'forecast_date' in columns else None)
                if d['streaming']:
                    d['model_values']=[m for m,source in model_sources.items() if source==p.name]
                    d['scope_values']=[]
                else:
                    model_values=set();scope_values=set()
                    for i,r in enumerate(reader):
                        if i>=50000:d['streaming']=True;break
                        if d['model_column'] and r[d['model_column']]:model_values.add(r[d['model_column']])
                        if 'scope' in columns and r['scope']:scope_values.add(r['scope'])
                    d.update(model_values=sorted(model_values),scope_values=sorted(scope_values))
                d['evaluation_source']=p.name in set(model_sources.values())
                d['column_terms']={c:term(c) for c in columns}
        if kind=='png':d.update(axis='축·단위는 원본 연구 그림에 표기되어 있습니다.',legend='원본 범례와 해당 연구 원문을 확인하세요.',note='과거 연구/실행 당시 조건이며 현재 필터와 신규 운영 결과를 반영하지 않습니다.')
        registry.append(d);manifest.append(d);by_path[path]=d;return d['id']
    for row in catalog:
        if row['item_id'] not in targets:continue
        menu=row['menu_id'];spec=pages.setdefault(menu,dict(menu_id=menu,checklist_ids=[],datasets=[],documents=[],graphs=[]))
        spec['checklist_ids'].append(row['item_id'])
        for key in ['saved_results','saved_graphs']:
            for path in filter(None,row[key].split('; ')):
                id=add(path,menu);d=next(d for d in registry if d['id']==id);dest={'csv':'datasets','png':'graphs','text':'documents'}[d['kind']]
                if id not in spec[dest]:spec[dest].append(id)
    extras={'M07':['farm_herd_forecast_metrics_v4.csv','farm_herd_model_comparison_v4.csv'],'M08':['model_selection_decision_v4.json','farm_cycle_forecast_metrics_v4.csv','farm_herd_forecast_metrics_v4.csv'],'M13':['model_stability_40_4/preregistered_plan_40_4.json']}
    for menu,paths in extras.items():
        for file in paths:
            id=add('data/processed_v4/'+file,menu);d=next(d for d in registry if d['id']==id);dest='datasets' if d['kind']=='csv' else 'documents'
            if id not in pages[menu][dest]:pages[menu][dest].append(id)
    purposes={'M07':'과거 연구 예측을 현재 운영 예측과 구분합니다.','M08':'16개 모델의 같은 평가 조건에서 일별·주간 오차와 운영 선정 근거를 비교합니다.','M09':'기존 학습 결과의 설명변수 중요도와 분류/수량 모델 차이를 확인합니다.','M10':'과거 백테스트·시간 분리·월별 워크포워드 평가 설계를 확인합니다.','M11':'쌍체 블록 부트스트랩의 성능 차이와 신뢰구간을 확인합니다.','M12':'학습 종료일 포함/제외 규칙과39/39-1 연구 결과 차이를 구분합니다.','M13':'고정 모델과 월별 확장 학습의 효과·안정성·악화 사례를 확인합니다.','M14':'농가 상대 재고 대용의 식별 한계와 낮은 성능·민감도를 확인합니다.','M19':'보존된 과거/신규 실행의 조건·상태·결과를 확인합니다.','M21':'서버 생존과 실제 준비 상태, 자료·모델·검증 환경 범위를 구분합니다.'}
    purposes['M07']='과거 평가의 이동평균·농가 주기 모델을 운영 신규 예측과 구분하여 확인합니다.'
    term_ids=sorted({r for row in catalog if row['item_id'] in targets for r in row['term_ids'].split('; ')})
    for menu,spec in pages.items():
        spec.update(purpose=purposes[menu],hypothesis='별도 사전 가설이 확인되지 않은 비교는 탐색적 사후 해석입니다. 원문 연구 목적/가설을 확인하며 이번 화면 구현에서 새 가설·검정을 만들지 않습니다.',interpretation='원래 모델명과 평가 범위·날짜·집계 단위를 유지합니다. 낮은 성능과 악화 결과도 표시합니다. 운영 모델이 모든 지표에서 우월하거나 통계적으로 확정됐다고 해석하지 않습니다.',limitations='고정 주문 주기 모의 자료이며 반복 탐색한 평가 구간을 재사용했습니다. 중요도는 인과효과가 아니고 상대 재고는 실제 농가 보유량이 아닙니다. 새 학습·튜닝·원 연구 실행을 하지 않습니다.',execution='저장 결과 조회가 기본입니다. M10의 저장 예측 평가 재집계만 일반 실행기에 연결합니다. 모델 적합/재학습·부트스트랩 재실험·월별 재학습 연구는 별도 승인 대상입니다.',term_ids=term_ids)
        if menu in ['M10','M13']:spec['hypothesis']='40-4 사전 기록 가설은 별도 원문에서 제공합니다. 최신 자료 추가가 개선을 보장하지 않고 상품별 악화·일별/주간 차이가 가능하다고 명시했습니다.'
        # 작은 요약을 기본으로, 대용량 사례 표는 사용자가 명시 선택한다.
        spec['datasets'].sort(key=lambda id:(next(d for d in registry if d['id']==id).get('streaming',False),0 if 'comparison_summary' in next(d for d in registry if d['id']==id)['path'] else 1))
    # 50단계의153개 그래프를 경로로만 재사용한다. 복제하지 않는다.
    gallery=[]
    for a in asset:
        if a['suffix']!='.png':continue
        path=a['relative_path'].replace('\\','/');menu=next((p['menu_id'] for p in pages.values() if any(next(d for d in registry if d['id']==id)['path']==path for id in p['graphs'])),'M19' if '/runs/' in path or '/future_demand_runs_v4/' in path else 'M06' if '/figures/0' in path else 'M08')
        id=add(path,menu);entry=by_path[path];archive='/runs/' in path or '/future_demand_runs_v4/' in path
        gallery.append(dict(id=id,title=entry['title'],menu_id=menu,kind='archived_run' if archive else 'research',group=path.split('/figures/')[0],path=path,source_run_id=path.split('/figures/')[0].split('/')[-1] if archive else None))
    histories=[]
    row=next(r for r in catalog if r['item_id']=='A032')
    metadata_paths=[p for p in row['saved_results'].split('; ') if p.endswith(('execution_39_1.json','execution_v4.json','future_demand_run_metadata_v4.json'))]
    for index,path in enumerate(metadata_paths):
        m=json.loads((R/path).read_text(encoding='utf-8'));directory=str(Path(path).parent).replace('\\','/');run=directory.split('/')[-1]
        ids=[d['id'] for d in registry if d['path'].startswith(directory+'/')]
        histories.append(dict(id='archive_'+str(index+1),run_id=m.get('run_id',run),metadata_id=by_path[path]['id'],source_directory=directory,source_kind='archived_run',metadata_path=path,assets=ids,graphs=[g['id'] for g in gallery if g['path'].startswith(directory+'/')]))
    write(R/'web/catalog/datasets.json',registry);write(R/'web/catalog/research_pages.json',list(pages.values()));write(R/'web/catalog/graph_gallery.json',gallery);write(R/'web/catalog/archive_runs.json',histories)
    write(R/'web/catalog/research_evaluation.json',dict(model_sources={m:by_path['data/processed_v4/'+source]['id'] for m,source in model_sources.items()},actual_source='data/processed_v4/test_demand_v4.csv',actual_from=dates[0],actual_complete_through=dates[-1]))
    menus=store.json('web/catalog/menus.json')
    for m in menus:
        if m['id'] in pages:m['ready']=True
    write(R/'web/catalog/menus.json',menus)
    write(O/'resource_summary_55.json',dict(pages=len(pages),new_registered=len(manifest),csv=sum(d['kind']=='csv' for d in manifest),documents=sum(d['kind']=='text' for d in manifest),graphs_new=sum(d['kind']=='png' for d in manifest),gallery_graphs=len(gallery),archive_runs=len(histories),models=list(model_sources)))
    print('55카탈로그:',len(manifest),'새 등록 / 그래프',len(gallery),'/ 모델',len(model_sources))

def term(c):
    return {'MAE':'MAE','RMSE':'RMSE','MAE_7days':'weekly-MAE','Bias':'Bias','WAPE':'WAPE','scope':'macro','model':'research-model','arm':'retraining','importance':'importance','origin_date':'origin','forecast_date':'date','predicted_kg':'forecast','actual_kg':'actuals','CI95_low':'CI','CI95_high':'CI','includes_zero':'CI','training_to':'training-to','feature':'feature'}.get(c,'identifier' if c.endswith('_id') else 'research-condition')
if __name__=='__main__':main()
