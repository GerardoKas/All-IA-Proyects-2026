@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
title Instalar Python

REM ---- Verificar si Python ya esta instalado ----
set "PYOK="

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 --version >nul 2>&1 && set "PYOK=1"
)

if not defined PYOK (
    python --version 2>nul | findstr /b "Python" >nul && set "PYOK=1"
)

if defined PYOK (
    echo Python ya esta instalado:
    py -3 --version 2>nul || python --version
    echo.
    pause
    exit /b 0
)

echo Python no encontrado. Iniciando instalacion...
echo.

REM ---- Opcion 1: winget (Windows 10/11) ----
where winget >nul 2>&1
if %errorlevel%==0 (
    echo Instalando Python con winget...
    winget install -e --id Python.Python.3 --silent --accept-package-agreements --accept-source-agreements
    if !errorlevel! equ 0 goto :verify
    echo winget fallo, se intentara descarga directa.
    echo.
)

REM ---- Opcion 2: descarga directa desde python.org ----
echo Detectando ultima version de Python...
for /f "usebackq delims=" %%v in (`powershell -NoProfile -Command "(Invoke-RestMethod 'https://www.python.org/api/v2/downloads/release/?is_published=true').name -replace 'Python ',''"`) do set "PYVER=%%v"

if not defined PYVER (
    echo No se pudo detectar la ultima version. Descarga manual:
    echo https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Ultima version: %PYVER%
set "URL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe"
set "OUT=%TEMP%\python-%PYVER%-amd64.exe"

echo Descargando %URL% ...
powershell -NoProfile -Command "Invoke-WebRequest -Uri '%URL%' -OutFile '%OUT%'"
if errorlevel 1 (
    echo Error al descargar. Intenta de nuevo o descarga manualmente:
    echo %URL%
    pause
    exit /b 1
)

echo Instalando Python %PYVER% ^(modo silencioso, solo para este usuario^)...
"%OUT%" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=1

:verify
echo.
echo Verificando instalacion...
set "PYOK="
py -3 --version >nul 2>&1 && set "PYOK=1"
if not defined PYOK (
    python --version 2>nul | findstr /b "Python" >nul && set "PYOK=1"
)

if defined PYOK (
    echo.
    echo Python instalado correctamente:
    py -3 --version 2>nul || python --version
) else (
    echo.
    echo La instalacion parece no haber completado. Revisa e intenta de nuevo.
)

echo.
pause
