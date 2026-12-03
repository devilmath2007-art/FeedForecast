"""40단계 독립 실행과 순차 검증. 모든 결과는 신규 실행 경로에 저장한다."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import argparse,json,time
import numpy as np
import pandas as pd
import inventory_analysis_v4 as a

def read_context(args):
    f,pf,ff,m,meta,provenance=a.read_inputs(args.input_dir,args.forecast_run,args.coverage)
    return a.context(f,pf,ff,m,meta),provenance

def check_projection(ctx,d):
    a.require(len(d)==len(ctx['products'])*len(ctx['days']),'OUTPUT_SCOPE_INVALID','상품×날짜 누락')
    a.require(not d.duplicated(['product_id','analysis_date']).any(),'DUPLICATE_OUTPUT','상품 날짜 중복')
    a.require(np.isfinite(d[['physical_stock_kg','net_stock_kg','carry_unmet_kg','planned_demand_kg','incoming_kg']]).all().all(),'NONFINITE_OUTPUT','NaN/inf 재고')
    a.require(d.physical_stock_kg.ge(-1e-7).all() and d.carry_unmet_kg.ge(-1e-7).all(),'PHYSICAL_STOCK_INVALID','물리 재고 음수')
    a.require(np.allclose(d.net_stock_kg,d.previous_net_kg+d.incoming_kg-d.planned_demand_kg-d.expired_remaining_kg,rtol=0,atol=1e-6),'STOCK_EQUATION_INVALID','순재고 수지')
    a.require(np.allclose(d.physical_stock_kg,d.previous_physical_kg+d.incoming_kg-d.fulfilled_kg-d.expired_remaining_kg,rtol=0,atol=1e-6),'STOCK_EQUATION_INVALID','물리 재고 수지')

def save_state(folder,state):
    mapping={'lots':'inventory_lot_balance_v4.csv','available':'inventory_available_stock_v4.csv','pending':'inventory_expected_receipts_v4.csv','backlog':'inventory_pending_shipments_v4.csv','lag':'order_delivery_lead_analysis_v4.csv','shipment_stats':'shipment_history_analysis_v4.csv'}
    for key,name in mapping.items():a.save(state[key],folder/name)

def stage1(args):
    started=time.monotonic();ctx,provenance=read_context(args)
    from inventory_stage40_tests import run_tests
    checks=run_tests()
    state=a.current_and_pending(ctx);projection,expiry,_=a.project(ctx,state);check_projection(ctx,projection)
    a.require(np.allclose(state['available'].book_stock_kg,state['available'].available_stock_kg+state['available'].unavailable_stock_kg),'AVAILABLE_STOCK_INVALID','장부=가용+사용불가 불일치')
    version=ctx['model']['version'];base=str(ctx['base'].date());run_id=datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m%dT%H%M%S')+'_'+__import__('uuid').uuid4().hex[:8]
    folder=a.OUT/'runs'/version/base/run_id;folder.mkdir(parents=True,exist_ok=False)
    save_state(folder,state);a.save(projection,folder/'inventory_daily_projection_v4.csv');a.save(expiry,folder/'inventory_expiry_allocation_v4.csv')
    summary=projection.groupby(['business_id','product_id','product_name']).agg(planned_demand_kg=('planned_demand_kg','sum'),scheduled_receipts_kg=('scheduled_receipt_kg','sum'),expiry_loss_kg=('expired_remaining_kg','sum'),min_net_stock_kg=('net_stock_kg','min'),ending_net_stock_kg=('net_stock_kg','last'),unmet_at_due_kg=('new_unmet_kg','sum')).reset_index();a.save(summary,folder/'inventory_projection_summary_v4.csv')
    a.save(pd.DataFrame(checks),folder/'independent_unit_validation_v4.csv')
    execution=dict(status='40-1_PASS',run_id=run_id,folder=str(folder),model_version=version,forecast_base_date=base,forecast_from=str(ctx['days'][0].date()),forecast_to=str(ctx['days'][-1].date()),forecast_order_kg=float(ctx['pf'].predicted_kg.sum()),book_stock_kg=float(state['available'].book_stock_kg.sum()),available_stock_kg=float(state['available'].available_stock_kg.sum()),unavailable_stock_kg=float(state['available'].unavailable_stock_kg.sum()),scheduled_receipts_kg=float(projection.scheduled_receipt_kg.sum()),overdue_receipts_kg=float(state['pending'].loc[state['pending'].overdue,'remaining_kg'].sum()),pending_orders_kg=float(state['backlog'].remaining_kg.sum()),stage1_seconds=round(time.monotonic()-started,3),independent_tests=len(checks),provenance=provenance,policy=json.loads((a.OUT/'analysis_policy_before_v4.json').read_text(encoding='utf-8')))
    a.json_write(folder/'execution_v4.json',execution);a.json_write(a.OUT/'latest_run_v4.json',execution);a.preserved();return execution

def prior(args,statuses):
    execution=json.loads((a.OUT/'latest_run_v4.json').read_text(encoding='utf-8'));a.require(execution['status'] in statuses,'PREVIOUS_STAGE_NOT_VALIDATED','선행 단계 검증 미완료')
    ctx,proof=read_context(args);a.require(execution['provenance']==proof and execution['forecast_base_date']==str(ctx['base'].date()),'INPUT_CHANGED','선행 단계 이후 입력 변경. stage1부터 새 실행 필요')
    return ctx,a.current_and_pending(ctx),Path(execution['folder']),execution

def stage2(args):
    started=time.monotonic();ctx,state,folder,execution=prior(args,['40-1_PASS'])
    all_frames=[];expiry=[];outside=[]
    for scenario in a.SCENARIOS:
        d,ex,shifted=a.project(ctx,state,scenario);check_projection(ctx,d);all_frames.append(d);ex['scenario']=scenario;expiry.append(ex)
        if len(shifted):outside.append(shifted)
    all_data=pd.concat(all_frames,ignore_index=True);risks=a.risk(ctx,state,all_data)
    a.save(all_data,folder/'inventory_all_scenario_projection_v4.csv');a.save(risks,folder/'inventory_risk_by_product_v4.csv')
    business=risks.groupby(['scenario','business_id']).agg(shortage_products=('inventory_risk',lambda s:int(s.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda s:int(s.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum'),min_net_sum_of_product_min_kg=('min_net_stock_kg','sum')).reset_index()
    a.save(business,folder/'inventory_risk_by_business_v4.csv')
    compare=risks.groupby('scenario').agg(shortage_products=('inventory_risk',lambda s:int(s.eq('부족').sum())),safety_breach_products=('first_safety_breach',lambda s:int(s.notna().sum())),first_shortage_date=('first_shortage_date','min'),unmet_at_due_kg=('unmet_at_due_kg','sum'),ending_backlog_kg=('ending_backlog_kg','sum'),expiry_loss_kg=('expiry_loss_kg','sum')).reset_index();a.save(compare,folder/'inventory_scenario_comparison_v4.csv')
    a.save(state['lots'].loc[state['lots'].expiring_stock_kg.gt(0)|state['lots'].expired_stock_kg.gt(0)],folder/'inventory_expiry_risk_v4.csv')
    for group in ['feed_type','feeding_stage']:
        a.save(risks.groupby(['scenario',group]).agg(products=('product_id','size'),shortage_products=('inventory_risk',lambda s:int(s.eq('부족').sum())),unmet_at_due_kg=('unmet_at_due_kg','sum')).reset_index(),folder/('inventory_risk_by_'+group+'_v4.csv'))
    if outside:
        shifted=pd.concat(outside,ignore_index=True);shifted['outside_horizon']=shifted.analysis_date>ctx['days'][-1];a.save(shifted,folder/'forecast_shipping_date_conversion_v4.csv')
        a.require(abs(shifted.predicted_kg.sum()-ctx['ff'].predicted_kg.sum())<1e-6,'SHIFT_MASS_INVALID','출고일 이동 수량 손실')
    execution.update(status='40-2_PASS',stage2_seconds=round(time.monotonic()-started,3),base_shortage_products=int(compare.loc[compare.scenario=='BASE','shortage_products'].iloc[0]),base_safety_breach_products=int(compare.loc[compare.scenario=='BASE','safety_breach_products'].iloc[0]))
    a.json_write(folder/'execution_v4.json',execution);a.json_write(a.OUT/'latest_run_v4.json',execution);a.preserved();return execution

def stage3(args):
    started=time.monotonic();ctx,state,folder,execution=prior(args,['40-2_PASS']);data=pd.read_csv(folder/'inventory_all_scenario_projection_v4.csv',parse_dates=['analysis_date']);risks=a.risk(ctx,state,data)
    rec,candidates,effect,check=a.recommend(ctx,state,data,risks)
    a.require(rec.recommended_7d_kg.ge(0).all() and rec.final_recommended_qty_kg.isna().all(),'RECOMMENDATION_INVALID','미확정 정책으로 최종 발주량 확정 금지')
    for scenario,g in effect.groupby('scenario'):check_projection(ctx,g)
    a.save(rec,folder/'purchase_recommendation_v4.csv');a.save(candidates,folder/'purchase_supplier_candidates_v4.csv');a.save(effect,folder/'purchase_recommendation_projection_v4.csv');a.save(check,folder/'purchase_recommendation_effect_v4.csv')
    execution.update(status='40-3_PASS',stage3_seconds=round(time.monotonic()-started,3),base_order_review_products=int(rec.loc[rec.scenario=='BASE','pure_required_7d_kg'].gt(1e-8).sum()),base_recommended_7d_kg=float(rec.loc[rec.scenario=='BASE','recommended_7d_kg'].sum()),final_order_quantity_status='PARTIAL_ONLY_UNAPPROVED_REVIEW_AND_ORDER_UNITS',protected_files=a.preserved(),actual_order_created=False,model_training_performed=False,actual_oracle_access=False)
    a.json_write(folder/'execution_v4.json',execution);a.json_write(a.OUT/'latest_run_v4.json',execution)
    from inventory_stage40_reporting import publish
    publish(ctx,state,folder,execution)
    return execution

def main(stage,argv=None):
    pipeline_started=time.monotonic()
    parser=argparse.ArgumentParser();parser.add_argument('--all',action='store_true');parser.add_argument('--input-dir',type=Path);parser.add_argument('--forecast-run',type=Path);parser.add_argument('--coverage',type=Path)
    args=parser.parse_args(argv);a.preserved()
    try:
        if args.all:
            results=[]
            for fn in [stage1,stage2,stage3]:
                result=fn(args);results.append({k:v for k,v in result.items() if k not in ['policy','provenance']});print(json.dumps(results[-1],ensure_ascii=False),flush=True)
        else:result={1:stage1,2:stage2,3:stage3}[stage](args);print(json.dumps({k:v for k,v in result.items() if k not in ['policy','provenance']},ensure_ascii=False),flush=True)
        a.preserved()
        elapsed=round(time.monotonic()-pipeline_started,3);result['pipeline_execution_seconds']=elapsed
        folder=Path(result['folder']);a.json_write(folder/'execution_v4.json',result);a.json_write(a.OUT/'latest_run_v4.json',result)
        if args.all or stage==3:
            import shutil
            shutil.copyfile(folder/'execution_v4.json',a.OUT/'execution_v4.json')
            for name in ['inventory_stage_40_report_v4.md','inventory_stage_40_brief_v4.md']:
                p=folder/name
                with p.open('a',encoding='utf-8') as stream:stream.write(f'\n전체 통합 CLI 실행: {elapsed:.3f}초 (데이터 읽기·계산·독립시험·단계검증·그림/보고 저장·기존파일 보존 확인 포함, 코드 작성 및 별도 사후검증 제외).\n')
                shutil.copyfile(p,a.OUT/name)
            from inventory_stage40_reporting import manifest
            manifest()
        print(json.dumps(dict(status='COMPLETE',pipeline_execution_seconds=elapsed,folder=str(folder)),ensure_ascii=False),flush=True)
        return 0
    except a.demand.ForecastError as exc:print(json.dumps(exc.result(),ensure_ascii=False),flush=True);return 2
