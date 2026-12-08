@echo off
setlocal
cd /d "%~dp0"
set "QA=%~dp0..\..\tools\douyin-listener"
set "PY=%QA%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Spider listener environment not found. See README.md.
  pause
  exit /b 1
)
set PYTHONUTF8=1
"%PY%" -u "%~dp0login_douyin_host.py" --spider "%QA%" --method browser --room 785355027591
set "LOGIN_EXIT=%ERRORLEVEL%"
pause
exit /b %LOGIN_EXIT%
