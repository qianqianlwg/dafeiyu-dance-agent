@echo off
setlocal
set "ROOT=%~dp0"
set "APP=%ROOT%runtime\desktop\BigFishManager.exe"
if /I "%~1"=="--build" goto build
if exist "%APP%" goto open
:build
powershell.exe -NoProfile -File "%ROOT%apps\live-desktop\Build-Desktop.ps1"
if errorlevel 1 (pause & exit /b 1)
:open
start "" "%APP%"
