@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Missing .venv\Scripts\python.exe. Run scripts\Setup-WordLens.cmd first.
    popd
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -I -B "scripts\clean.py"
set "RESULT=%ERRORLEVEL%"
popd
pause
exit /b %RESULT%
