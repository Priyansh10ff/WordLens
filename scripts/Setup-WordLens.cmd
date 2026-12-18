@echo off
setlocal EnableExtensions DisableDelayedExpansion
title WordLens - Setup
pushd "%~dp0.." || exit /b 1
set "PY=.venv\Scripts\python.exe"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "CHECK=import sys,struct;sys.exit(0 if sys.version_info[:2] in [(3,12),(3,13)] and struct.calcsize('P')==8 else 1)"
if not exist "requirements\runtime.txt" (
    echo Missing requirements\runtime.txt in "%CD%".
    goto failed
)
if exist "%PY%" goto validate
if exist ".venv" (
    echo Missing .venv\Scripts\python.exe in "%CD%". Your existing folder was left alone.
    goto failed
)
:create

echo Creating a private Python environment...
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
if not exist ".venv\Scripts\pythonw.exe" (
    echo Missing .venv\Scripts\pythonw.exe in "%CD%".
    goto failed
)
set "PACKAGES=requirements\runtime.txt"
if exist "requirements\dev.txt" set "PACKAGES=requirements\dev.txt"
"%PY%" -m pip install --no-input --only-binary=:all: -r "%PACKAGES%"
if errorlevel 1 goto failed
echo Setup complete. Use Start-WordLens.cmd to open WordLens.
popd
pause
exit /b 0

:invalid
echo The project interpreter must be 64-bit Python 3.12 or 3.13.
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
