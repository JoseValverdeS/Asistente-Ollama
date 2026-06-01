@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================================
echo   Construyendo Jarvis.exe con PyInstaller
echo ============================================================
echo.

if not exist venv\Scripts\activate.bat (
    echo [ERROR] No encuentro el entorno virtual.
    echo Ejecuta primero install.bat
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

REM Verifica pyinstaller; si falta, lo instala
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Instalando PyInstaller...
    python -m pip install --upgrade pip
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar PyInstaller.
        pause
        exit /b 1
    )
)

REM Limpia builds anteriores
if exist build rmdir /s /q build
if exist dist\Jarvis rmdir /s /q dist\Jarvis

echo.
echo Empezando build (puede tardar 3-5 minutos)...
echo.

pyinstaller Jarvis.spec --clean --noconfirm
if errorlevel 1 (
    echo.
    echo [ERROR] El build fallo. Revisa el log arriba.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Build completado.
echo ============================================================
echo.
echo Ejecutable en:  dist\Jarvis\Jarvis.exe
echo Tamaño total:   (carpeta Jarvis con DLLs)
echo.
echo Para distribuirlo, comprime la carpeta "dist\Jarvis" en zip
echo y mandala. El usuario solo necesita:
echo   - Ollama instalado (https://ollama.com/download/windows)
echo   - Modelo descargado: ollama pull llama3.2:3b
echo.
echo NOTA: el .exe descargara los modelos de Whisper en su primera
echo ejecucion (~250 MB) y los cacheara en %%USERPROFILE%%\.cache.
echo.
pause
endlocal
