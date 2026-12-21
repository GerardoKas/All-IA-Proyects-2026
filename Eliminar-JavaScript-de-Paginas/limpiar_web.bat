@echo off
REM ============================================================
REM  limpiar_web.bat
REM  Busca todos los archivos .html / .htm dentro de un directorio
REM  (por defecto la carpeta donde esta este .bat) y les quita el
REM  JavaScript con remove_js.py
REM
REM  Uso:
REM    limpiar_web.bat                  -> procesa la carpeta actual
REM    limpiar_web.bat "C:\ruta\sitio"  -> procesa el directorio indicado
REM ============================================================
setlocal
cd /d "%~dp0"

REM Directorio a procesar: primer argumento o, si no hay, la carpeta del .bat
set "DIR=%~1"
if "%DIR%"=="" set "DIR=%CD%"
if not exist "%DIR%" (
    echo [ERROR] No existe el directorio: %DIR%
    pause
    exit /b 1
)

REM Comprobar que Python esta disponible
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro 'python' en el PATH.
    echo         Ejecuta primero dependencies-installer.bat o instala Python.
    pause
    exit /b 1
)

echo Buscando archivos .html / .htm en: %DIR%
echo.

python "%CD%\remove_js.py" --in-place --recursivo "%DIR%"

echo.
echo ============================================================
echo  Proceso finalizado.
echo ============================================================
pause
