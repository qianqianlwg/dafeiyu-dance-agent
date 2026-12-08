@echo off
setlocal
set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" (
  echo Google Chrome not found. Open http://127.0.0.1:18792/audience in a separate browser window.
  pause
  exit /b 1
)
start "" "%CHROME%" --user-data-dir="%~dp0..\..\runtime\live-director\capture-chrome" --no-first-run --app="http://127.0.0.1:18792/audience" --window-size=460,860 --disable-backgrounding-occluded-windows
