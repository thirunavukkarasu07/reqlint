@echo off
cd /d "%~dp0"
start "ReqLint backend" cmd /k "cd backend && call .venv\Scripts\activate.bat && python -m uvicorn app.main:app --port 8000"
cd frontend
start "ReqLint frontend" cmd /k "npm run dev"
timeout /t 6 >nul
start http://localhost:5173
