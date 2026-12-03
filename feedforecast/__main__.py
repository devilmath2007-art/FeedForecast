"""IntelliJ/콘솔 진입점. 기본 반환만 하며 --save에서만 새 파일을 쓴다."""
import argparse,json
from . import AnalysisService,Settings
from .data_loader import load_csv,load_saved_forecast

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['model-info','forecast','inventory','full']);p.add_argument('--reuse-forecast',action='store_true');p.add_argument('--save',action='store_true');args=p.parse_args();settings=Settings();service=AnalysisService(settings)
    if args.command=='model-info':result=service.get_model_info()
    else:
        bundle=load_csv(settings);forecast=load_saved_forecast(bundle,settings) if args.reuse_forecast else None
        result=service.forecast_demand(bundle) if args.command=='forecast' else service.project_inventory(bundle,forecast=forecast) if args.command=='inventory' else service.run_full_analysis(bundle,forecast=forecast)
    summary={k:v for k,v in result.to_dict().items() if k!='data'}
    if args.save:
        from .outputs import export_result
        summary['saved_directory']=str(export_result(result,settings))
    print(json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2));return 0 if result.succeeded else 2

if __name__=='__main__':raise SystemExit(main())
