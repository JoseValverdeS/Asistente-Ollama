@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

if not exist venv\Scripts\activate.bat (
    echo [ERROR] No encuentro el entorno virtual.
    echo Ejecuta primero install.bat
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

REM Verifica que customtkinter este instalado; si no, lo instala
python -c "import customtkinter" >nul 2>&1
if errorlevel 1 (
    echo customtkinter no esta instalado. Instalando...
    python -m pip install customtkinter
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar customtkinter.
        pause
        exit /b 1
    )
)

REM Verifica pynput tambien (lo usa el modo PTT pero por si acaso)
python -c "import pynput" >nul 2>&1
if errorlevel 1 (
    echo pynput no esta instalado. Instalando...
    python -m pip install pynput
)

REM Asegurar que ollama este corriendo
tasklist /FI "IMAGENAME eq ollama.exe" 2>nul | find /I "ollama.exe" >nul
if errorlevel 1 (
    echo Iniciando servidor de Ollama en segundo plano...
    start "" /b ollama serve
    timeout /t 3 /nobreak >nul
)

REM Lanza la GUI con python.exe (consola visible para ver errores).
REM Una vez que confirmes que todo va bien, edita esta linea y cambia
REM "python" por "pythonw" para arrancar sin ventana de consola detras.
python gui.py
if errorlevel 1 (
    echo.
    echo [ERROR] La GUI termino con errores. Revisa el log de arriba.
    pause
)
endlocal
