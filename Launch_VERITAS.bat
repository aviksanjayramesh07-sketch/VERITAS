@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Virtual environment missing. Follow setup instructions in RESEARCH_EDITION.md.
 pause
 exit /b 1
)
start "VERITAS Backend" cmd /k "".venv\Scripts\python.exe" -m uvicorn app.api.server:app --host 127.0.0.1 --port 8000"
start "VERITAS Dashboard" cmd /k "".venv\Scripts\python.exe" -m streamlit run app/ui/dashboard.py --server.address 127.0.0.1"
