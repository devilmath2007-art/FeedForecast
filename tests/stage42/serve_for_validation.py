"""검증 전용 Uvicorn 실행기. 제어 파일로 정상 종료하며 HTTP 종료 API는 없다."""
import asyncio,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

async def main():
    import uvicorn
    from api.main import app
    from feedforecast import _legacy
    from unittest.mock import patch
    # 실제 HTTP 검증 중에도 학습/저장 함수가 호출되면 즉시 실패하도록 보호한다.
    e=_legacy.operational()
    stop=Path(sys.argv[2]);server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=int(sys.argv[1]),workers=1,log_level='info'))
    with patch.object(e.RandomForestClassifier,'fit',side_effect=AssertionError('HTTP fit forbidden')),patch.object(e.RandomForestRegressor,'fit',side_effect=AssertionError('HTTP fit forbidden')),patch.object(e,'train',side_effect=AssertionError('HTTP train forbidden')):
        task=asyncio.create_task(server.serve())
        while not task.done():
            if stop.exists():server.should_exit=True
            await asyncio.sleep(.1)
        await task

if __name__=='__main__':asyncio.run(main())
