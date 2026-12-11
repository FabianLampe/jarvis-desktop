@echo off
rem J.A.R.V.I.S. unter Windows einrichten: Python 3.11, .venv, Pakete, Ollama, Modelle (fragt vorher)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\setup_windows.ps1"
pause
