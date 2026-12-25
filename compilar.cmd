@echo off
rem UnaiOS: lanza compilar.ps1 con las mismas opciones (por ejemplo: compilar -?).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0compilar.ps1" %*
if errorlevel 1 (
    echo.
    echo No se ha podido completar. Revisa los mensajes de arriba.
    if "%1"=="" pause
    exit /b 1
)
