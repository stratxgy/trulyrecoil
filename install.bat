@echo off
setlocal EnableExtensions

title Truly Recoil - Installer

set "SCRIPT_DIR=%~dp0"
set "VENV_DIR=%SCRIPT_DIR%.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "REQ_FILE=%SCRIPT_DIR%requirements.txt"
set "PYTHONUTF8=1"

echo.
echo  ============================================
echo   Truly Recoil - First-time setup
echo  ============================================
echo.

if not exist "%REQ_FILE%" (
    echo [ERROR] requirements.txt was not found next to install.bat.
    echo         Please extract the whole Truly folder before running the installer.
    echo.
    goto :fail
)

set "PY_CMD="
set "OLD_PY_DESC="
call :try_python py -3
if defined PY_CMD goto :python_found
call :try_python py
if defined PY_CMD goto :python_found
call :try_python python
if defined PY_CMD goto :python_found
call :try_python python3
if defined PY_CMD goto :python_found

echo [ERROR] Python 3.10 or newer was not found on this PC.
echo.
if defined OLD_PY_DESC echo Found: %OLD_PY_DESC%
if defined OLD_PY_DESC echo That version is too old. Truly needs Python 3.10 or newer.
if defined OLD_PY_DESC echo.
echo  How to fix this:
echo   1. Go to https://www.python.org/downloads/windows/ and download Python 3.11 or newer.
echo   2. Run the installer and tick "Add python.exe to PATH" on the first screen.
echo   3. Close this window and run install.bat again.
echo.
echo  If Python is already installed, make sure it is version 3.10 or newer and that the
echo  Python Launcher ("py") was installed with it.
echo.
goto :fail

:python_found
echo Using Python: %PY_CMD%
%PY_CMD% --version
echo.

if not exist "%VENV_PY%" goto :create_venv

rem Reuse an existing environment only if it is still working and new enough.
"%VENV_PY%" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 goto :recreate_venv
echo Existing virtual environment found. Reusing it.
goto :venv_ready

:recreate_venv
echo Existing virtual environment is broken or outdated. Recreating .venv ...
%PY_CMD% -m venv --clear "%VENV_DIR%"
if errorlevel 1 (
    echo.
    echo [ERROR] Could not recreate the virtual environment.
    echo         Make sure the Truly folder is in a writable place, such as Desktop or Documents.
    echo.
    goto :fail
)
goto :venv_ready

:create_venv
echo Creating local virtual environment in .venv ...
%PY_CMD% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo.
    echo [ERROR] Could not create the virtual environment.
    echo         Make sure the Truly folder is in a writable place, such as Desktop or Documents,
    echo         and that your Python installation includes the "venv" module.
    echo.
    goto :fail
)

:venv_ready
if not exist "%VENV_PY%" (
    echo [ERROR] The virtual environment was created but its Python was not found.
    echo         Delete the .venv folder and run install.bat again.
    echo.
    goto :fail
)
echo.

rem Make sure pip is available inside the virtual environment.
"%VENV_PY%" -m pip --version >nul 2>&1
if errorlevel 1 (
    echo Pip is missing from the virtual environment. Bootstrapping pip ...
    "%VENV_PY%" -m ensurepip --upgrade
    if errorlevel 1 (
        echo.
        echo [ERROR] Could not bootstrap pip in the virtual environment.
        echo         Reinstall Python with the default options and try again.
        echo.
        goto :fail
    )
)

echo Installing required packages. This may take a minute on the first run...
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input -r "%REQ_FILE%"
if errorlevel 1 (
    echo.
    echo [ERROR] Installing the required packages failed.
    echo         Check your internet connection and run install.bat again.
    echo         If it still fails, delete the .venv folder and run install.bat again.
    echo.
    goto :fail
)
echo.

echo Verifying the installation...
"%VENV_PY%" -c "import fastapi, uvicorn, pydantic, makcu" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] The packages were installed but could not be loaded.
    echo         Delete the .venv folder and run install.bat again.
    echo.
    goto :fail
)
"%VENV_PY%" -c "import sys; sys.path.insert(0, sys.argv[1]); import truly, app, state, sensitivity, humanization, config_store, control_loop, mouse.makcu" "%SCRIPT_DIR%." >nul 2>&1
if errorlevel 1 (
    echo [ERROR] The Truly application files could not be loaded.
    echo         Make sure the whole Truly folder was extracted and try again.
    echo.
    goto :fail
)

echo.
echo  ============================================
echo   Installation complete!
echo  ============================================
echo.
echo  Double-click start.bat to launch Truly.
echo  It will ask whether to allow phone/tablet access (default: No).
echo  For unattended LAN launches: start.bat --lan
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 0

:fail
echo.
if not defined TRULY_NO_PAUSE pause
exit /b 1

:try_python
set "PY_CMD="
%* --version >nul 2>&1
if errorlevel 1 exit /b 0
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=%*"
    exit /b 0
)
if not defined OLD_PY_DESC (
    for /f "usebackq delims=" %%V in (`%* --version 2^>^&1`) do (
        if not defined OLD_PY_DESC set "OLD_PY_DESC=%%V (via %*)"
    )
)
exit /b 0
