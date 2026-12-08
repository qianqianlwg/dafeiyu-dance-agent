@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: %~nx0 PUBLIC_ROOM_NUMBER
  exit /b 2
)
set "QA=%~dp0..\..\tools\douyin-listener"
set "PY=%QA%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Spider listener environment not found. See README.md.
  exit /b 1
)
set PYTHONUTF8=1
"%PY%" -u "%~dp0listen_douyin.py" --spider "%QA%" --log-dir "%~dp0..\..\runtime\live-director\douyin" --short "%~1"
