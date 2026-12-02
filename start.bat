@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run setup.bat first.
  pause
  exit /b 1
)
start "Teacher API" cmd /k ".venv\Scripts\python.exe -m backend.run"
start "Teacher Frontend" /D "%~dp0frontend" cmd /k "npm.cmd run dev"
start "Public Collector" cmd /k ".venv\Scripts\python.exe -m backend.scripts.collector_worker"
