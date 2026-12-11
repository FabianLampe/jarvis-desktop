@echo off
rem J.A.R.V.I.S. starten (einmalig vorher: setup_windows.bat)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Zuerst einrichten: setup_windows.bat
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m jarvis_app.main %*
