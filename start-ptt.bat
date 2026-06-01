@echo off
REM Redireccion: PTT ya esta dentro de la GUI (F9 global).
cd /d "%~dp0"
call start-gui.bat %*
