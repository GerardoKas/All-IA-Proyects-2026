@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo   Comprimir PDF - Instalador
echo ============================================
echo.

echo [1/1] Instalando dependencias de Python...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: fallo pip install. Verifica que Python este en el PATH.
    pause
    exit /b 1
)
echo Dependencias instaladas.
echo.
echo ============================================
echo   Instalacion completada.
echo ============================================
echo.
echo Para ejecutar:
echo   - Python:   python comprimir_pdf.py
echo   - EXE:      ComprimirPDF.exe
echo.
pause
