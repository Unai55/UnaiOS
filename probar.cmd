@echo off
rem UnaiOS: lanza probar.ps1 con las mismas opciones (por ejemplo: probar -?).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0probar.ps1" %*
if errorlevel 1 (
    echo.
    echo No se ha podido completar. Revisa los mensajes de arriba.
    if "%1"=="" pause
    exit /b 1
)
