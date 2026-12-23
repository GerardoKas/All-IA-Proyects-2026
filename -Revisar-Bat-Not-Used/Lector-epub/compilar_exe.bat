@echo off
title Compilar EXE - My EPUB Reader By GCM

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0compilar_exe.ps1"

if errorlevel 1 (
    echo.
    echo ERROR: la compilacion fallo.
    pause
    exit /b 1
)

echo.
echo NOTA: el codigo Python va embebido en el EXE. En la primera ejecucion
echo se extrae epub_reader.py junto al EXE si no existe. El EXE usa el
echo Python instalado en el equipo (no incluye el intérprete).
echo.
pause
