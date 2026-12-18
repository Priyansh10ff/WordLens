@echo off
setlocal EnableExtensions DisableDelayedExpansion
title WordLens - Tests
pushd "%~dp0.." || exit /b 1
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Missing .venv\Scripts\python.exe. Run scripts\Setup-WordLens.cmd once.
    goto failed
)
if not exist "wordlens\__main__.py" (
    echo Missing wordlens\__main__.py in "%CD%".
    goto failed
)
"%PY%" -m pip check
if errorlevel 1 goto failed
"%PY%" -B -m wordlens --check
if errorlevel 1 goto failed
"%PY%" -B -m pytest -q -p no:cacheprovider
if errorlevel 1 goto failed
popd
pause
exit /b 0

:failed
echo Tests stopped. Review the error above.
popd
pause
exit /b 1
