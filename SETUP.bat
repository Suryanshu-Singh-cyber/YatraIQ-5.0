@echo off
title YatraIQ 5.0 - Setup
echo ============================================
echo   YatraIQ 5.0 Local Environment Setup
echo ============================================
echo.

echo [1/3] Installing Python dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Python dependency install failed. Ensure Python 3.11+ is installed.
    pause
    exit /b 1
)

echo.
echo [2/3] Generating synthetic OCR sample announcement images...
python scripts/generate_assets.py

echo.
echo [3/3] Installing Next.js frontend dependencies...
cd apps\web
call npm install
if errorlevel 1 (
    echo [ERROR] npm install failed. Ensure Node.js 18+ is installed.
    pause
    exit /b 1
)
cd ..\..

echo.
echo Setup complete! Run START.bat or START_DEMO.bat to launch YatraIQ 5.0.
pause
