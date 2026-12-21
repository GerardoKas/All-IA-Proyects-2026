@echo off
chcp 65001 >nul
title Instalador de dependencias - Visor JSON

echo ============================================
echo   Instalador de dependencias - Visor JSON
echo ============================================
echo.

REM Verificar que Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    echo.
    echo Descargalo desde: https://www.python.org/downloads/
    echo IMPORTANTE: marca "Add Python to PATH" durante la instalacion.
    echo.
    pause
    exit /b 1
)

echo [OK] Python detectado:
python --version
echo.

REM Verificar tkinter (incluido por defecto, pero puede faltar en Linux)
python -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo [AVISO] tkinter no esta disponible.
    echo En Linux instálalo con:
    echo    sudo apt install python3-tk
    echo.
) else (
    echo [OK] tkinter disponible.
)
echo.

REM Instalar dependencias desde requirements.txt
if exist requirements.txt (
    echo Instalando dependencias desde requirements.txt...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Fallo la instalacion de dependencias.
        pause
        exit /b 1
    )
    echo [OK] Dependencias instaladas.
) else (
    echo [INFO] No se encontro requirements.txt, no hay nada que instalar.
)
echo.
echo ============================================
echo   Instalacion completada.
echo   Ejecuta: python json_viewer.py
pause
