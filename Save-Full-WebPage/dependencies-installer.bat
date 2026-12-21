@echo off
chcp 65001 >nul
title Instalador de dependencias - Py-Save-Full-WebPage
cd /d "%~dp0"

echo ============================================
echo   Instalando dependencias del proyecto...
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro Python en el PATH.
    echo Instala Python desde https://www.python.org/ marcando "Add Python to PATH".
    pause
    exit /b 1
)

pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ERROR] Fallo la instalacion de dependencias.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Dependencias instaladas correctamente.
echo ============================================
pause
