@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  JalDrishti AI - FastAPI Backend Launcher
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment...
    python -m venv .venv
)

echo [2/3] Installing backend requirements...
".venv\Scripts\pip.exe" install -r requirements.txt

echo [3/3] Starting JalDrishti AI API on port 8000...
echo Keep this window open while using the Android app!
echo Admin Dashboard: http://127.0.0.1:8000/admin
echo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
