@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -c "import sys; from app import run_query; sys.exit(0 if run_query('SELECT 1 FROM admin_users') else 1)" || .venv\Scripts\python create_admin.py
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
.venv\Scripts\python app.py
pause
