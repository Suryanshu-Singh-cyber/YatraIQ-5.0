@echo off
cd /d "%~dp0"
title YatraIQ 5.0 - One-Click Launcher

where python >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python is not installed or not on PATH. Run SETUP.bat first.
  pause
  exit /b 1
)
where node >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Node.js is not installed or not on PATH. Run SETUP.bat first.
  pause
  exit /b 1
)
if not exist "apps\web\node_modules\.bin\next.cmd" (
  echo Installing frontend dependencies...
  pushd apps\web
  call npm install
  popd
)

echo Starting YatraIQ 5.0 Backend on http://127.0.0.1:5050 ...
start "YatraIQ Backend API" cmd /k "cd /d "%~dp0" && python -m uvicorn backend.main:app --host 127.0.0.1 --port 5050"

set /a tries=0
:wait_backend
curl -s -o nul http://127.0.0.1:5050/api/health
if not errorlevel 1 goto backend_ready
set /a tries+=1
if %tries% geq 40 (
  echo [WARN] Backend did not answer in 40 seconds. Check the backend window for errors.
  goto start_frontend
)
timeout /t 1 /nobreak >nul
goto wait_backend

:backend_ready
echo Backend is healthy.

:start_frontend
echo Starting YatraIQ 5.0 Frontend on http://localhost:3005 ...
start "YatraIQ Frontend Web" cmd /k "cd /d "%~dp0apps\web" && npm run dev"

set /a tries=0
:wait_frontend
curl -s -o nul http://127.0.0.1:3005
if not errorlevel 1 goto frontend_ready
set /a tries+=1
if %tries% geq 60 (
  echo [WARN] Frontend did not answer in 60 seconds. Check the frontend window for errors.
  goto done
)
timeout /t 1 /nobreak >nul
goto wait_frontend

:frontend_ready
echo Frontend is ready. Opening browser...
start http://localhost:3005

:done
echo YatraIQ 5.0 is running. Backend: http://127.0.0.1:5050  Frontend: http://localhost:3005
