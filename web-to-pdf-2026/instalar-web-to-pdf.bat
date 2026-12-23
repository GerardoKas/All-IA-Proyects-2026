@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Web to PDF Converter - Instalador

echo ============================================
echo   Web to PDF Converter - Instalador de dependencias
echo ============================================
echo.

REM --- 1. Localizar Python (py -3, python, rutas tipicas, winget) ---
set "PY="
call :try_python "py -3"
if defined PY goto :have_python
call :try_python "python"
if defined PY goto :have_python
call :try_python "python3"
if defined PY goto :have_python
for %%V in (313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if defined PY goto :have_python

echo No se encontro Python. Intentando instalar con winget...
where winget >nul 2>&1
if not errorlevel 1 (
    winget install --id Python.Python.3.13 -e --silent --accept-source-agreements --accept-package-agreements
    call :try_python "py -3"
    if defined PY goto :have_python
    call :try_python "python"
    if defined PY goto :have_python
    for %%V in (313 312 311 310 39) do (
        if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
    )
    if defined PY goto :have_python
)

echo [ERROR] No se pudo encontrar ni instalar Python.
echo Descargalo manualmente de https://www.python.org/downloads/
echo y marca "Add python.exe to PATH" durante la instalacion.
pause
exit /b 1

:have_python
echo [OK] Python encontrado:
%PY% --version
echo.

REM --- 2. Dependencias Python (pip + requirements.txt) ---
echo [..] Instalando dependencias de Python...
%PY% -m pip install --upgrade pip
if errorlevel 1 goto :pip_fail
if exist requirements.txt (
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 goto :pip_fail
)
echo [OK] Dependencias de Python instaladas.
echo.

REM --- 3. Chromium para Playwright ---
echo [3/3] Instalando Chromium para Playwright (puede tardar)...
%PY% -m playwright install chromium
if errorlevel 1 (
    echo [AVISO] playwright install fallo. Reintenta luego con:
    echo          python -m playwright install chromium
)
echo.

echo ============================================
echo   INSTALACION COMPLETADA
echo ============================================
echo.
echo Para ejecutar:
echo   WebToPDF.exe  o  python web_to_pdf.py
echo.
pause
exit /b 0

:pip_fail
echo.
echo [ERROR] Fallo la instalacion de dependencias Python (pip).
pause
exit /b 1

REM --- Subrutina: detecta un comando Python (%1 = comando, admite espacios) ---
:try_python
set "VERFILE=%TEMP%\pyver_%RANDOM%%RANDOM%.txt"
%~1 --version >"!VERFILE!" 2>&1
if errorlevel 1 exit /b 0
findstr /I /C:"Python" "!VERFILE!" >nul
if errorlevel 1 exit /b 0
set "PY=%~1"
del /Q "!VERFILE!" >nul 2>&1
exit /b 0
