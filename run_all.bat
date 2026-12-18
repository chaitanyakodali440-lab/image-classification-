@echo off
echo ======================================================================
echo  AI Image Classification System - Full Stack Launcher
echo  Classifies: Marksheet / Car / Bike / Human / Other
echo ======================================================================

echo.
echo [CHECK] Looking for backend\.env file ...
if not exist "%~dp0backend\.env" (
    echo.
    echo  WARNING: backend\.env not found!
    echo  The Gemini Vision AI classifier needs a GEMINI_API_KEY.
    echo.
    echo  Steps to set it up:
    echo    1. Go to: https://aistudio.google.com/app/apikey
    echo    2. Copy your free API key
    echo    3. Run:  copy "%~dp0backend\.env.example" "%~dp0backend\.env"
    echo    4. Open backend\.env and replace "your_gemini_api_key_here"
    echo.
    echo  The app will still run using the offline fallback models.
    echo.
    pause
) else (
    echo  [OK] backend\.env found - Gemini Vision AI is enabled.
)

echo.
echo 1. Launching Backend on http://localhost:5000 ...
start "AI Backend Server" cmd /k "cd /d "%~dp0backend" && python app.py"

echo 2. Waiting 4 seconds for backend initialization ...
timeout /t 4 /nobreak >nul

echo 3. Launching Frontend on http://localhost:5173 ...
start "AI Frontend Client" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo ======================================================================
echo  Both services launched!
echo  Frontend UI : http://localhost:5173
echo  Backend API : http://localhost:5000/api/health
echo  Categories  : Marksheet / Car / Bike / Human / Other
echo ======================================================================
