@echo off
setlocal
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python no encontrado en PATH.
  pause
  exit /b 1
)
echo No hay dependencias externas. Ejecuta FileCompare.exe / DirectoryCompare.exe o los scripts .py.
pause
