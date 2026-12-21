@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "FAILED="

echo ============================================
echo  Instalador de dependencias - Py-Lector-Hex
echo ============================================
echo.

REM ---------- Python + pip ----------
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro Python en el PATH.
    echo Instala Python 3 desde https://www.python.org/ y marca "Add python.exe to PATH".
    pause
    exit /b 1
)

set "PYVER="
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set "PYVER=%%v"
echo [OK] Python detectado: %PYVER%

python -m pip --version >nul 2>nul
if errorlevel 1 (
    echo [INFO] Instalando pip...
    python -m ensurepip --upgrade
)

echo.
echo [*] Instalando dependencias de Python desde requirements.txt...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Fallo la instalacion de pip.
    pause
    exit /b 1
)
echo [OK] Dependencias de Python instaladas.

REM ---------- Compilador C# (csc.exe) ----------
echo.
set "CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if exist "%CSC%" (
    echo [*] Recreando VisorHexadecimal.exe con csc.exe...
    "%CSC%" /nologo /target:winexe /platform:anycpu /out:VisorHexadecimal.exe /win32icon:icono-lector-hexaxedecimal.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll HexViewer.cs
    if errorlevel 1 ( set "FAILED=1" ) else ( echo [OK] VisorHexadecimal.exe compilado. )
) else (
    echo [AVISO] No se encontro csc.exe en %CSC% - se omite la compilacion C#.
)

REM ---------- Compilador C (gcc + windres) ----------
echo.
set "GCCOK="
set "RESOK="
set "HASGCC="
where gcc >nul 2>nul
if not errorlevel 1 set "GCCOK=1"
where windres >nul 2>nul
if not errorlevel 1 set "RESOK=1"
if defined GCCOK if defined RESOK set "HASGCC=1"

if defined HASGCC echo [*] Recreando VisorHexadecimalC.exe con gcc...
if defined HASGCC windres -i hexviewer.rc -o hexviewer_res.o -O coff
if defined HASGCC if errorlevel 1 set "FAILED=1"
if defined HASGCC if not defined FAILED gcc -O2 -o VisorHexadecimalC.exe hexviewer.c hexviewer_res.o -mwindows -luser32 -lgdi32 -lcomdlg32
if defined HASGCC if not defined FAILED if errorlevel 1 set "FAILED=1"
if defined HASGCC if not defined FAILED echo [OK] VisorHexadecimalC.exe compilado.
if not defined HASGCC echo [AVISO] No se encontro gcc/windres - se omite la compilacion C.
if not defined HASGCC echo          Instala MinGW ^(p. ej. Strawberry Perl o MSYS2^) para compilar la version C.

if defined FAILED (
    echo.
    echo [ERROR] Ocurrio un error durante la compilacion.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  Todo listo. Puedes ejecutar:
echo    python hexviewer.py
echo    VisorHexadecimal.exe
echo    VisorHexadecimalC.exe
echo ============================================
pause
exit /b 0
