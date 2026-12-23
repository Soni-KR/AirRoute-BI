@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
setlocal
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import streamlit, pandas, pymongo, neo4j" 2>nul
if errorlevel 1 (
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
)
"%PY%" -c "import os,getpass,subprocess,sys; os.environ['NEO4J_PASSWORD']=os.getenv('NEO4J_PASSWORD') or getpass.getpass('Neo4j password: '); sys.exit(subprocess.call([sys.executable,'dashboard/load.py'] if '--import' in sys.argv else [sys.executable,'-m','streamlit','run','dashboard/app.py','--server.address','127.0.0.1']))" %1
if errorlevel 1 goto fail
exit /b 0
:fail
pause
exit /b 1
