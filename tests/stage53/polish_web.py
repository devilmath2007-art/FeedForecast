from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
p=R/'web/static/js/execution.js';s=p.read_text(encoding='utf-8')
s=s.replace("await this.history();const id=localStorage", "for(const host of document.querySelectorAll('#run-panel p:not([id]),#forecast-screen p:not([id])'))this.glossary.annotate(host,host.textContent);await this.history();const id=localStorage")
s=s.replace("$('execution-state').textContent=`${d.state}","$('analysis-state').textContent='신규 분석 '+({QUEUED:'대기',RUNNING:'실행 중',COMPLETED:'완료',FAILED:'실패'}[d.state]||d.state);$('execution-state').textContent=`${d.state}")
s=s.replace("`${r.state} · ${r.run_id}","`${r.state} · ${r.run_id}")
# 실행 패널에서도 새 전문 용어의 하단 설명을 공통 모듈로 표시한다.
s=s.replace("menu(id){this.current=id;","menu(id){this.current=id;")
p.write_text(s,encoding='utf-8')
p=R/'web/static/js/app.js';s=p.read_text(encoding='utf-8');s=s.replace("mode(true);execution.menu(currentMenu);","mode(true);execution.menu(currentMenu);glossary.screen(['run-id','data-fingerprint','partial-scope','automatic-training','forecast-horizon','base-date','forecast','elapsed-time']);")
s=s.replace("menu.ready?'용어와 정의 확인':'분석 화면 준비 중'","menu.ready?(id==='M20'?'용어와 정의 확인':'저장 결과 조회'):'분석 화면 준비 중'")
p.write_text(s,encoding='utf-8')
p=R/'web/static/js/components/table.js';s=p.read_text(encoding='utf-8');at=s.index('export class DataTable')
s=s[:at]+"Object.assign(LABELS,{horizon_day:'예측 순서 (일)',order_probability:'주문 발생 확률',predicted_order_occurs:'주문 발생 판단',conditional_quantity_kg:'주문 시 조건부 예상 수량 (kg)',mean_order_interval_days:'평균 주문 간격 (일)',recent_5_mean_order_kg:'최근5회 평균 주문량 (kg)',recent_7_mean_consumption_kg:'최근7일 평균 소비량 (kg)',recent_30_mean_consumption_kg:'최근30일 평균 소비량 (kg)',model_training_to:'모델 학습 종료일',model_version:'모델 버전',last_order_date:'마지막 주문일',is_confirmed_order:'확정 주문 여부',status:'검증 상태'});\n"+s[at:]
s=s.replace("predicted_weekly_kg:'forecast'","order_probability:'order-probability',conditional_quantity_kg:'conditional-quantity',predicted_order_occurs:'TWO_STAGE_RF_HARD',horizon_day:'forecast-horizon',mean_order_interval_days:'cycle',recent_5_mean_order_kg:'order-quantity',recent_7_mean_consumption_kg:'consumption',recent_30_mean_consumption_kg:'consumption',model_training_to:'base-date',predicted_weekly_kg:'forecast'")
p.write_text(s,encoding='utf-8')
p=R/'web/glossary/terms_ko.json';d=json.loads(p.read_text(encoding='utf-8'))
for id,en,ko,definition,formula,usage,limit in [('order-probability','Order Probability','주문 발생 확률','저장된 분류기가 추정한 주문 발생 확률입니다.','0≤p≤1; HARD 판단은 기존0.5 기준','농가·상품·날짜별 예측 상세에서 표시','모의 자료로 학습한 값이며 실제 발생 보장은 아닙니다.'),('conditional-quantity','Conditional Quantity','조건부 주문량','주문이 발생한다는 조건에서 회귀기가 예측한 수량입니다.','HARD 예상량 = 조건부 주문량 × I(p≥0.5)','기존 운영 모델 계산을 변경하지 않고 조회','확정 주문량이나 실제 거래가 아닙니다.'),('elapsed-time','Elapsed Time','실제 경과 시간','서버에서 단조 시계로 측정한 실행 경과 시간입니다.','perf_counter 종료−시작','대기·입력 확인·분석·저장 시간을 포함해 실행 이력에 기록','브라우저 통신 왕복 시간과는 다릅니다.')]:
    if any(x['term_id']==id for x in d):continue
    d.append(dict(term_id=id,english=en,korean=ko,word_meanings={'order-probability':'Order=주문, Probability=확률','conditional-quantity':'Conditional=조건부, Quantity=수량','elapsed-time':'Elapsed=경과한, Time=시간'}[id],definition=definition,formula=formula,example='실제 값은 선택 실행의 상세 표·실행 이력에서 확인합니다.',project_usage=usage,interpretation=usage,limitations=limit,source='기존 TWO_STAGE_RF_HARD 운영 모델 및 feedforecast/web_jobs.py',aliases=[]))
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
