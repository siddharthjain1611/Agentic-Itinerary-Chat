@echo off
REM Travel Itinerary Planner - Startup Script for Windows

echo 🚀 Starting Travel Itinerary Planner...
echo.

REM Check if .env.local exists
if not exist .env.local (
    echo ⚠️  .env.local not found!
    echo Creating .env.local from .env.example...
    copy .env.example .env.local
    echo.
    echo ❌ Please edit .env.local and add your OPENROUTER_API_KEY
    echo Get one at: https://openrouter.ai
    exit /b 1
)

REM Check if dist folder exists
if not exist dist (
    echo 📦 Building frontend...
    call npm run build
    if errorlevel 1 (
        echo ❌ Frontend build failed
        exit /b 1
    )
)

echo ✅ All checks passed!
echo.
echo 🌐 Starting backend on http://localhost:8000
echo.

python app.py
