@echo off
title Daresni Backend
echo 🚀 Starting Daresni Backend Server...
cd /d "%~dp0"

:: Activate the correct virtual environment
if exist "..\..\.venv\Scripts\activate.bat" (
    call "..\..\.venv\Scripts\activate.bat"
) else (
    echo [WARNING] .venv not found in project root. Trying local venv...
    if exist "venv\Scripts\activate.bat" (
        call "venv\Scripts\activate.bat"
    )
)

:: Set Python path to current directory
set PYTHONPATH=%cd%

:: Run the server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8888 --reload

pause
