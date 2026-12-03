"""39단계 실행 진입점: train/predict/validate 분리. 40단계/Oracle 연결/API 없음."""
from pathlib import Path
import argparse,json,sys
import operational_forecast_v4 as engine


def main(argv=None):
    parser=argparse.ArgumentParser(description='TWO_STAGE_RF_HARD 운영 학습/읽기 전용 예측')
    parser.add_argument('command',choices=['train','predict','validate'])
    parser.add_argument('--input-dir',type=Path,default=engine.ROOT/'data/oracle_v4')
    parser.add_argument('--coverage',type=Path)
    parser.add_argument('--model-root',type=Path,default=engine.MODEL_ROOT)
    parser.add_argument('--model-version')
    parser.add_argument('--resume-version')
    parser.add_argument('--as-of')
    parser.add_argument('--horizon',type=int,default=engine.H)
    args=parser.parse_args(argv)
    engine.snapshot()
    try:
        if args.command=='validate':
            from test_operational_forecast_v4 import run_validation
            result=run_validation(args.model_version,args.model_root)
        else:
            frames,metadata=engine.read_csv_input(args.input_dir,args.coverage)
            if args.command=='train':
                m=engine.train(frames,metadata,args.model_root,args.resume_version)
                result=dict(status='PASS',version=m['version'],model_count=m['model_count'],training_from=m['training_from'],training_to=m['training_to'],training_origins=m['training_origins'],elapsed_seconds=m['elapsed_seconds'],model_directory=str(args.model_root/m['version']))
                engine.atomic_json(engine.DATA/'future_training_summary_v4.json',result)
            else:
                prediction=engine.predict(frames,metadata,args.model_version,args.model_root,args.as_of,args.horizon)
                from future_forecast_reporting_v4 import publish_forecast
                result=publish_forecast(prediction,args.model_root)
        engine.verify_preserved()
        # 조합별 완료 진단은 결과 JSON에 보존하고 콘솔에는 실행 요약만 출력한다.
        console={k:v for k,v in result.items() if k!='input_completion_selection'}
        print(json.dumps(console,ensure_ascii=False),flush=True);return 0
    except engine.ForecastError as error:
        print(json.dumps(error.result(),ensure_ascii=False),flush=True);return 2

if __name__=='__main__':sys.exit(main())
