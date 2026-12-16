@echo off
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
 echo Python 3 nao encontrado. Solicite instalacao autorizada a TI.
 pause
 exit /b 1
)
start "" "http://127.0.0.1:8765"
python servidor.py
pause
