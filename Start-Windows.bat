@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
.venv\Scripts\python.exe -m pip install -r companion\requirements-desktop.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m companion.gui
goto end
:failed
echo Setup failed. Install Python 3.11 or newer and try again.
:end
pause
