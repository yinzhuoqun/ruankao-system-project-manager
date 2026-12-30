@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [backend] .venv not found. Create it and install dependencies per README first.
    pause
    exit /b 1
)

echo [backend] FastAPI: http://127.0.0.1:8000/docs
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-use-colors
pause
