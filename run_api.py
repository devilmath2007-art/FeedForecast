"""IntelliJ에서 직접 실행할 로컬 Uvicorn 진입점. import는 서버를 시작하지 않는다."""
def main():
    import uvicorn
    from api.config import HOST,PORT
    print(f'FeedForecast API: http://{HOST}:{PORT}\nSwagger UI: http://{HOST}:{PORT}/docs\n종료: Ctrl+C')
    uvicorn.run('api.main:app',host=HOST,port=PORT,reload=False,workers=1)

if __name__=='__main__':main()
