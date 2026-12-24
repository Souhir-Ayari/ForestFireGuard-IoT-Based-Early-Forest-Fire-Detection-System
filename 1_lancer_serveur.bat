@echo off
REM Lance le serveur FastAPI. La premiere fois, installe aussi tout ce qu'il faut.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"

if exist .venv\Scripts\uvicorn.exe goto update
echo === Premiere fois : installation du serveur, patiente quelques minutes ===
python -m venv .venv
if errorlevel 1 goto error
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error

:update
REM Installe les bibliotheques ajoutees par une mise a jour du projet
.venv\Scripts\python.exe -c "import onnxruntime, PIL" >nul 2>&1
if not errorlevel 1 goto start
echo === Installation des nouvelles bibliotheques, patiente quelques minutes ===
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error

:start
if not exist .env copy .env.example .env
if not exist ml\model.joblib .venv\Scripts\python.exe ml\train_model.py
if not exist ml\forecast.joblib .venv\Scripts\python.exe ml\train_forecast.py
echo.
echo === Serveur lance : http://localhost:8000/docs  -  NE PAS FERMER CETTE FENETRE ===
echo.
.venv\Scripts\uvicorn.exe app.main:app --reload
pause
exit /b

:error
echo.
echo ERREUR : verifie ta connexion Internet, et que Python est installe et coche "Add python.exe to PATH".
pause
