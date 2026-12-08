@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Publish AHF-Silumin source to GitHub

set "REPO_URL=https://github.com/millirun-ctrl/AHF-Silumin.git"
set "WORKDIR=%TEMP%\AHF-Silumin-publish"
rem The dot removes the trailing backslash that breaks quoted Robocopy arguments.
set "SOURCE_DIR=%~dp0."

echo ==================================================
echo   Publish Silumin-Vostok AHF Control to GitHub
echo ==================================================
echo.
echo NOTE: The repository is PUBLIC. The source code copied below will be visible to everyone.
echo.
where git >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Git for Windows is not installed.
  pause
  exit /b 1
)

if not exist "%SOURCE_DIR%\version.py" if not exist "%SOURCE_DIR%version.py" (
  echo [ERROR] version.py was not found beside this script.
  pause
  exit /b 1
)

if exist "%WORKDIR%" rmdir /s /q "%WORKDIR%"
echo [1/4] Cloning the public repository...
git clone "%REPO_URL%" "%WORKDIR%"
if errorlevel 1 goto auth_error

cd /d "%WORKDIR%"
git rev-parse --verify origin/main >nul 2>nul
if errorlevel 1 (
  git checkout -B main
) else (
  git checkout -B main origin/main
)
if errorlevel 1 goto branch_error

echo [2/4] Copying application source...
robocopy "%SOURCE_DIR%" "%WORKDIR%" /E /XD .git .venv venv build dist __pycache__ /XF *.pyc *.log *.tmp *.dpapi *.token
set "ROBOCOPY_EXIT=%ERRORLEVEL%"
if %ROBOCOPY_EXIT% GEQ 8 goto copy_error

cd /d "%WORKDIR%"
echo [3/4] Creating source commit...
git add -A
git diff --cached --quiet
if not errorlevel 1 (
  echo No source changes to publish.
  goto done
)
git -c user.name="AHF Source Publisher" -c user.email="ahf-publisher@users.noreply.github.com" commit -m "Publish AHF-Silumin application source"
if errorlevel 1 goto commit_error

echo [4/4] Pushing source to GitHub...
git push -u origin main
if errorlevel 1 goto auth_error

echo.
echo SUCCESS: Source pushed to millirun-ctrl/AHF-Silumin.
echo GitHub Actions will build the EXE and publish/update the public Release automatically.
echo Check the Actions tab and wait for the build to finish before testing the updater.
:done
echo.
pause
exit /b 0

:auth_error
echo.
echo [ERROR] GitHub authentication failed or repository access was denied.
echo Sign in through Git Credential Manager and confirm write access to millirun-ctrl/AHF-Silumin.
echo Do not paste a GitHub token into this BAT file.
pause
exit /b 1
:branch_error
echo [ERROR] Could not prepare the main branch.
pause
exit /b 1
:copy_error
echo [ERROR] Source copy failed. Robocopy exit code: %ROBOCOPY_EXIT%.
pause
exit /b 1
:commit_error
echo [ERROR] Git commit failed. Configure Git and try again.
pause
exit /b 1
