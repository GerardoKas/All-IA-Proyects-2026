@echo off
setlocal EnableDelayedExpansion
title Web to PDF Converter - Instalador

echo ============================================
echo   Web to PDF Converter - Instalador
echo ============================================
echo.

REM --- 1. Verificar / instalar Python ---
where python >nul 2>nul
if %errorlevel%==0 (
    for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
    echo [OK] Python encontrado: %PYVER%
) else (
    echo [..] Python no encontrado. Intentando instalar con winget...
    winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements
    if !errorlevel! neq 0 (
        echo.
        echo [ERROR] No se pudo instalar Python automaticamente.
        echo Descarga e instalalo manualmente desde https://www.python.org/downloads/
        echo IMPORTANTE: marca "Add python.exe to PATH" durante la instalacion.
        pause
        exit /b 1
    )
    echo.
    echo [..] Python instalado. Actualiza el PATH en esta sesion...
    for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
    if not defined PYEXE (
        for /f "delims=" %%i in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
    )
    if defined PYEXE (
        for %%p in ("!PYEXE!") do set "PYDIR=%%~dpp%%~pp"
        set "PATH=!PYDIR!;!PATH!"
        set "PYTHONHOME="
    )
)

REM Verificacion final de python
echo.
python --version >nul 2>nul
if !errorlevel! neq 0 (
    echo [ERROR] Python sigue sin estar disponible en esta sesion.
    echo Cierra esta ventana, abre una nueva y vuelve a ejecutar instalar-dependencias.bat
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [OK] Python listo: %PYVER%

REM --- 2. Instalar dependencias ---
echo.
echo [..] Instalando dependencias de Python...
python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt"
if !errorlevel! neq 0 (
    echo.
    echo [ERROR] Fallo la instalacion de dependencias.
    pause
    exit /b 1
)
echo [OK] Dependencias instaladas.

REM --- 3. Instalar navegador Chromium para Playwright ---
echo.
echo [..] Instalando Chromium para Playwright (puede tardar)...
python -m playwright install chromium
if !errorlevel! neq 0 (
    echo.
    echo [AVISO] Playwright install fallo. Puedes reintentarlo luego con:
    echo        python -m playwright install chromium
)

echo.
echo ============================================
echo   INSTALACION COMPLETADA
echo ============================================
echo.
echo Ya puedes ejecutar WebToPDF.exe
echo.
pause
