@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment not found. Follow README.md to install.
  pause
  exit /b 1
)
set PYTHONUTF8=1
.venv\Scripts\python.exe live.py %*
if errorlevel 1 pause
