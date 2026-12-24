@echo off
REM Cree les fiches des 3 capteurs, puis simule les capteurs Sud (feu progressif) et Est (normal).
REM Le capteur Nord est l'ESP32 de Wokwi. Ctrl+C pour arreter.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"

if exist .venv\Scripts\python.exe goto start
echo Lance d'abord 1_lancer_serveur.bat
pause
exit /b

:start
.venv\Scripts\python.exe scripts\seed_devices.py
if errorlevel 1 goto end
echo.
.venv\Scripts\python.exe scripts\simulate_sensor.py --devices esp32-sud:demo,esp32-est:normal --loop
:end
pause
