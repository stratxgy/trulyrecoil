@echo off
setlocal EnableExtensions

title Truly Recoil

set "SCRIPT_DIR=%~dp0"
set "VENV_PY=%SCRIPT_DIR%.venv\Scripts\python.exe"
set "PYTHONUTF8=1"

if not exist "%VENV_PY%" goto :not_installed
if not exist "%SCRIPT_DIR%truly.py" (
    echo [ERROR] truly.py was not found next to start.bat.
    echo         Please extract the whole Truly folder.
    echo.
    goto :fail
)

"%VENV_PY%" -c "import fastapi, uvicorn, pydantic, makcu" >nul 2>&1
if errorlevel 1 goto :not_installed

rem Normal launch (no command-line arguments): ask via a native Windows Yes/No dialog.
rem Any explicit argument skips the dialog for unattended launches (--lan / --host etc.).
set "LAN_ARG="
if not "%~1"=="" goto :launch
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%SCRIPT_DIR%network_prompt.ps1"
if errorlevel 1 goto :launch
set "LAN_ARG=--lan"

:launch
"%VENV_PY%" "%SCRIPT_DIR%truly.py" %* %LAN_ARG%
set "EXIT_CODE=%ERRORLEVEL%"
rem 0 = normal exit; 3221225786 / -1073741510 = Ctrl+C; 3 = console break/signal.
if "%EXIT_CODE%"=="0" exit /b 0
if "%EXIT_CODE%"=="-1073741510" exit /b 0
if "%EXIT_CODE%"=="3221225786" exit /b 0
if "%EXIT_CODE%"=="3" exit /b 0
echo.
echo Truly stopped ^(exit code %EXIT_CODE%^).
echo If this was unexpected, copy the text shown above for support.
echo.
if not defined TRULY_NO_PAUSE pause
exit /b %EXIT_CODE%

:not_installed
echo.
echo  Truly Recoil is not installed yet, or the installation is incomplete.
echo.
echo  Please double-click install.bat first ^(it only needs to be run once^).
echo  When it finishes, double-click start.bat again.
echo.
echo  If install.bat already completed successfully, delete the .venv folder
echo  in this directory and run install.bat again.
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 1

:fail
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 1
