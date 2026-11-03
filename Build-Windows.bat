@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r companion\requirements-desktop.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m PyInstaller --noconfirm ComputerRemote.spec
if errorlevel 1 goto failed
echo App created in dist\Computer Remote\Computer Remote.exe
goto end
:failed
echo Build failed. Install Python 3.11 or newer and review the error above.
:end
pause
