@echo off
title DocMind AI Pro — Backend
echo.
echo  ██████╗  ██████╗  ██████╗███╗   ███╗██╗███╗   ██╗██████╗
echo  ██╔══██╗██╔═══██╗██╔════╝████╗ ████║██║████╗  ██║██╔══██╗
echo  ██║  ██║██║   ██║██║     ██╔████╔██║██║██╔██╗ ██║██║  ██║
echo  ██║  ██║██║   ██║██║     ██║╚██╔╝██║██║██║╚██╗██║██║  ██║
echo  ██████╔╝╚██████╔╝╚██████╗██║ ╚═╝ ██║██║██║ ╚████║██████╔╝
echo  ╚═════╝  ╚═════╝  ╚═════╝╚═╝     ╚═╝╚═╝╚═╝  ╚═══╝╚═════╝
echo.
echo  Starting FastAPI Backend on http://localhost:8000
echo  API Docs: http://localhost:8000/api/docs
echo.

REM Activate virtual environment
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo ERROR: Virtual environment not found.
    echo Run: python -m venv venv
    echo Then: venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

REM Set PYTHONPATH to project root
set PYTHONPATH=%CD%

REM Start FastAPI with auto-reload
python -m uvicorn backend.main:app --reload --port 8000 --host 0.0.0.0

pause
