@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Build Silumin-Vostok AHF Control installer

echo ================================================
echo   Build Windows installer - Silumin-Vostok AHF Control
echo ================================================
echo.

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3.11 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3.11"
)
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    echo [ERROR] Python 3.11 not found.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/6] Creating virtual environment...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :error
)

echo [2/6] Installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt "pyinstaller>=6.10,<7"
if errorlevel 1 goto :error

echo [3/6] Validating source, register map and translations...
".venv\Scripts\python.exe" -m compileall -q main.py ui services communication scripts tests
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" -v
if errorlevel 1 goto :error

echo [4/6] Building one-folder application...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean "Silumin_Vostok_AHF_Control.spec"
if errorlevel 1 goto :error

echo [5/6] Preparing installation manifest and update packages...
for /f "tokens=2 delims==" %%V in ('findstr /b "APP_VERSION" version.py') do set "APP_VERSION=%%~V"
set "APP_VERSION=%APP_VERSION:"=%"
".venv\Scripts\python.exe" scripts\build_update_packages.py --version "%APP_VERSION%" --repo "millirun-ctrl/AHF-Silumin"
if errorlevel 1 goto :error

echo [6/6] Compiling installer...
set "ISCC="
where ISCC.exe >nul 2>nul
if not errorlevel 1 set "ISCC=ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo [ERROR] Install Inno Setup 6 first: https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)
"%ISCC%" "/DAppVersion=%APP_VERSION%" installer\AHF-Silumin.iss
if errorlevel 1 goto :error

echo.
echo BUILD SUCCESSFUL
echo Installer: %CD%\dist\AHF-Silumin-Setup.exe
echo.
pause
exit /b 0

:error
echo.
echo [ERROR] Build failed. See messages above.
pause
exit /b 1
