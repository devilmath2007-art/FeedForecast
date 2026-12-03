# 학습 안내: 월별 고정모델과 재학습모델의 안정성 연구 단계를 명령별로 연결한다.
# 학습 관점: 워크포워드 / 월별 재학습 효과 / 시점 규칙·블록구간.
"""40-4 실행: train / predict / analyze / all. 기존 파일 변경·운영 교체 없음."""
import argparse,json,time
from pathlib import Path
import pandas as pd
import model_stability_core_40_4 as c

# argparse의 train/predict/analyze/all에 따라 핵심 모듈의 학습·추론·통계·보고를 연결하며 실행시간과 산출물을 확인한다.
def main():
    started=time.monotonic();parser=argparse.ArgumentParser();parser.add_argument('command',choices=['train','predict','analyze','all'],default='all',nargs='?');args=parser.parse_args();c.preserved()
    # train/all을 실행하면 월별 연구 학습이 발생한다. 운영 모델 자동 교체가 아니며 이번 주석 검증에서는 명령을 실행하지 않는다.
    if args.command in ['train','all']:c.train_months()
    if args.command in ['predict','all']:c.batch_predict()
    # 분석은 저장된 예측 표의 지표·분포·부트스트랩을 계산한다. 학습과 통계 후처리는 서로 다른 단계다.
    if args.command in ['analyze','all']:
        import model_stability_stats_40_4 as stats
        import model_stability_reporting_40_4 as reports
        product=c.read('model_stability_predictions_40_4.csv',parse_dates=['origin_date','forecast_date']);farm=c.read('model_stability_farm_predictions_40_4.csv',parse_dates=['origin_date','forecast_date'])
        stats.metrics_tables(product);stats.class_and_quantity(farm);stats.distributions_and_examples(product);stats.bootstrap(product);stats.validate(product,farm)
        registry=c.read('monthly_model_registry_40_4.csv');times=c.read('prediction_execution_times_40_4.csv');timingrows=[dict(task='new_monthly_training',month=r.month,seconds=r.training_seconds,models=r.model_count) for r in registry.itertuples()]+times.to_dict('records')
        boot=json.loads((c.OUT/'bootstrap_execution_40_4.json').read_text(encoding='utf-8'));timingrows.append(dict(task='block_bootstrap',month='ALL',seconds=boot['seconds']));c.save(pd.DataFrame(timingrows),'model_stability_execution_times_40_4.csv')
        learned_bytes=sum(p.stat().st_size for p in c.MODELS.rglob('*.joblib'));prior_prediction=float(times.loc[times.task=='all_batch_prediction_validation_and_saving','seconds'].iloc[0]);new_training=float(registry.training_seconds.sum());analysis_seconds=time.monotonic()-started
        runtime=dict(total_seconds=round(new_training+prior_prediction+analysis_seconds,3) if args.command=='analyze' else round(analysis_seconds,3),definition='학습·배치 검증·통계 단계 실제 측정 합계(분리 실행 시 합산); 코드 작성 대기 시간과 마지막 보고/그림 저장 제외',training_seconds=new_training,batch_prediction_validation_seconds=prior_prediction,analysis_seconds=analysis_seconds,new_model_bytes=learned_bytes,new_models=int(registry.new_models.sum()),fixed_model_retraining=0);c.write('analysis_runtime_40_4.json',runtime)
        paths=reports.figures(product);summary=reports.report(product,paths)
        # 전체 그래프/텍스트 존재와 저장 후 인코딩/무결성 확인.
        from PIL import Image
        for p in paths:
            # 이미지 무결성과 텍스트 대체문자를 검사한다. 파일이 열리는지와 모델의 통계적 우수성은 다른 검증이다.
            with Image.open(p) as im:im.verify()
        for p in c.OUT.iterdir():
            if p.suffix in ['.csv','.json','.md']:c.check('\ufffd' not in p.read_text(encoding='utf-8-sig'),'텍스트 대체문자 '+p.name)
        c.check(len(paths)==17,'그래프17개')
        runtime['report_graph_file_validation_seconds']=round(time.monotonic()-started-analysis_seconds,3);runtime['total_seconds_including_reporting']=round(runtime['total_seconds']+runtime['report_graph_file_validation_seconds'],3);c.write('analysis_runtime_40_4.json',runtime)
        for name in ['model_stability_report_40_4.md','model_stability_brief_40_4.md']:
            with (c.OUT/name).open('a',encoding='utf-8') as stream:stream.write(f"\n학습·배치추론/누출검증·통계·보고/17개그래프·파일검증의 측정 시간 합계: {runtime['total_seconds_including_reporting']:.3f}초. 분리 실행한 실측 구간을 합산한 값이며 코드 작성·대기시간은 제외했다.\n")
        files=reports.manifest();print(json.dumps(dict(status='PASS',**summary,graphs=len(paths),files=files,runtime=runtime),ensure_ascii=False),flush=True)
    c.preserved()

if __name__=='__main__':main()
