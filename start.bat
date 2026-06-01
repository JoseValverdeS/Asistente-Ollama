@echo off
REM Redireccion: ahora todo se inicia desde start-gui.bat
cd /d "%~dp0"
call start-gui.bat %*
