@echo off
python -m pip install "piper-tts>=1.3,<2"
if errorlevel 1 exit /b 1
where piper
pause
