@echo off
setlocal EnableExtensions
title Sinexcel AHF Monitor v1.8.20
cd /d "%~dp0"

echo ==========================================
echo   Sinexcel AHF Monitor v1.8.20
echo ==========================================
 echo.

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3.13 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3.13"
)
if not defined PYTHON_CMD (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 --version >nul 2>nul
        if not errorlevel 1 set "PYTHON_CMD=py -3"
    )
)
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 (
        python --version >nul 2>nul
        if not errorlevel 1 set "PYTHON_CMD=python"
    )
)

if not defined PYTHON_CMD (
    echo [ERROR] Python was not found.
    echo Install Python 3.10-3.13 and enable "Add Python to PATH".
    pause
    exit /b 1
)

echo Using Python: %PYTHON_CMD%
%PYTHON_CMD% --version

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Creating virtual environment...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv.
        pause
        exit /b 1
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment Python was not created.
    pause
    exit /b 1
)

echo.
echo Installing/checking required packages...
".venv\Scripts\python.exe" -m ensurepip --upgrade
if errorlevel 1 (
    echo [ERROR] ensurepip failed. Repair or reinstall Python with pip enabled.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --upgrade -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed.
    echo Check Internet access, proxy/firewall settings, then run this file again.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -c "import PySide6; print('PySide6 OK:', PySide6.__version__)"
if errorlevel 1 (
    echo [ERROR] PySide6 is still unavailable in the virtual environment.
    pause
    exit /b 1
)

echo.
echo Starting application...
".venv\Scripts\python.exe" main.py
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" (
    echo.
    echo Application exited with code %APP_EXIT%.
    pause
)
exit /b %APP_EXIT%
