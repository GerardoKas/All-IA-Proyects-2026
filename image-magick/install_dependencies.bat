@echo off
setlocal enabledelayedexpansion

echo ==========================================
echo   ImageMagick Effects Studio - Setup
echo ==========================================
echo.

REM --- Check for Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [!] Python was not found on PATH.
    echo     Trying to install Python via winget...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo [ERROR] Could not install Python automatically.
        echo     Please install Python manually from https://www.python.org/downloads/
        echo     and make sure to check "Add Python to PATH" during setup.
        pause
        exit /b 1
    )
    echo [OK] Python installed.
    echo     Please CLOSE this window and run this script again so PATH is refreshed.
    pause
    exit /b 0
)

for /f "tokens=*" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [OK] Found %PYVER%
echo.

REM --- Install Python dependencies (hardcoded, not from requirements.txt) ---
set "PACKAGES=Pillow customtkinter wand tkinterdnd2"

echo Installing/updating Python packages: %PACKAGES%
python -m pip install --upgrade pip
for %%P in (%PACKAGES%) do (
    echo.
    echo --- Checking %%P ---
    python -c "import %%P" >nul 2>&1
    if errorlevel 1 (
        echo     Not installed - installing %%P ...
        python -m pip install %%P
        if errorlevel 1 (
            echo [ERROR] Failed to install %%P
            pause
            exit /b 1
        )
    ) else (
        echo     Already installed.
    )
)
echo.
echo [OK] All Python dependencies are installed.
echo.

REM --- Check for ImageMagick (required by wand) ---
where magick >nul 2>&1
if errorlevel 1 (
    where convert >nul 2>&1
    if errorlevel 1 (
        echo [!] ImageMagick was not found on PATH.
        echo     Trying to install via winget...
        winget install -e --id ImageMagick.ImageMagick --accept-package-agreements --accept-source-agreements
        if errorlevel 1 (
            echo [ERROR] Could not install ImageMagick automatically.
            echo     Please install it manually from https://imagemagick.org/script/download.php#windows
            pause
            exit /b 1
        )
        echo [OK] ImageMagick installed.
        echo     Please CLOSE this window, open a new one, and run the app.
        pause
        exit /b 0
    )
)
echo [OK] ImageMagick found.
echo.

echo ==========================================
echo   Setup complete! You can run the app with:
echo   python main.py
REM Uncomment if PyInstaller build is used instead:
REM   main.exe
echo ==========================================
pause
