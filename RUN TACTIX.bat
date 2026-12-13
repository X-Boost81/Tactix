@echo off
cd /d "%~dp0"
title TACTIX Football Intelligence

where py >nul 2>&1
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Python is not installed!
        echo Please install Python first.
        pause
        exit /b
    )
    set "PY=python"
)

echo Setting up TACTIX...
%PY% -m pip install -r requirements.txt

echo.
echo Launching TACTIX...
%PY% -m streamlit run dashboard/main_compact.py

pause