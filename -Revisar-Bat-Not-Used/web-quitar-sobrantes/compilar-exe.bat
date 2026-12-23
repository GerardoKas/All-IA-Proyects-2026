@echo off
setlocal
title Compilar EXE - Web - Quitar sobrantes
cd /d "%~dp0"

set CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe
if not exist "%CSC%" (
    echo ERROR: no se encontro csc.exe ^(.NET Framework^).
    pause
    exit /b 1
)

set ICONOPT=
if exist "web_quitar_sobrantes.ico" set ICONOPT=/win32icon:web_quitar_sobrantes.ico

echo Compilando web_quitar_sobrantes.exe ...
"%CSC%" /nologo /target:winexe /platform:anycpu /optimize+ %ICONOPT% ^
    /out:web_quitar_sobrantes.exe ^
    /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll ^
    /resource:web_quitar_sobrantes.py,web_quitar_sobrantes.py ^
    WebQuitarSobrantesLauncher.cs

if errorlevel 1 (
    echo.
    echo ERROR: la compilacion fallo.
    pause
    exit /b 1
)

echo.
echo OK: web_quitar_sobrantes.exe generado.
echo NOTA: el codigo Python va embebido; el EXE usa el Python instalado en el equipo
echo       ^(no incluye el interprete ni librerias externas^).
echo.
pause
