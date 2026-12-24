@echo off
REM Lance le dashboard React.
cd /d "%~dp0dashboard"

REM Installe les dependances la premiere fois, ou quand le projet en ajoute de nouvelles
call npm ls --depth=0 >nul 2>&1
if not errorlevel 1 goto start
echo === Installation du dashboard, patiente quelques minutes ===
call npm install --no-save
if errorlevel 1 goto error

:start
echo.
echo === Dashboard lance : http://localhost:5173  -  NE PAS FERMER CETTE FENETRE ===
echo.
call npm run dev -- --open
pause
exit /b

:error
echo.
echo ERREUR : verifie que Node.js est installe (https://nodejs.org, version LTS).
pause
