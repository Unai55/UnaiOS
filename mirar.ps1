#Requires -Version 5.1

<#
.SYNOPSIS
    Enseña en una ventana, sin poder tocarla, la máquina virtual de pruebas que esté en marcha.

.DESCRIPTION
    Las pruebas automáticas de UnaiOS (tools/vm.py) usan máquinas virtuales sin
    ventana. Esta orden abre un visor que muestra su pantalla en directo: solo
    mira (no envía ratón ni teclado) y cerrarlo no afecta a la máquina. Si no
    se indica ninguna, sigue a la última que haya arrancado, de modo que sirve
    para ver una tanda de pruebas entera.

    Para usar UnaiOS a mano en una máquina virtual, la orden es probar.cmd.

.PARAMETER Maquina
    Nombre de la máquina que se quiere ver. Por defecto, la última en arrancar.

.PARAMETER Intervalo
    Segundos entre una imagen y la siguiente (de 0.2 a 10). Por defecto 0.7.

.EXAMPLE
    .\mirar.ps1
    Abre el visor y sigue a la máquina de pruebas que esté en marcha.

.EXAMPLE
    .\mirar.ps1 -Maquina prueba -Intervalo 0.3
    Mira una máquina concreta, con la imagen más fluida.
#>
[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]*$')][string]$Maquina = '',
    [ValidateRange(0.2, 10)][double]$Intervalo = 0.7,
    [string]$Name = 'UnaiOS-Builder'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\comun.ps1')

$orden = @('python3', 'tools/vm.py', 'mirar')
if ($Maquina) { $orden += $Maquina }
$orden += @('--intervalo', $Intervalo.ToString([Globalization.CultureInfo]::InvariantCulture))

Invoke-Builder -Name $Name -Command $orden
