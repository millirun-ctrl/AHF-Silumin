@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Build Silumin-Vostok AHF Control

echo ================================================
echo   Build Windows EXE - Silumin-Vostok AHF Control
echo ================================================
echo.

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3.13 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3.13"
    if not defined PYTHON_CMD (
        py -3 --version >nul 2>nul
        if not errorlevel 1 set "PYTHON_CMD=py -3"
    )
)
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    echo [ERROR] Python 3.10-3.13 not found.
    echo Install Python from python.org and enable "Add Python to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :error
)

echo [2/4] Updating pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error

echo [3/4] Installing application and build dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt "pyinstaller>=6.10,<7"
if errorlevel 1 goto :error

echo [4/4] Building EXE...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean "Silumin_Vostok_AHF_Control.spec"
if errorlevel 1 goto :error

echo.
echo BUILD SUCCESSFUL
echo EXE: %CD%\dist\Silumin-Vostok_AHF_Control.exe
echo.
pause
exit /b 0

:error
echo.
echo [ERROR] Build failed. See messages above.
pause
exit /b 1
