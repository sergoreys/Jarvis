@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Python environment missing. Run INSTALL.bat first.
 exit /b 1
)
".venv\Scripts\python.exe" stability_check.py %*
set "RC=%ERRORLEVEL%"
echo Report: %CD%\STABILITY_REPORT.json
pause
exit /b %RC%
