@echo off
REM Build the site from the approved rows in events.csv (or a published Sheet URL).
cd /d "%~dp0"
venv\Scripts\python build.py %*
echo.
pause
