@echo off
REM ============================================================
REM  Instalador del Navegador Web (PyQt5)
REM  - Verifica/instala Python
REM  - Instala las dependencias de requirements.txt
REM ============================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo   Instalador - Navegador Web
echo ============================================
echo.

REM ---------- 1. Verificar Python ----------
echo [1/3] Verificando Python...

set "PY_CMD="

where python >nul 2>&1
if %errorlevel%==0 (
    for /f "tokens=2" %%v in ('python --version 2^>^&1') do set "PYVER=%%v"
    echo        Python encontrado: !PYVER!
    set "PY_CMD=python"
    goto :python_ok
)

where py >nul 2>&1
if %errorlevel%==0 (
    for /f "tokens=2" %%v in ('py --version 2^>^&1') do set "PYVER=%%v"
    echo        Python encontrado (py launcher): !PYVER!
    set "PY_CMD=py"
    goto :python_ok
)

REM ---------- 2. Instalar Python con winget ----------
echo.
echo        Python no encontrado. Instalando con winget...
echo.

where winget >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] winget no esta disponible en este sistema.
    echo.
    echo Instala Python manualmente desde:
    echo     https://www.python.org/downloads/
    echo
echo Marcar "Add python.exe to PATH" durante la instalacion.
    echo.
    pause
    exit /b 1
)

echo Instalando Python 3.12 via winget...
winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] No se pudo instalar Python con winget.
    echo Intentalo manualmente desde https://www.python.org/downloads/
    echo y vuelve a ejecutar este script.
    echo.
    pause
    exit /b 1
)

echo.
echo Python instalado. Reinicia este script para continuar
echo o abre una nueva ventana de terminal.
echo.
pause
exit /b 0

:python_ok
echo.

REM ---------- 3. Verificar pip ----------
echo [2/3] Verificando pip...
%PY_CMD% -m pip --version >nul 2>&1
if %errorlevel% neq 0 (
    echo        pip no encontrado, instalando...
    %PY_CMD% -m ensurepip --upgrade
    %PY_CMD% -m pip install --upgrade pip
)
for /f "tokens=2" %%v in ('%PY_CMD% -m pip --version 2^>^&1') do echo        pip: %%v

REM ---------- 4. Instalar dependencias ----------
echo.
echo [3/3] Instalando dependencias desde requirements.txt...
echo.
%PY_CMD% -m pip install --upgrade pip
%PY_CMD% -m pip install -r requirements.txt

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Error al instalar las dependencias.
    echo Revisa el mensaje anterior e intentalo de nuevo.
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Instalacion completada correctamente.
echo ============================================
echo.
echo Para iniciar el navegador ejecuta:
echo     run.bat
echo     o:  python browser.py
echo.
pause
