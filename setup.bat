@echo off
echo Recipe Tracker - Setup Script
echo ============================
echo.

echo [1/4] Installing Python dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo Error installing Python dependencies!
    pause
    exit /b 1
)
echo Python dependencies installed successfully!
echo.

echo [2/4] Installing Frontend dependencies...
cd frontend
call npm install
if errorlevel 1 (
    echo Error installing Node dependencies!
    cd ..
    pause
    exit /b 1
)
cd ..
echo Frontend dependencies installed successfully!
echo.

echo [3/4] Initializing database...
cd backend
python -c "from app import init_db; init_db(); print('Database initialized!')"
cd ..
echo.

echo.
echo ============================
echo Setup complete!
echo ============================
echo.
echo To start the app, run: start.bat
echo Or manually:
echo   1. Backend: cd backend ^&^& python app.py
echo   2. Frontend: cd frontend ^&^& npm start
echo.
pause

