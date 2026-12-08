@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Publish AHF-Silumin release

where git >nul 2>nul
if errorlevel 1 (
  echo Git for Windows is required.
  pause
  exit /b 1
)

echo.
set /p VERSION=Enter the new version (example 1.8.21):
if "%VERSION%"=="" goto invalid

echo.
echo Validating and updating application version...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\set_version.ps1" -Version "%VERSION%"
if errorlevel 1 goto failed

echo.
echo Publishing source. GitHub Actions will then build the EXE, calculate SHA-256,
echo and create or update the public Release v%VERSION% automatically.
call "%~dp0PUBLISH_TO_GITHUB.bat"
if errorlevel 1 goto failed
exit /b 0

:invalid
echo A version number is required. Use digits and dots, for example 1.8.21.
pause
exit /b 1
:failed
echo Release preparation failed. Review the output and retry.
pause
exit /b 1
