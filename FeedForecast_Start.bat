@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0launcher\FeedForecast.ps1" -Action Start
set "FF_EXIT=%ERRORLEVEL%"
if not "%FF_EXIT%"=="0" if not "%FEEDFORECAST_NO_PAUSE%"=="1" pause
exit /b %FF_EXIT%
