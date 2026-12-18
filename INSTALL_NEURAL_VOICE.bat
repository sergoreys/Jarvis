@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run the normal project setup first.
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements_neural_voice.txt sounddevice vosk pyttsx3 "piper-tts>=1.3,<2"
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip check
exit /b %errorlevel%
