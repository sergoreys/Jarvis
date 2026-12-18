@echo off
setlocal
cd /d "%~dp0"
set "VOICE="
if /i "%~1"=="--with-voice" set "VOICE=-WithVoice"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_progress.ps1" -ExeOnly -Mode Fast %VOICE%
set "RC=%ERRORLEVEL%"
echo.
echo Exit code: %RC%
echo Build logs: "%~dp0build_*.log"
pause
exit /b %RC%
