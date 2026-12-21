@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo  PDF Editor - Instalador
echo ============================================
echo.

REM --- 1. Buscar Python ---
set "PY="
call :try_python "py -3"
if defined PY goto :have_python
call :try_python "python"
if defined PY goto :have_python
call :try_python "python3"
if defined PY goto :have_python

REM --- 2. Rutas tipicas de instalacion ---
for %%V in (313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if defined PY goto :have_python

REM --- 3. Instalar con winget ---
echo No se encontro Python. Intentando instalar con winget...
where winget >nul 2>&1
if errorlevel 1 goto :try_download
winget install --id Python.Python.3.13 -e --silent --accept-source-agreements --accept-package-agreements
call :try_python "py -3"
if defined PY goto :have_python
call :try_python "python"
if defined PY goto :have_python
for %%V in (313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if defined PY goto :have_python

REM --- 4. Descargar e instalar Python directamente ---
:try_download
echo Winget no funciono. Descargando instalador de Python...
powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.13.7/python-3.13.7-amd64.exe' -OutFile \"%TEMP%\python-installer.exe\""
if errorlevel 1 goto :no_python
echo Instalando Python (puede tardar unos minutos)...
"%TEMP%\python-installer.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_doc=0
del /Q "%TEMP%\python-installer.exe" >nul 2>&1
call :try_python "py -3"
if defined PY goto :have_python
call :try_python "python"
if defined PY goto :have_python
for %%V in (313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if defined PY goto :have_python
goto :no_python

:have_python
echo Python encontrado: %PY%
%PY% --version
echo.

REM --- 5. Instalar dependencias de Python ---
echo Instalando dependencias...
%PY% -m pip install --upgrade pip
if errorlevel 1 goto :error
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto :error

REM --- 6. Verificar/instalar Poppler (necesario para miniaturas) ---
echo.
echo Verificando Poppler...
if exist "poppler-23.11.0\Library\bin\pdftoppm.exe" goto :poppler_ok

echo No se encontro Poppler. Descargandolo...
powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/oschwartz10612/poppler-windows/releases/download/v23.11.0-0/Release-23.11.0-0.zip' -OutFile \"%TEMP%\poppler.zip\""
if errorlevel 1 goto :poppler_fail
powershell -NoProfile -Command "Expand-Archive -Path \"%TEMP%\poppler.zip\" -DestinationPath \"%TEMP%\poppler_extract\" -Force"
if errorlevel 1 goto :poppler_fail
xcopy /E /I /Y "%TEMP%\poppler_extract\poppler-23.11.0" "poppler-23.11.0" >nul
if errorlevel 1 goto :poppler_fail
del /Q "%TEMP%\poppler.zip" >nul 2>&1
rmdir /S /Q "%TEMP%\poppler_extract" >nul 2>&1
if not exist "poppler-23.11.0\Library\bin\pdftoppm.exe" goto :poppler_fail

:poppler_ok
echo Poppler listo.
goto :done

:poppler_fail
echo.
echo [AVISO] No se pudo instalar Poppler.
echo La app funcionara, pero las miniaturas de paginas no se veran.
echo Instalalo manualmente desde:
echo https://github.com/oschwartz10612/poppler-windows/releases
echo y descomprime la carpeta "poppler-23.11.0" junto a este bat.
goto :done

:done
echo.
echo ============================================
echo  Instalacion completada.
echo  Ya puedes ejecutar "PDF Editor.exe"
echo ============================================
echo.
pause
exit /b 0

:no_python
echo.
echo [ERROR] No se pudo instalar Python automaticamente.
echo Descargalo manualmente: https://www.python.org/downloads/
echo IMPORTANTE: marca "Add python.exe to PATH" al instalar.
goto :finish_fail

:error
echo.
echo [ERROR] Fallo la instalacion de dependencias.
goto :finish_fail

:finish_fail
pause
exit /b 1

REM --- Subrutinas ---

:try_python
set "VER="
%~1 --version >"%TEMP%\pyver.txt" 2>&1
if errorlevel 1 exit /b 0
findstr /I /C:"Python" "%TEMP%\pyver.txt" >nul
if errorlevel 1 exit /b 0
set "PY=%~1"
exit /b 0
