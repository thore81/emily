@echo off
rem Double-click to run installieren.ps1 (Windows PowerShell, without changing the execution policy)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installieren.ps1" %*
if errorlevel 1 pause
