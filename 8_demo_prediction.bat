@echo off
REM Capteur Sud : temps calme, puis feu qui monte lentement. L'IA doit le prevoir. Ctrl+C pour arreter.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"

if exist .venv\Scripts\python.exe goto start
echo Lance d'abord 1_lancer_serveur.bat
pause
exit /b

:start
.venv\Scripts\python.exe scripts\simulate_sensor.py --devices esp32-sud:progressif --loop
pause
