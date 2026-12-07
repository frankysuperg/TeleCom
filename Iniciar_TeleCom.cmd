@echo off
setlocal
cd /d "%~dp0" || exit /b 1
title TeleCom - servidor local
echo Mantenga esta ventana abierta mientras usa TeleCom.
echo Direccion: http://localhost:8501
python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --browser.serverAddress=localhost --server.headless=false
if errorlevel 1 pause
