@echo off
setlocal
cd /d "%~dp0"
title ArchiveInsight
chcp 65001 >nul <nul
set "PYTHONIOENCODING=utf-8"

rem --- Localizar Python ---
where python >nul 2>nul <nul
if errorlevel 1 goto :try_py_launcher
set "PYTHON_EXE=python"
goto :python_ready

:try_py_launcher
where py >nul 2>nul <nul
if errorlevel 1 goto :no_python
set "PYTHON_EXE=py"

:python_ready

:menu
cls
echo ================================================
echo            ArchiveInsight
echo ================================================
echo   1) Interfaz grafica (escanear + buscar)
echo   2) Buscador grafico
echo   3) Salir
echo ================================================
set /p "OPCION=Elige una opcion [1-3]: "
if "%OPCION%"=="1" goto :gui
if "%OPCION%"=="2" goto :buscar
if "%OPCION%"=="3" goto :end
echo Opcion no valida.
goto :menu

rem ============================ GUI =============================
:gui
"%PYTHON_EXE%" gui.py
if errorlevel 1 echo Error al abrir la interfaz grafica.
goto :menu

rem =========================== BUSCAR ===========================
:buscar
"%PYTHON_EXE%" buscar.py
if errorlevel 1 echo Error al abrir el buscador.
goto :menu

rem ============================ FIN =============================
:end
endlocal
exit /b

:no_python
echo No se encontro Python en el PATH.
echo Instala Python 3 y vuelve a intentarlo.
pause
exit /b
