@echo off
setlocal EnableDelayedExpansion
title Markdown Viewer - Install Dependencies

echo Checking Python installation...
python --version >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10+ and run this file again.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Python 3.10 or newer is required.
    python --version
    pause
    exit /b 1
)

python -m pip --version >nul 2>nul
if errorlevel 1 (
    echo pip was not found. Bootstrapping pip...
    python -m ensurepip --upgrade
    if errorlevel 1 (
        echo Could not bootstrap pip.
        pause
        exit /b 1
    )
)

set "MISSING="

call :check PyQt6.QtWebEngineWidgets PyQt6-WebEngine
call :check PyQt6.QtSvg PyQt6
call :check markdown markdown
call :check pygments pygments

if not defined MISSING (
    echo.
    echo All required dependencies are already installed.
    goto :done
)

echo.
echo Missing packages:!MISSING!
echo Installing...
python -m pip install --user !MISSING!
if errorlevel 1 (
    echo.
    echo Installation failed.
    pause
    exit /b 1
)

echo.
echo Verifying installation...
set "MISSING="
call :check PyQt6.QtWebEngineWidgets PyQt6-WebEngine
call :check PyQt6.QtSvg PyQt6
call :check markdown markdown
call :check pygments pygments

if defined MISSING (
    echo.
    echo These packages are still missing:!MISSING!
    pause
    exit /b 1
)

echo.
echo All required dependencies are installed.

:done
echo.
echo You can now run "Run Markdown Viewer.bat" or:
echo   python "%~dp0markdown_viewer.py"
pause
exit /b 0

:check
python -c "import %~1" >nul 2>nul
if errorlevel 1 (
    echo   Missing: %~2
    set "MISSING=!MISSING! %~2"
)
exit /b 0
