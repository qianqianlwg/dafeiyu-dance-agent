@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0control.ps1" stop
if errorlevel 1 pause
