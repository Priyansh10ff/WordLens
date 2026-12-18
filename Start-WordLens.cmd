@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "wordlens\__main__.py" (
    echo Missing wordlens\__main__.py in "%CD%". Copy this launcher into your existing WordLens project folder.
    goto failed
)
if not exist ".venv\Scripts\pythonw.exe" (
    echo Missing .venv\Scripts\pythonw.exe in "%CD%". Run scripts\Setup-WordLens.cmd once.
    goto failed
)
start "" ".venv\Scripts\pythonw.exe" -B -m wordlens
if not errorlevel 1 (
    popd
    exit /b 0
)
echo Windows could not start .venv\Scripts\pythonw.exe in "%CD%".
:failed
popd
pause
exit /b 1
