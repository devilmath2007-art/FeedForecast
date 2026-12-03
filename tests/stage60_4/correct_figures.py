"""Regenerate only the five audited monthly charts from saved metrics; no research imports."""
from pathlib import Path
import csv,json,hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'data/processed_v4/web_visual_stage_60_4'

def generate():
    source=ROOT/'data/processed_v4/model_stability_40_4/model_stability_monthly_metrics_40_4.csv'
    with source.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    folder=OUT/'figures';folder.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white','text.color':'#213a56','axes.labelcolor':'#213a56','xtick.color':'#213a56','ytick.color':'#213a56'})
    records=[]
    for index,metric in enumerate(['MAE','RMSE','MAE_7days','Bias','WAPE'],2):
        scope='all_product_cases_micro' if metric=='WAPE' else 'product_macro_mean'
        selected=[r for r in rows if r['scope']==scope];months=sorted({r['validation_month'] for r in selected});values={arm:[next(r[metric] for r in selected if r['arm']==arm and r['validation_month']==month) for month in months] for arm in ['A','B']}
        fig,ax=plt.subplots(figsize=(11,6));x=list(range(len(months)))
        for arm,offset,color,label in [('A',-.18,'#1f77b4','A 고정'),('B',.18,'#ff7f0e','B 월별 재학습')]:
            ax.bar([v+offset for v in x],[float(v) for v in values[arm]],width=.36,color=color,label=label)
        ax.axhline(0,color='gray',lw=.5,label='_nolegend_')
        ax.set(xticks=x,xticklabels=months,xlabel='평가월',ylabel='%' if metric=='WAPE' else 'kg',title='월별 '+metric+(' (전체 물량 비율)' if metric=='WAPE' else ' (상품 지표 평균)'))
        # Explicit bar handles prevent the zero reference line from being mistaken for A.
        ax.legend(handles=[Patch(facecolor='#1f77b4',label='A 고정'),Patch(facecolor='#ff7f0e',label='B 월별 재학습')])
        fig.suptitle('2026년8~10월 | A: 2025-11-20 고정 | B: 월초 재학습 | 저장 지표의 범례 정정본',fontsize=10)
        fig.tight_layout();name=f'40_4_{index:02d}_{metric}.png';target=folder/name;fig.savefig(target,dpi=140,bbox_inches='tight',facecolor='white');plt.close(fig)
        original=ROOT/'data/processed_v4/model_stability_40_4/figures'/name
        records.append(dict(metric=metric,scope=scope,months=months,values=values,legend={'A':'#1f77b4','B':'#ff7f0e','zero_line':'excluded'},original=original.relative_to(ROOT).as_posix(),original_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),corrected=target.relative_to(ROOT).as_posix(),corrected_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    (OUT/'correction_manifest.json').write_text(json.dumps({'source':source.relative_to(ROOT).as_posix(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'figures':records},ensure_ascii=False,indent=2),encoding='utf-8')
    return records
if __name__=='__main__':
    records=generate()
    for file in ['web/catalog/datasets.json','web/catalog/graph_gallery.json']:
        path=ROOT/file;data=json.loads(path.read_text(encoding='utf-8'))
        for item in data:
            record=next((r for r in records if item.get('path')==r['original']),None)
            if record:
                item['original_path']=item['path'];item['path']=record['corrected'];item['correction']='60-4: A=파랑 막대, B=주황 막대. 회색 0 기준선은 범례 제외. 원본 별도 보존.'
                if file.endswith('datasets.json'):
                    item['legend']='A 고정=파랑 막대 · B 월별 재학습=주황 막대 · 회색=0 기준선';item['note']+=' 범례 정정본(60-4), 저장 지표·원본 보존.'
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Generated exactly five corrected figures and updated existing registered IDs.')
