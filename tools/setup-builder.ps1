#Requires -Version 5.1

<#
.SYNOPSIS
    Crea la distro WSL aislada que compila UnaiOS.

.DESCRIPTION
    Descarga la imagen base oficial de Debian desde Docker Hub (library/debian),
    comprueba su SHA-256 contra el manifiesto del registro y la importa como una
    distro WSL2 independiente cuyo disco vive dentro de la carpeta del proyecto
    (.builder\wsl). No toca ninguna otra distro WSL ni la unidad C:.

.PARAMETER Name
    Nombre de la distro WSL. Por defecto "UnaiOS-Builder".

.PARAMETER Suite
    Versión de Debian que usa el constructor. Por defecto "trixie" (Debian 13).

.PARAMETER Recreate
    Elimina la distro constructora existente y la vuelve a crear desde cero.
#>
[CmdletBinding()]
param(
    [string]$Name = 'UnaiOS-Builder',
    [string]$Suite = 'trixie',
    [switch]$Recreate
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$env:WSL_UTF8 = '1'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root       = Split-Path -Parent $PSScriptRoot
$BuilderDir = Join-Path $Root '.builder'
$WslDir     = Join-Path $BuilderDir 'wsl'
$CacheDir   = Join-Path $BuilderDir 'cache'

function Write-Step { param([string]$Text) Write-Host "==> $Text" -ForegroundColor Cyan }

function Test-Distro {
    param([string]$Distro)
    $list = & wsl.exe -l -q
    foreach ($line in $list) {
        if ($line.Trim() -eq $Distro) { return $true }
    }
    return $false
}

if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    throw 'WSL no está instalado. Ejecuta "wsl --install --no-distribution" como administrador y reinicia.'
}

if (Test-Distro $Name) {
    if (-not $Recreate) {
        Write-Step "La distro '$Name' ya existe; no hay nada que hacer."
        return
    }
    Write-Step "Eliminando la distro '$Name' existente"
    & wsl.exe --unregister $Name | Out-Null
}

New-Item -ItemType Directory -Force -Path $WslDir, $CacheDir | Out-Null

# --- Descarga de la imagen base desde el registro oficial ---------------------
$repo     = 'library/debian'
$registry = 'https://registry-1.docker.io/v2'
$tarball  = Join-Path $CacheDir "debian-$Suite-amd64-rootfs.tar.gz"

Write-Step "Consultando el registro oficial ($repo`:$Suite)"
$token = (Invoke-RestMethod "https://auth.docker.io/token?service=registry.docker.io&scope=repository:${repo}:pull").token
$auth  = "Bearer $token"

$index = Invoke-RestMethod "$registry/$repo/manifests/$Suite" -Headers @{
    Authorization = $auth
    Accept        = 'application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json'
}
$entry = $index.manifests |
    Where-Object { $_.platform.architecture -eq 'amd64' -and $_.platform.os -eq 'linux' } |
    Select-Object -First 1
if (-not $entry) { throw "El registro no ofrece una imagen linux/amd64 para '$Suite'." }

$manifest = Invoke-RestMethod "$registry/$repo/manifests/$($entry.digest)" -Headers @{
    Authorization = $auth
    Accept        = 'application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'
}
$layer = $manifest.layers | Select-Object -First 1
if (-not $layer) { throw 'El manifiesto no contiene capas.' }
$expected = $layer.digest -replace '^sha256:', ''

$needDownload = $true
if (Test-Path $tarball) {
    $have = (Get-FileHash $tarball -Algorithm SHA256).Hash.ToLower()
    if ($have -eq $expected) { $needDownload = $false }
}

if ($needDownload) {
    $mb = [math]::Round($layer.size / 1MB, 1)
    Write-Step "Descargando la imagen base de Debian ($mb MB)"
    Invoke-WebRequest "$registry/$repo/blobs/$($layer.digest)" -Headers @{ Authorization = $auth } -OutFile $tarball -UseBasicParsing
    $have = (Get-FileHash $tarball -Algorithm SHA256).Hash.ToLower()
    if ($have -ne $expected) {
        Remove-Item $tarball -Force
        throw "La suma SHA-256 de la imagen descargada no coincide (esperada $expected, obtenida $have)."
    }
}
Write-Step "Imagen verificada: sha256:$expected"

# --- Importación como distro WSL2 --------------------------------------------
Write-Step "Importando '$Name' en $WslDir"
& wsl.exe --import $Name $WslDir $tarball --version 2
if ($LASTEXITCODE -ne 0) { throw "wsl --import falló con código $LASTEXITCODE." }

if (-not (Test-Distro $Name)) { throw "La distro '$Name' no aparece tras la importación." }
Write-Step "Distro '$Name' creada."
