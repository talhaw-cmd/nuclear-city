@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\ready" goto run

echo First-time setup. This needs internet and takes a few minutes...
set "PY=python"
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
%PY% -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
echo ok> ".venv\ready"

:run
echo Starting Nuclear City...
".venv\Scripts\python.exe" main.py || goto fail
exit /b 0

:fail
echo.
echo Something went wrong. Copy the messages above and send them for help.
pause
exit /b 1
