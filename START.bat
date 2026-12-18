@echo off
cd /d "%~dp0"
title YatraIQ 5.0 - Launcher

echo Starting YatraIQ 5.0 Backend (http://127.0.0.1:5050) and Frontend (http://localhost:3005)...

start "YatraIQ Backend API" cmd /k "cd /d "%~dp0" && python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 5050"

timeout /t 2 /nobreak >nul

start "YatraIQ Frontend Web" cmd /k "cd /d "%~dp0apps\web" && (if not exist node_modules\.bin\next.cmd npm install) && npm run dev"

timeout /t 8 /nobreak >nul

start http://localhost:3005
echo YatraIQ 5.0 launched in separate windows.
