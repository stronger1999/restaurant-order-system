@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto :prereqs
)
set "PY=.venv\Scripts\python.exe"
if exist ".venv\installed.txt" (
  fc /b requirements.txt .venv\installed.txt >nul
  if not errorlevel 1 goto :ready
)
"%PY%" -m pip install -r requirements.txt || goto :failed
copy /y requirements.txt .venv\installed.txt >nul
:ready
"%PY%" manage.py check || goto :failed
"%PY%" manage.py migrate --noinput || goto :failed
if not exist ".venv\seeded" (
  "%PY%" manage.py seed_demo || goto :failed
  echo done>.venv\seeded
)
echo.
echo To see the kitchen board, create a staff account with a password of your choice.
choice /C YN /M "Create an administrator now (Y for yes, N to skip)"
if errorlevel 2 goto :run
"%PY%" manage.py createsuperuser || goto :failed
:run
echo Open http://127.0.0.1:8000 in your browser when Django starts.
"%PY%" manage.py runserver 127.0.0.1:8000 --noreload
if errorlevel 1 goto :failed
exit /b
:prereqs
echo Please install Python 3.12 and the Windows py launcher.
:failed
echo Setup stopped. Check the message above.
pause
exit /b 1
