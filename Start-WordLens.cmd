@echo off
setlocal EnableExtensions DisableDelayedExpansion
title WordLens - Phase 0
pushd "%~dp0" || exit /b 1
set "PY=.venv\Scripts\python.exe"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "CHECK=import sys,struct;sys.exit(0 if sys.version_info[:2] in [(3,12),(3,13)] and struct.calcsize('P')==8 else 1)"
if not exist "main.py" goto incomplete
if not exist "requirements-dev.txt" goto incomplete
if not exist "wordlens\ui\mark.svg" goto incomplete
if exist "%PY%" goto validate

echo [1/4] Creating a private Python environment...
py -3.13 -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto use313
py -3.12 -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto use312
python -c "%CHECK%" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto failed
goto validate

:use313
py -3.13 -m venv .venv
if errorlevel 1 goto failed
goto validate

:use312
py -3.12 -m venv .venv
if errorlevel 1 goto failed

:validate
"%PY%" -c "%CHECK%"
if errorlevel 1 goto invalid
echo [2/4] Checking project dependencies...
"%PY%" -m pip install --no-input --only-binary=:all: -r requirements-dev.txt
if errorlevel 1 goto failed
"%PY%" -m pip check
if errorlevel 1 goto failed
echo [3/4] Running setup checks and tests...
"%PY%" main.py --check
if errorlevel 1 goto failed
"%PY%" -m pytest -q
if errorlevel 1 goto failed
echo [4/4] Opening WordLens. Close the WordLens window to finish.
"%PY%" main.py
if errorlevel 1 goto failed
popd
exit /b 0

:incomplete
echo Extract the entire ZIP first. Keep this launcher in the folder with main.py.
goto failed

:invalid
echo The existing .venv cannot run this project. Rename it to .venv-old and try again.
goto failed

:missing
echo Install 64-bit Python 3.12 or 3.13 with the Python launcher, then try again.
echo https://www.python.org/downloads/windows/

:failed
echo.
echo WordLens setup stopped. Please keep the error above for troubleshooting.
popd
pause
exit /b 1
