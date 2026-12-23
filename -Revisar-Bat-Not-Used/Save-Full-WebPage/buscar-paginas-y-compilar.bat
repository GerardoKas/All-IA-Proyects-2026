@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Procesar paginas guardadas

rem ============================================================
rem  Busca en una carpeta las subcarpetas que terminan en
rem  "_files" o "_archivos" (tipicas de paginas guardadas),
rem  localiza el .htm/.html correspondiente y lo procesa con
rem  save_webpage.py incrustando todos sus recursos.
rem
rem  Al final pregunta si enviar los archivos originales
rem  a la PAPELERA (la carpeta _files/_archivos y el .htm/.html).
rem
rem  Uso:
rem      abrir_paginas_guardadas.bat [carpeta]
rem  Si no se indica carpeta, se pide por teclado; si se deja
rem  vacio, se usa el directorio actual.
rem ============================================================

rem ------ Configuracion ------
set "SCRIPTPY=%~dp0save_webpage.py"
set "SUFIJO=-Compilado"
set "FLAGS=--keep-date --same-name"
rem ----------------------------

rem Si se paso la carpeta como parametro, no mostrar aviso ni pedirla
set "RAIZ=%~1"
if not "!RAIZ!"=="" goto :carpeta_dada

echo.
echo ============================================================
echo   AVISO - Que va a hacer este script:
echo.
echo   1. Te pedira la carpeta base y buscara en ella todas
echo      las subcarpetas que terminan en "_files" o "_archivos".
echo   2. Para cada una, localizara el archivo .htm/.html
echo      correspondiente y generara una version compilada:
echo      ^> mismo nombre + sufijo "%SUFIJO%" (ej. pagina%SUFIJO%.htm)
echo      ^> con TODO el contenido incrustado en un solo archivo
echo      ^> conservando la fecha del archivo original.
echo   3. Al terminar, PREGUNTARA si deseas enviar a la PAPELERA
echo      los archivos originales (la carpeta _files/_archivos
echo      y el .htm/.html). Solo envia a la Papelera lo que se
echo      proceso correctamente, y solo si respondes "s".
echo      Los archivos compilados NO se tocan.
echo ============================================================
echo.
pause

echo.
:pedir_carpeta
set /p RAIZ="Introduce la carpeta base donde buscar los archivos: "
if "!RAIZ!"=="" set "RAIZ=%CD%"

:carpeta_dada
rem Quitar comillas si el usuario las escribio (%%~R las elimina)
if not "!RAIZ!"=="" (
    for /f "delims=" %%R in ("!RAIZ!") do set "RAIZ=%%~R"
)

rem Quitar espacios al principio/final que pueda traer la ruta
if not "!RAIZ!"=="" (
    if /i "!RAIZ:~-1!"==" " set "RAIZ=!RAIZ:~0,-1!"
    if /i "!RAIZ:~-1!"==" " set "RAIZ=!RAIZ:~0,-1!"
    if /i "!RAIZ:~-1!"==" " set "RAIZ=!RAIZ:~0,-1!"
    if /i "!RAIZ:~0,1!"==" " set "RAIZ=!RAIZ:~1!"
)

if "!RAIZ!"=="" set "RAIZ=%CD%"
if not exist "!RAIZ!\" (
    echo [ERROR] No existe la carpeta: !RAIZ!
    pause
    exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro Python en el PATH.
    pause
    exit /b 1
)

if not exist "%SCRIPTPY%" (
    echo [ERROR] No se encontro el script: %SCRIPTPY%
    pause
    exit /b 1
)

set "LISTA=%TEMP%\paginas_guardadas_borrar.txt"
del "%LISTA%" >nul 2>&1

set "ENCONTRADOS=0"
set "PROCESADOS=0"
set "FALLIDOS=0"

echo Buscando carpetas *_files / *_archivos en:
echo   %RAIZ%
echo.

for /f "usebackq delims=" %%D in (`dir /s /b /ad "!RAIZ!\*_files" "!RAIZ!\*_archivos" 2^>nul`) do (
    set "CARPETA=%%~nxD"
    set "CARPETA_COMPLETA=%%D"
    set "PADRE=%%~dpD"
    set "BASE="

    rem Quitar el sufijo "_files" o "_archivos" del nombre de carpeta
    if /i "!CARPETA:~-6!"=="_files"    set "BASE=!CARPETA:~0,-6!"
    if /i "!CARPETA:~-9!"=="_archivos" set "BASE=!CARPETA:~0,-9!"

    if not defined BASE (
        echo [AVISO] No se pudo interpretar la carpeta: %%D
    ) else (
        set "ORIG="
        set "EXT="

        rem Buscar el .htm / .html correspondiente en la misma carpeta padre
        for %%E in (htm html) do (
            if not defined ORIG if exist "!PADRE!!BASE!.%%E" (
                set "ORIG=!PADRE!!BASE!.%%E"
                set "EXT=.%%E"
            )
        )

        if not defined ORIG (
            echo [AVISO] Sin archivo .htm/.html para: !PADRE!!BASE!
        ) else (
            set /a ENCONTRADOS+=1
            echo.
            echo Procesando: !ORIG!
            echo   salida: !PADRE!!BASE!%SUFIJO%!EXT!
            python "!SCRIPTPY!" !FLAGS! --suffix "%SUFIJO%" "!ORIG!" "!PADRE!!BASE!!EXT!"
            if errorlevel 1 (
                set /a FALLIDOS+=1
                echo [ERROR] Fallo al procesar: !ORIG!
            ) else (
                set /a PROCESADOS+=1
                rem Guardar carpeta y archivo original para la Papelera
                (echo !CARPETA_COMPLETA!^|!ORIG!)>>"!LISTA!"
            )
        )
    )
)

echo.
echo ============================================
echo   Carpetas encontradas : %ENCONTRADOS%
echo   Procesados OK        : %PROCESADOS%
echo   Fallidos              : %FALLIDOS%
echo ============================================

rem ------ Envio opcional de originales a la Papelera ------
if not exist "%LISTA%" goto :fin

set /p BORRAR="Enviar los archivos originales a la PAPELERA (carpetas _files/_archivos y .htm/.html)? [s/N]: "
set "BORRAR=!BORRAR: =!"
if /i not "!BORRAR!"=="s" goto :fin

echo.
echo Enviando originales a la PAPELERA de reciclaje...
powershell -NoProfile -Command "Add-Type -AssemblyName Microsoft.VisualBasic; Get-Content '%LISTA%' | ForEach-Object { $p = $_.Split('|'); if (Test-Path $p[0]) { [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($p[0], 'OnlyErrorDialogs', 'SendToRecycleBin'); Write-Host ('  Carpeta -> Papelera: ' + $p[0]) }; if (Test-Path $p[1]) { [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($p[1], 'OnlyErrorDialogs', 'SendToRecycleBin'); Write-Host ('  Archivo -> Papelera: ' + $p[1]) } }"
echo   Listo.

:fin
del "%LISTA%" >nul 2>&1
echo.
pause
