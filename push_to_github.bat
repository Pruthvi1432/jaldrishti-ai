@echo off
setlocal
cd /d "%~dp0"

echo ==============================================================
echo  JalDrishti AI - Automatic Git Install & GitHub Upload Helper
echo ==============================================================
echo.
echo BEFORE CONTINUING:
echo Make sure you created an empty repository named 'jaldrishti-ai'
echo on GitHub at: https://github.com/new
echo.
pause

where git >nul 2>nul
if %errorlevel% neq 0 (
    if exist "C:\Program Files\Git\cmd\git.exe" (
        set "PATH=C:\Program Files\Git\cmd;%PATH%"
    ) else (
        echo [1/4] Installing Git for Windows via winget...
        winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
        set "PATH=C:\Program Files\Git\cmd;%PATH%"
    )
)

where git >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Git could not be found after install. Restart Windows or install from https://git-scm.com/download/win
    pause
    exit /b 1
)

echo [2/4] Initializing local repository...
git init
git config user.name "Pruthviraj Ramesh Ware"
git config user.email "pruthviware82@gmail.com"
git add .
git commit -m "Initial JalDrishti AI app"
if %errorlevel% neq 0 (
    echo [INFO] Commit returned non-zero (maybe already committed). Checking branch...
)
git branch -M main

echo [3/4] Connecting to https://github.com/Pruthvi1432/jaldrishti-ai.git ...
git remote remove origin >nul 2>nul
git remote add origin https://github.com/Pruthvi1432/jaldrishti-ai.git

echo [4/4] Pushing to GitHub (sign in via browser popup if prompted)...
git push -u origin main
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Push failed. Make sure the empty repo 'jaldrishti-ai' exists under Pruthvi1432 on GitHub.
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Code uploaded! Opening GitHub Actions to build and download your APK...
start "" https://github.com/Pruthvi1432/jaldrishti-ai/actions
pause
