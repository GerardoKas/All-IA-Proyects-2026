@echo off
REM ============================================================
REM Script para instalar Python y dependencias del proyecto
REM (usa las librerias del sistema, sin entorno virtual)
REM ============================================================

cd /d "%~dp0"

REM ---- Paso 1: verificar si Python esta instalado ----
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    echo Descargalo desde https://www.python.org/downloads/
    echo IMPORTANTE: marca "Add python.exe to PATH" al instalar.
    pause
    exit /b 1
)

echo Python encontrado:
python --version
echo.

REM ---- Paso 2: instalar dependencias en el sistema ----
if exist requirements.txt (
    echo Instalando dependencias de requirements.txt ...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] Fallo la instalacion de dependencias.
        pause
        exit /b 1
    )
) else (
    echo [AVISO] No se encontro requirements.txt; instalando dependencias principales...
    pip install PyQt5 PyQtWebEngine
)

echo.
echo ============================================================
echo  INSTALACION COMPLETADA
echo ============================================================
echo Ya puedes ejecutar la aplicacion con:
echo   python calendar_qt_renewed.py
echo ============================================================
pause
