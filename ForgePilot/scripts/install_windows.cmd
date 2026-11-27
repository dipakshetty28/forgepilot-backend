@echo off
setlocal
cd /d "%~dp0.."

where py >nul 2>&1
if errorlevel 1 (
  echo ERROR: Windows Python launcher is not installed.
  echo Install Python 3.11, 3.12, or 3.13 from https://www.python.org/downloads/windows/
  exit /b 1
)

REM Prefer Python 3.12, but allow Python 3.11 and 3.13 when available.
set "PY_VERSION="
for %%V in (3.12 3.11 3.13) do (
  if not defined PY_VERSION (
    py -%%V -c "import sys; sys.exit(0 if sys.version_info[:2] == tuple(map(int, '%%V'.split('.'))) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY_VERSION=%%V"
  )
)

if not defined PY_VERSION (
  echo ERROR: No supported Python installation found.
  echo Run: py -0p
  echo Install Python 3.11, 3.12, or 3.13 from python.org.
  exit /b 1
)

echo Using Python %PY_VERSION% to install ForgePilot.
py -%PY_VERSION% -m venv .venv
if errorlevel 1 goto :install_error

.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :install_error

.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :install_error

if not exist .env copy .env.example .env

echo.
echo Installation successful. Start with scripts\start_windows.cmd
exit /b 0

:install_error
echo.
echo Installation failed. Review the error above. Do not start the app until installation finishes.
exit /b 1
