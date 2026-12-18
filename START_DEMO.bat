@echo off
cd /d "%~dp0"
title YatraIQ 5.0 - Demo Launcher
echo Preparing deterministic demo baseline...
python scripts/generate_assets.py
start "YatraIQ Backend API" cmd /k "cd /d "%~dp0" && python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 5050"
timeout /t 3 /nobreak >nul
curl -s -X POST http://127.0.0.1:5050/api/demo/reset >nul 2>&1
start "YatraIQ Frontend Web" cmd /k "cd /d "%~dp0apps\web" && npm run dev"
timeout /t 4 /nobreak >nul
start http://localhost:3005/command
echo Demo ready! Open http://localhost:3005 or http://localhost:3005/command
