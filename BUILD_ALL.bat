@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
 title JARVIS AI Studio - Build Center
if /i "%~1"=="windows" goto cli_windows
if /i "%~1"=="android" goto cli_android
if /i "%~1"=="both" goto cli_both
if not "%~1"=="" exit /b 2
:menu
cls
echo =============================================
echo JARVIS AI Studio - Центр сборки
echo =============================================
echo [1] Создать Windows EXE
echo [2] Создать Android APK
echo [3] Создать EXE и APK
echo [4] Открыть папку готовых сборок
echo [0] Выход
echo.
choice /c 12340 /n /m "Выберите действие: "
if errorlevel 255 exit /b 1
if errorlevel 5 exit /b 0
if errorlevel 4 goto folder
if errorlevel 3 goto menu_both
if errorlevel 2 goto menu_android
if errorlevel 1 goto menu_windows
exit /b 1
:folder
if not exist release mkdir release
if exist release start "" explorer.exe "%~dp0release"
goto menu
:menu_windows
call :windows
goto result
:menu_android
call :android
goto result
:menu_both
call :both
goto result
:result
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (echo Сборка завершена.) else (echo Ошибка сборки. Код: %RC%)
echo Папка результатов: "%~dp0release"
pause
goto menu
:cli_windows
call :windows
exit /b %ERRORLEVEL%
:cli_android
call :android
exit /b %ERRORLEVEL%
:cli_both
call :both
exit /b %ERRORLEVEL%
:windows
call BUILD_WINDOWS.bat --no-pause
if errorlevel 1 exit /b 1
if not exist "release\JARVIS_AI_Studio_Setup.exe" exit /b 1
exit /b 0
:android
call BUILD_ANDROID.bat
if errorlevel 1 exit /b 1
if not exist "release\JARVIS_AI_Studio_Android.apk" exit /b 1
echo APK: "%~dp0release\JARVIS_AI_Studio_Android.apk"
exit /b 0
:both
call :windows
set "WIN_RC=%ERRORLEVEL%"
call :android
set "APK_RC=%ERRORLEVEL%"
echo Windows exit code: %WIN_RC%
echo Android exit code: %APK_RC%
if not "%WIN_RC%"=="0" exit /b 1
if not "%APK_RC%"=="0" exit /b 1
exit /b 0
