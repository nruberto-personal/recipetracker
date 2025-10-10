@echo off
echo Starting Recipe Tracker...
echo.

echo Checking for existing processes...

REM Kill any existing processes on ports 3000 and 5000
for /f "tokens=5" %%a in ('netstat -aon ^| find ":3000" ^| find "LISTENING"') do (
    echo Killing process on port 3000: %%a
    taskkill /F /PID %%a >nul 2>&1
)

for /f "tokens=5" %%a in ('netstat -aon ^| find ":5000" ^| find "LISTENING"') do (
    echo Killing process on port 5000: %%a
    taskkill /F /PID %%a >nul 2>&1
)

REM Kill any existing Python/Node processes
taskkill /F /IM python.exe >nul 2>&1
taskkill /F /IM node.exe >nul 2>&1

echo.
echo Starting Backend (Flask)...
start "Recipe Tracker Backend" cmd /k "cd backend && python app.py"

timeout /t 5 /nobreak > nul

echo Starting Frontend (React)...
start "Recipe Tracker Frontend" cmd /k "cd frontend && npm start"

echo.
echo Recipe Tracker is starting up!
echo Backend: http://localhost:5000
echo Frontend: http://localhost:3000
echo.
echo Press any key to exit this window (the app will keep running)
pause > nul


