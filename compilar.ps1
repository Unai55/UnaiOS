#Requires -Version 5.1

<#
.SYNOPSIS
    Compila la imagen ISO de UnaiOS desde Windows.

.DESCRIPTION
    La primera vez crea el entorno de compilación: una distro WSL2 aislada
    («UnaiOS-Builder») cuyo disco vive en la carpeta .builder del proyecto.
    Después compila dentro de ella la imagen y la deja en
    out\unaios-<versión>-amd64.iso, junto a su suma SHA-256.

    Necesita WSL2 (wsl --install), conexión a Internet y unos 30 GB libres en
    la unidad del proyecto. La primera compilación descarga unos 3 GB de
    paquetes de Debian; las siguientes los reutilizan.

.PARAMETER Rapido
    Compresión ligera y fondos solo en 1080p. Tarda menos y la imagen ocupa
    más: pensado para probar cambios.

.PARAMETER Limpio
    Descarta la caché de paquetes y lo vuelve a descargar todo.

.PARAMETER SoloPreparar
    Prepara el árbol de compilación y se detiene antes de compilar.

.PARAMETER Comprobar
    No compila: comprueba que los paquetes de las listas existen en Debian y
    que el conjunto se puede instalar.

.PARAMETER Name
    Nombre de la distro WSL que compila. Por defecto «UnaiOS-Builder».

.EXAMPLE
    .\compilar.ps1
    Compila la imagen definitiva.

.EXAMPLE
    .\compilar.ps1 -Rapido
    Compila una imagen de prueba en menos tiempo.
#>
[CmdletBinding()]
param(
    [switch]$Rapido,
    [switch]$Limpio,
    [switch]$SoloPreparar,
    [switch]$Comprobar,
    [string]$Name = 'UnaiOS-Builder'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\comun.ps1')

Initialize-Builder -Name $Name

if ($Comprobar) {
    Invoke-Builder -Name $Name -Command @('bash', 'tools/check-packages.sh')
    return
}

$unidad = Get-PSDrive -Name $PSScriptRoot.Substring(0, 1) -ErrorAction SilentlyContinue
if ($unidad -and $unidad.Free -lt 30GB) {
    Write-Warning ("Quedan {0:N0} GB libres en la unidad {1}: y la compilación puede necesitar hasta 30." -f ($unidad.Free / 1GB), $unidad.Name)
}

$opciones = @()
if ($Rapido) { $opciones += '--rapido' }
if ($Limpio) { $opciones += '--limpio' }
if ($SoloPreparar) { $opciones += '--solo-preparar' }

Invoke-Builder -Name $Name -Command (@('bash', 'tools/build-iso.sh') + $opciones)

if (-not $SoloPreparar) {
    Write-Host ''
    Write-Step "Imagen lista en $(Join-Path $PSScriptRoot 'out')"
    Write-Host '    Pruébala en una ventana con:  .\probar.cmd'
    Write-Host '    O grábala en una memoria USB con:  .\grabar-usb.cmd   y arranca un PC con ella.'
}
