@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_progress.ps1" -Mode Smart -NeuralVoice
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" echo Installer: "%~dp0release\JARVIS_AI_Studio_Setup.exe"
if not "%RC%"=="0" echo Build failed. See build_*.log and setup.log.
if /i not "%~1"=="--no-pause" pause
exit /b %RC%
