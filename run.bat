@echo off
REM Cash Assistant - start on this computer (Windows). Double-click this file.
cd /d "%~dp0"
set PY=py -3
%PY% --version >nul 2>&1 || set PY=python
%PY% --version >nul 2>&1 || (echo Python 3.10+ is needed: https://www.python.org/downloads/ & pause & exit /b 1)

if not exist .venv\Scripts\python.exe (
  echo [1/4] Creating the Python environment...
  %PY% -m venv .venv || (echo Could not create .venv & pause & exit /b 1)
)
set VPY=.venv\Scripts\python.exe

echo [2/4] Installing packages (first time only takes a minute)...
if exist wheels (
  %VPY% -m pip install -q --no-index --find-links wheels -r requirements.txt || (pause & exit /b 1)
) else (
  %VPY% -m pip install -q -r requirements.txt || (pause & exit /b 1)
)

echo [3/4] Preparing the database and the made-up demo shops...
%VPY% manage.py migrate -v 0 || (pause & exit /b 1)
%VPY% manage.py load_demo || (pause & exit /b 1)

echo [4/4] Starting: http://127.0.0.1:8000   (close this window to stop)
echo Demo login: demo / demo1234
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8000"
%VPY% manage.py runserver 127.0.0.1:8000 --insecure
pause
