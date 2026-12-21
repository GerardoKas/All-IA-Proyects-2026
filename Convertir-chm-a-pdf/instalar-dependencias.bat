@echo off
setlocal
cd /d "%~dp0"

echo === Convertir CHM a PDF - dependencias ===
python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python no encontrado en PATH.
  pause
  exit /b 1
)

where 7z >nul 2>&1
if errorlevel 1 (
  echo [AVISO] No se encontro 7z.exe. Instalalo desde https://www.7-zip.org/
)

where wkhtmltopdf >nul 2>&1
if errorlevel 1 (
  echo [AVISO] No se encontro wkhtmltopdf.exe. Instalalo desde https://wkhtmltopdf.org/
)

echo Python OK. No hay dependencias Python externas en requirements.txt.
pause
