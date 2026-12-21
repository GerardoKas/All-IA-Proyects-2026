@echo off
REM ============================================================
REM  dependencies-installer.bat
REM  Instala las dependencias de Python necesarias para el proyecto
REM ============================================================
cd /d "%~dp0"

echo Instalando dependencias de Python...
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro 'python' en el PATH.
    echo         Instala Python 3 desde https://www.python.org/downloads/
    echo         y marca la opcion "Add python.exe to PATH" durante la instalacion.
    pause
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r "%CD%\requirements.txt"

echo.
echo Dependencias instaladas correctamente.
pause
