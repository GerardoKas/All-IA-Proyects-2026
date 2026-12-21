@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo   Compresor de Video - Instalador
echo ============================================
echo.

REM ---- 1. Dependencias Python ----
echo [1/3] Instalando dependencias de Python...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: fallo pip install. Verifica que Python este en el PATH.
    pause
    exit /b 1
)
echo Dependencias Python instaladas.
echo.

REM ---- 2. Verificar ffmpeg/ffprobe en el PATH ----
echo [2/3] Verificando ffmpeg...
where ffmpeg >nul 2>nul
set "FFMPEG_PATH=!errorlevel!"
where ffprobe >nul 2>nul
if !errorlevel! neq 0 set "FFMPEG_PATH=1"

if "!FFMPEG_PATH!"=="0" (
    echo ffmpeg y ffprobe encontrados en el PATH.
    goto :ffmpeg_ok
)

REM ---- 3. Descargar ffmpeg (build essentials de gyan.dev) ----
echo ffmpeg no encontrado. Descargando build essentials...
set "FFMPEG_ZIP=%TEMP%\ffmpeg-essentials.zip"
set "FFMPEG_DIR=%~dp0ffmpeg"

curl.exe -L --fail -o "!FFMPEG_ZIP!" "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
if errorlevel 1 (
    echo curl fallo, probando con PowerShell...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile '!FFMPEG_ZIP!'"
    if errorlevel 1 (
        echo ERROR: no se pudo descargar ffmpeg.
        echo Descargalo manualmente de https://ffmpeg.org/download.html
        pause
        exit /b 1
    )
)

if exist "!FFMPEG_DIR!" rmdir /s /q "!FFMPEG_DIR!"
mkdir "!FFMPEG_DIR!"
tar.exe -xf "!FFMPEG_ZIP!" -C "!FFMPEG_DIR!"
if errorlevel 1 (
    echo ERROR: no se pudo extraer el zip de ffmpeg.
    pause
    exit /b 1
)

REM Mover la carpeta bin del build a ffmpeg\bin
for /d %%D in ("!FFMPEG_DIR!\*") do (
    if exist "%%~D\bin\ffmpeg.exe" (
        move "%%~D\bin" "!FFMPEG_DIR!\bin" >nul
        goto :bin_movido
    )
)
:bin_movido
if not exist "!FFMPEG_DIR!\bin\ffmpeg.exe" (
    echo ERROR: ffmpeg.exe no encontrado tras la extraccion.
    echo Revisa la carpeta ffmpeg\ por si el build tiene otra estructura.
    pause
    exit /b 1
)
del /q "!FFMPEG_ZIP!" >nul 2>nul
echo ffmpeg instalado en ffmpeg\bin

:ffmpeg_ok
echo.
echo ============================================
echo   Instalacion completada.
echo ============================================
echo.
echo Para ejecutar:
echo   - Python:   python compresor_video.py
echo   - EXE:      CompresorVideo.exe
echo.
pause
