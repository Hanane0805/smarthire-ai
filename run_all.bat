@echo off
setlocal
set "ROOT=%~dp0"
set "PYTHON_EXE=%ROOT%.venv-demo\Scripts\python.exe"

echo ========================================================
echo       Lancement de SmartHire AI (Backend + Frontend)
echo ========================================================
echo.

if not exist "%PYTHON_EXE%" (
    echo Python du projet introuvable : %PYTHON_EXE%
    echo Creez d'abord l'environnement .venv-demo avec Python 3.10.
    exit /b 1
)
if not exist "%ROOT%smarthire_demo.db" (
    echo Base de demonstration absente. Lancez d'abord prepare_demo.py.
    exit /b 1
)

set "DATABASE_URL=sqlite:///smarthire_demo.db"
set "API_BASE_URL=http://localhost:8000/api/v1"
cd /d "%ROOT%"

echo [1/2] Demarrage du Backend FastAPI (port 8000)...
start "SmartHire AI - Backend FastAPI" cmd /k ""%PYTHON_EXE%" run_backend.py"
timeout /t 3 /nobreak >nul

echo [2/2] Demarrage du Frontend Streamlit (port 8501)...
start "SmartHire AI - Frontend Streamlit" cmd /k ""%PYTHON_EXE%" run_frontend.py"

echo.
echo Application lancee !
echo - Swagger API  : http://localhost:8000/docs
echo - Interface UI : http://localhost:8501
echo ========================================================
