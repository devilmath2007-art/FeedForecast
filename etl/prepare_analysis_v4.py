# 학습 안내: 초기 분석 소스를 V4 전용 경로·상품 선택·그림 저장 방식으로 복사한 역사적 준비 도구다.
# 학습 관점: 문자열 기반 코드 변환 / 배치 추론 / 연구 파일 보존.
"""기존 04~15 분석을 V4 경로로 복사하고 필요한 하드코딩만 조정한다."""
from pathlib import Path
import re,json
from v4_common import ROOT,PROC

# 입력 매개변수 없이 기존 analysis 파일을 읽어 analysis_v4에 작성한다. 현재 연구 소스를 덮어쓸 수 있으므로 이번 작업에서 호출하지 않는다.
def prepare():
    dest=ROOT/'analysis_v4';dest.mkdir(exist_ok=True);changes=[]
    for path in sorted((ROOT/'analysis').glob('*.py')):
        number=int(path.name.split('_')[0])
        if number<4:continue
        # 텍스트 치환으로 자료 경로와 출력 이름을 바꾼다. 함수 AST를 이해하는 변환이 아니어서 기존 원문의 정확한 패턴에 의존한다.
        code=path.read_text(encoding='utf-8-sig').replace('oracle_v3','oracle_v4').replace('"processed"','"processed_v4"').replace('_v3.csv','_v4.csv')
        code=code.replace('plt.show()',f"\n# 자동 실행에서 창을 열지 않고 모든 그래프를 파일로 저장한다.\n_graph_dir=BASE_DIR/'data'/'processed_v4'/'figures'\n_graph_dir.mkdir(parents=True,exist_ok=True)\nfor _n in plt.get_fignums():\n    plt.figure(_n).savefig(_graph_dir/f'{path.stem}_{{_n:02d}}.png',dpi=120,bbox_inches='tight')\nplt.close('all')")
        if number==11:
            code=code.replace('.reindex([1, 2, 3], fill_value=0)', '.reindex(range(1, int(farm_day["product_count"].max())+1), fill_value=0)')
            code=code.replace('["1종", "2종", "3종"]','[f"{n}종" for n in simultaneous.index]')
        if number==12:
            code=code.replace('PRODUCT_ID = 2','PRODUCT_CODE = "P002-G"')
            code=code.replace('# 선택한 사업자와 상품의 데이터 추출', 'PRODUCT_ID=int(products.loc[(products.business_id==BUSINESS_ID)&(products.product_code==PRODUCT_CODE),"product_id"].iloc[0])\n\n# 선택한 사업자와 상품의 데이터 추출')
        if number==13:
            code=code.replace('len(group_days) != 9','len(group_days) != len(pd.read_csv(BASE_DIR / "data" / "oracle_v4" / "products.csv"))')
        # 사업자와 상품 코드를 이용해 대표 상품 ID를 찾도록 복사본에 코드를 삽입한다. 성장 단계 상품 분할 뒤 숫자 ID의 의미가 달라진 점을 반영한다.
        if number in [14,15]:
            m=re.search(r'products = pd.read_csv\([\s\S]*?\n\)',code);assert m
            code=code[:m.end()]+'\nSAMPLE_PRODUCT_ID=int(products.loc[(products.business_id==1)&(products.product_code=="P002-G"),"product_id"].iloc[0])\n'+code[m.end():]
            code=code.replace('(result["product_id"] == 2)','(result["product_id"] == SAMPLE_PRODUCT_ID)').replace('(ma_results["product_id"] == 2)','(ma_results["product_id"] == SAMPLE_PRODUCT_ID)')
            code=code.replace('사업자 1 배합사료','사업자 1 육성기용 배합사료')
        # RF 복사본은 모델 설정을 유지하면서 평가 기준일별 과거 특징을 모아 예측 호출을 일괄 처리한다. 계산 효율화와 학습 규모 축소는 다르다.
        if number==15:
            code=code.replace('expected_rows = 9 * 360 * HORIZON','expected_rows = len(products) * (test["date"].nunique()-HORIZON+1) * HORIZON')
            code=code.replace('importance_records = []','importance_records = []\nmodel_records=[]')
            code=code.replace('model.fit(X_train, y_train)', '''model.fit(X_train, y_train)
    model_records.append(dict(business_id=business_id,product_id=product_id,training_rows=len(X_train),n_estimators=100,max_depth=12,min_samples_leaf=5,random_state=42,n_jobs=-1,features="|".join(FEATURES)))''')
            anchor='    for i in range(len(test_group) - HORIZON + 1):'
            batch='''    # 각 기준일까지 관측한 실제값만 포함하여 동일한 특징을 일괄 계산한다.
    # 모델/평가 정의는 동일하며 predict 호출의 스레드 반복 비용만 줄인다.
    all_eval=[]
    for eval_i in range(len(test_group)-HORIZON+1):
        observed=train_values.tolist()+actual_values[:eval_i].tolist()
        for eval_h in range(HORIZON):
            all_eval.append(make_features(observed,test_dates[eval_i+eval_h],eval_h+1))
    all_predictions=model.predict(pd.DataFrame(all_eval,columns=FEATURES))
'''
            # 예상 삽입 지점이 하나인지 검증하여 다른 위치에 조용히 코드를 붙이는 것을 막는다. 생성 문자열 내부 주석도 기존 문자열이므로 이번에는 변경하지 않는다.
            assert code.count(anchor)==1;code=code.replace(anchor,batch+'\n'+anchor)
            code=code.replace('predictions = model.predict(X_future)','predictions = all_predictions[i*HORIZON:(i+1)*HORIZON]')
            code+='\npd.DataFrame(model_records).to_csv(DATA_DIR/"rf_model_specs_v4.csv",index=False,encoding="utf-8-sig")\n'
        code='# V4 전용 사본: 원본 analysis 파일은 수정하지 않음.\n'+code
        (dest/path.name).write_text(code,encoding='utf-8');changes.append(dict(file=path.name,action='V4 전용 복사/경로 변경/그림 저장/상품수·선택 동적화',source=str(path.relative_to(ROOT))))
    PROC.mkdir(parents=True,exist_ok=True)
    (PROC/'analysis_reuse_v4.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':prepare()
