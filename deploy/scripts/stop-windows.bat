@echo off
REM Double-click this file on Windows to stop boliGent.
setlocal

cd /d "%~dp0\..\.."

echo === Stopping boliGent ===
docker compose down
echo.
echo boliGent has been stopped.
pause
