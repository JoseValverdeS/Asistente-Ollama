@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================================
echo   Instalacion de Jarvis - asistente de IA local
echo ============================================================
echo.

REM ---- Detectar Python valido ----
set "PY_CMD="

py -3 -c "import venv" >nul 2>&1
if not errorlevel 1 goto use_py

python -c "import venv" >nul 2>&1
if not errorlevel 1 goto use_python

echo [ERROR] No encontre un Python valido con el modulo venv.
echo.
echo Posibles causas:
echo   1. Python no esta instalado. Bajalo de https://www.python.org/downloads/
echo      y durante la instalacion marca "Add Python to PATH".
echo   2. Tienes un Python embebido de pgAdmin, Krita, Blender, etc. primero
echo      en el PATH. Reinstala Python oficial y marca "Add to PATH".
echo.
pause
exit /b 1

:use_py
set "PY_CMD=py -3"
echo [OK] Python detectado via py -3
py -3 --version
goto have_python

:use_python
set "PY_CMD=python"
echo [OK] Python detectado via python
python --version
goto have_python

:have_python

REM ---- Verificar Ollama ----
ollama --version >nul 2>&1
if errorlevel 1 goto no_ollama
echo [OK] Ollama detectado.
ollama --version
goto ollama_ok

:no_ollama
echo.
echo [ADVERTENCIA] Ollama no esta instalado.
echo Descargalo desde https://ollama.com/download/windows
echo Luego ejecuta: ollama pull llama3.1:8b
echo.

:ollama_ok

REM ---- Crear venv ----
if exist venv goto venv_ready

echo.
echo Creando entorno virtual con: !PY_CMD!
!PY_CMD! -m venv venv
if errorlevel 1 goto venv_fail
goto venv_ready

:venv_fail
echo [ERROR] No se pudo crear el entorno virtual.
pause
exit /b 1

:venv_ready

echo.
echo Activando entorno virtual e instalando dependencias...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 goto deps_fail
goto deps_ok

:deps_fail
echo [ERROR] Fallo la instalacion de dependencias.
pause
exit /b 1

:deps_ok

echo.
echo ============================================================
echo   Instalacion completada con exito.
echo ============================================================
echo.
echo Siguiente paso: descargar el modelo en Ollama solo la primera vez:
echo    ollama pull llama3.1:8b
echo.
echo Para iniciar Jarvis ejecuta: start.bat
echo.
pause
endlocal
