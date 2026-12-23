@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title PDF Editor - Instalador

echo ============================================
echo   PDF Editor - Instalador de dependencias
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

REM --- 3. Poppler (necesario para miniaturas de paginas) ---
echo [3/3] Verificando Poppler...
if exist "poppler-23.11.0\Library\bin\pdftoppm.exe" goto :poppler_ok
echo [..] Poppler no encontrado. Descargando...
powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/oschwartz10612/poppler-windows/releases/download/v23.11.0-0/Release-23.11.0-0.zip' -OutFile \"%TEMP%\poppler.zip\""
powershell -NoProfile -Command "Expand-Archive -Path \"%TEMP%\poppler.zip\" -DestinationPath \"%TEMP%\poppler_extract\" -Force"
xcopy /E /I /Y "%TEMP%\poppler_extract\poppler-23.11.0" "poppler-23.11.0" >nul
del /Q "%TEMP%\poppler.zip" >nul 2>&1
rmdir /S /Q "%TEMP%\poppler_extract" >nul 2>&1
if exist "poppler-23.11.0\Library\bin\pdftoppm.exe" goto :poppler_ok
echo [AVISO] No se pudo instalar Poppler. La app funcionara, pero las
echo          miniaturas de paginas no se veran. Descarga manual:
echo          https://github.com/oschwartz10612/poppler-windows/releases
goto :poppler_done
:poppler_ok
echo [OK] Poppler listo.
:poppler_done
echo.
echo Nota: el OCR usa Windows.Media.Ocr (solo Windows 10/11).
echo.

echo ============================================
echo   INSTALACION COMPLETADA
echo ============================================
echo.
echo Para ejecutar:
echo   PDF Editor.exe  o  python pdf_editor.py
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
