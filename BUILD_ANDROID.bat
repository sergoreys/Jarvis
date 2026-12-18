@echo off
setlocal
cd /d "%~dp0"
where gradle >nul 2>&1 || (echo Install Gradle 8.9 and JDK 17 first. & exit /b 1)
if not defined ANDROID_HOME if not defined ANDROID_SDK_ROOT (echo Set ANDROID_HOME to Android SDK with platform 35. & exit /b 1)
call gradle -p android :app:assembleDebug
if errorlevel 1 exit /b 1
if not exist release mkdir release
copy /y android\app\build\outputs\apk\debug\app-debug.apk release\JARVIS_AI_Studio_Android.apk
exit /b %errorlevel%
