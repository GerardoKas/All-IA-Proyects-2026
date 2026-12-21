@echo off
setlocal
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python no encontrado en PATH.
  pause
  exit /b 1
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Fallo pip install.
  pause
  exit /b 1
)
echo Dependencias instaladas. Ejecuta YouTubeDownloader.exe o python youtube_downloader_gui.py.
echo Recomendado: FFmpeg en PATH y Node.js para challenges de YouTube.
pause
