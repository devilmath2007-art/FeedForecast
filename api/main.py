"""FastAPI 애플리케이션. 서버는 Uvicorn이 실행하며 import에서는 계산하지 않는다."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .config import NAME,VERSION
from .dependencies import Resources
from .error_handlers import install
from .routes import router

def create_app(settings=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.resources=Resources(settings)
        try:yield
        finally:
            if hasattr(app.state,'web_jobs'):app.state.web_jobs.close()
            app.state.resources.close()
    application=FastAPI(title=NAME,version=VERSION,lifespan=lifespan,description='로컬 내부 분석 서비스. V4 모의 데이터와 기존 AnalysisService를 재사용합니다. 단위 kg. 기준일은 최신 완료일이며 학습 종료일보다 뒤입니다. 부분 발주량은 확정 발주가 아닙니다. 사업자 필터는 권한 검증이 아니며 자동 학습·거래 생성·파일 저장을 하지 않습니다.')
    install(application);application.include_router(router)
    from .web_routes import install_web
    install_web(application,settings)
    return application

app=create_app()
