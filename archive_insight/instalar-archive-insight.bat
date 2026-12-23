@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title ArchiveInsight - Instalador

echo ============================================
echo   ArchiveInsight - Instalador de dependencias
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

REM --- 3. 7-Zip (necesario para indexar comprimidos) ---
echo [3/3] Verificando 7-Zip...
if exist "C:\Program Files\7-Zip\7z.exe" goto :sz_ok
where 7z >nul 2>nul
if not errorlevel 1 goto :sz_ok
echo [..] 7-Zip no encontrado. Intentando instalar con winget...
where winget >nul 2>nul
if not errorlevel 1 winget install --id 7zip.7zip -e --silent --accept-source-agreements --accept-package-agreements
if exist "C:\Program Files\7-Zip\7z.exe" goto :sz_ok
where 7z >nul 2>nul
if not errorlevel 1 goto :sz_ok
echo [AVISO] 7-Zip no encontrado. La app lo necesita para leer comprimidos.
echo          Instalalo de https://www.7-zip.org/
goto :sz_done
:sz_ok
echo [OK] 7-Zip encontrado.
:sz_done
echo.
echo [..] Instalando tkinterdnd2 (drag and drop, opcional)...
%PY% -m pip install tkinterdnd2

echo ============================================
echo   INSTALACION COMPLETADA
echo ============================================
echo.
echo Para ejecutar:
echo   ArchiveInsight.exe / ArchiveInsightBuscador.exe  o  python archive_insight.py / buscar.py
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
