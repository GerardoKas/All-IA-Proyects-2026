@echo off
cd /d "%~dp0"
echo Instalando dependencias de ArchiveInsight...
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo pip no esta disponible o fallo. Verifica que Python este en el PATH.
    pause
    exit /b 1
)
echo.
echo Dependencias instaladas.
pause
