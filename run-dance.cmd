@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv-dance\Scripts\python.exe" (
    echo Please create .venv-dance and install dance-requirements.txt first.
    exit /b 1
)
echo Open http://127.0.0.1:18790/dance
".venv-dance\Scripts\python.exe" -B -m uvicorn src.dance.web:app --host 127.0.0.1 --port 18790 --no-proxy-headers
