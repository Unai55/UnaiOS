@echo off
rem UnaiOS: lanza grabar-usb.ps1 con las mismas opciones (por ejemplo: grabar-usb -?).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0grabar-usb.ps1" %*
if errorlevel 1 (
    echo.
    echo No se ha podido completar. Revisa los mensajes de arriba.
    if "%1"=="" pause
    exit /b 1
)
