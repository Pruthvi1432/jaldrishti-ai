@echo off
setlocal
cd /d "%~dp0"

echo ==============================================================
echo  JalDrishti AI - APK Build & USB Phone Installer
echo  Founder: Pruthviraj Ramesh Ware
echo ==============================================================

if exist "gradlew.bat" (
    call gradlew.bat assembleDebug
) else (
    where gradle >nul 2>nul
    if %errorlevel% neq 0 (
        echo [INFO] Open this 'android' folder in Android Studio first so it generates gradlew.bat,
        echo        or use Android Studio: Build -^> Build App Bundle^(s^) / APK^(s^) -^> Build APK^(s^).
        pause
        exit /b 1
    )
    call gradle assembleDebug
)

if %errorlevel% neq 0 (
    echo [ERROR] APK build failed.
    pause
    exit /b 1
)

set APK_PATH=app\build\outputs\apk\debug\app-debug.apk
echo.
echo [OK] APK created at: %CD%\%APK_PATH%
echo.

where adb >nul 2>nul
if %errorlevel% equ 0 (
    echo Installing onto connected Android phone / emulator via ADB...
    adb install -r "%APK_PATH%"
) else (
    echo [INFO] 'adb' not in PATH. Copy "%APK_PATH%" to your Android phone and tap it to install.
)
pause
