@echo off
setlocal
cd /d "%~dp0"
set "VOICE="
if /i "%~1"=="--with-voice" set "VOICE=-WithVoice"
echo [1] Fast build
 echo [2] Smart build
 echo [3] Full build
 echo [4] Diagnostics
 echo [5] Clear build cache
 echo [0] Exit
 choice /c 123450 /n /m "Select mode: "
 if errorlevel 6 exit /b 0
 if errorlevel 5 (set "MODE=ClearCache") else if errorlevel 4 (set "MODE=Diagnostic") else if errorlevel 3 (set "MODE=Full") else if errorlevel 2 (set "MODE=Smart") else (set "MODE=Fast")
 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_progress.ps1" %VOICE% -Mode %MODE%
set "RC=%ERRORLEVEL%"
echo.
echo Exit code: %RC%
echo Build logs: "%~dp0build_*.log"
pause
exit /b %RC%
