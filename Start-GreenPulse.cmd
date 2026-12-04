@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" start_greenpulse.py %*
  goto :done
)
where py >nul 2>nul
if errorlevel 1 (
  python start_greenpulse.py %*
) else (
  py -3.12 start_greenpulse.py %*
)
:done
if errorlevel 1 pause
