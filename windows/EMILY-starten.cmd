@echo off
rem Double-click to run starten.ps1 (Windows PowerShell, without changing the execution policy)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0starten.ps1" %*
if errorlevel 1 pause
