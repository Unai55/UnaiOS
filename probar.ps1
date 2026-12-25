#Requires -Version 5.1

<#
.SYNOPSIS
    Abre UnaiOS en una máquina virtual, en una ventana, sin tocar el equipo.

.DESCRIPTION
    Arranca la imagen ISO con QEMU/KVM dentro del entorno de compilación y la
    muestra en una ventana de Windows (mediante WSLg). Sirve para probar el
    sistema en vivo y también el instalador: la máquina tiene un disco virtual
    propio que se conserva, de modo que tras instalar UnaiOS y reiniciar
    arranca ya el sistema instalado.

    La ventana se abre a 1280x800 y la pantalla de UnaiOS se adapta a ella: si
    la agrandas o la maximizas, el escritorio la sigue.

    No modifica ningún disco real. El disco virtual vive dentro del entorno de
    compilación (carpeta .builder del proyecto).

.PARAMETER Iso
    Imagen que se arranca. Por defecto, la más reciente de la carpeta out.

.PARAMETER Firmware
    uefi (por defecto), bios (equipos antiguos) o seguro (UEFI con arranque seguro).

.PARAMETER Memoria
    Memoria de la máquina virtual en MB. Por defecto 4096.

.PARAMETER Nucleos
    Núcleos de procesador de la máquina virtual. Por defecto 4.

.PARAMETER DiscoGB
    Tamaño del disco virtual cuando se crea. Por defecto 40 GB (solo ocupa lo que se usa).

.PARAMETER DiscoNuevo
    Vacía el disco virtual antes de arrancar (para repetir una instalación desde cero).

.PARAMETER Live
    Arranca desde la imagen aunque el disco virtual ya tenga UnaiOS instalado.

.PARAMETER Grafica
    Tarjeta gráfica simulada: virtio (por defecto, la más fluida) o std (la
    clásica). Con virtio una máquina virtual no vuelve bien de la hibernación,
    así que el instalador no la ofrece: para probarla, usa std.

.PARAMETER Maquina
    Nombre de la máquina virtual; cada nombre tiene su propio disco. Por defecto «prueba».

.EXAMPLE
    .\probar.ps1
    Arranca la imagen en vivo (o el sistema instalado, si ya se instaló en el disco virtual).

.EXAMPLE
    .\probar.ps1 -Firmware seguro -DiscoNuevo
    Prueba desde cero con arranque seguro activado.

.EXAMPLE
    .\probar.ps1 -Maquina hiberna -Firmware bios -Grafica std
    Una máquina aparte para probar el cifrado del disco con hibernación.
#>
[CmdletBinding()]
param(
    [string]$Iso,
    [ValidateSet('uefi', 'bios', 'seguro')][string]$Firmware = 'uefi',
    [ValidateRange(1024, 262144)][int]$Memoria = 4096,
    [ValidateRange(1, 64)][int]$Nucleos = 4,
    [ValidateRange(8, 2000)][int]$DiscoGB = 40,
    [switch]$DiscoNuevo,
    [switch]$Live,
    [ValidateSet('virtio', 'std')][string]$Grafica = 'virtio',
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Maquina = 'prueba',
    [string]$Name = 'UnaiOS-Builder'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\comun.ps1')

Initialize-Builder -Name $Name

# La interfaz gráfica de QEMU no hace falta para compilar: se instala la primera vez que se prueba.
& wsl.exe -d $Name -u root -- sh -c 'qemu-system-x86_64 -display help | grep -qx gtk'
if ($LASTEXITCODE -ne 0) {
    Write-Step 'Instalando la interfaz gráfica de QEMU en el entorno de compilación'
    Invoke-Builder -Name $Name -Command @('env', 'DEBIAN_FRONTEND=noninteractive', 'apt-get', 'install', '-y', '-q', '--no-install-recommends', 'qemu-system-gui')
}

$orden = @('python3', 'tools/vm.py', 'probar', $Maquina,
    '--firmware', $Firmware, '--memoria', "$Memoria", '--nucleos', "$Nucleos", '--disco-gb', "$DiscoGB",
    '--grafica', $Grafica)
if ($Iso) {
    # WSL traduce la ruta de Windows a la del entorno (D:\x.iso -> /mnt/d/x.iso).
    $env:UNAIOS_ISO = (Resolve-Path -LiteralPath $Iso).ProviderPath
    $env:WSLENV = (@($env:WSLENV, 'UNAIOS_ISO/p') | Where-Object { $_ }) -join ':'
}
if ($DiscoNuevo) { $orden += '--disco-nuevo' }
if ($Live) { $orden += '--live' }

Invoke-Builder -Name $Name -Command $orden
