@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || py -3 -m venv .venv || python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -c "import sys;print(sys.version)" || goto fail
if not exist ".venv\accounts-v1-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  echo installed > ".venv\accounts-v1-ready"
)
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto fail
exit /b
:fail
echo Check Python 3.12 and the messages above. Use a fresh extracted folder without a copied virtual environment.
pause
