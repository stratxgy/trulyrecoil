@echo off
setlocal EnableExtensions

title Truly Recoil

set "SCRIPT_DIR=%~dp0"
set "VENV_PY=%SCRIPT_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PY%" goto :not_installed
if not exist "%SCRIPT_DIR%truly.py" (
    echo [ERROR] truly.py was not found next to start.bat.
    echo         Please extract the whole Truly folder.
    echo.
    goto :fail
)

"%VENV_PY%" -c "import fastapi, uvicorn, pydantic, makcu" >nul 2>&1
if errorlevel 1 goto :not_installed

"%VENV_PY%" "%SCRIPT_DIR%truly.py" %*
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
    echo.
    echo Truly stopped ^(exit code %EXIT_CODE%^).
    echo If this was unexpected, copy the text shown above for support.
    echo.
    if not defined TRULY_NO_PAUSE pause
)
exit /b %EXIT_CODE%

:not_installed
echo.
echo  Truly is not installed yet, or the installation is incomplete.
echo.
echo  Please double-click install.bat first ^(it only needs to be run once^).
echo  When it finishes, double-click start.bat again.
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 1

:fail
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 1
