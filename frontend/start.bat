@echo off
set NO_COLOR=1
cd /d "%~dp0"

if not exist "node_modules" (
    echo [frontend] node_modules not found, running npm install ...
    call npm install
    if errorlevel 1 (
        pause
        exit /b 1
    )
)

echo [frontend] Vite: http://127.0.0.1:5173
call npm run dev
pause
