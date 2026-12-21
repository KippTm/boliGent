@echo off
REM Double-click this file on Windows to start boliGent in the background.
setlocal

cd /d "%~dp0\..\.."

echo === boliGent - Starting Copenhagen Apartment Finder ===
echo.

where docker >nul 2>nul
if errorlevel 1 (
    echo Docker is not installed or not running.
    echo Please install and open Docker Desktop first, then double-click this file again.
    echo Download: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)

if not exist "config.yml" (
    copy config.example.yml config.yml >nul
    echo Created config.yml from config.example.yml!
    echo Please edit config.yml in Notepad to add your ntfy topic or Telegram token,
    echo save it, and then double-click start-windows.bat again.
    notepad config.yml
    pause
    exit /b 0
)

if not exist "data" mkdir data

echo Checking your config.yml...
docker compose run --rm boligent check-config -c /app/config.yml
if errorlevel 1 (
    echo.
    echo There is a problem in your config.yml. Please fix the error above and try again.
    pause
    exit /b 1
)

echo.
echo Sending a test alert...
docker compose run --rm boligent test-notify -c /app/config.yml

echo.
echo Starting boliGent in the background...
docker compose up -d --build

echo.
echo Done! boliGent is now running in the background.
echo You can close this window safely. To stop it later, double-click stop-windows.bat.
pause
