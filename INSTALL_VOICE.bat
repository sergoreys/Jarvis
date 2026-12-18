@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install vosk sounddevice pyttsx3
if errorlevel 1 goto fail
".venv\Scripts\python.exe" install_voice.py
if errorlevel 1 goto fail
if not "%~1"=="/quiet" pause
exit /b 0
:fail
echo Voice setup failed. Check internet and Python installation.
if not "%~1"=="/quiet" pause
exit /b 1
