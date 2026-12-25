#Requires -Version 5.1

<#
.SYNOPSIS
    Publica una actualización de UnaiOS para los sistemas ya instalados.

.DESCRIPTION
    Construye los paquetes propios (unaios-sistema y unaios-fondos) con el
    estado actual de las fuentes, los añade —firmados— al repositorio de
    actualizaciones y sube ese repositorio a GitHub Pages: la rama «gh-pages»
    del repositorio de GitHub del proyecto. Los sistemas instalados lo reciben
    como una actualización más.

    Antes de publicar un cambio hay que subir la versión en distro\unaios.conf
    (UNAIOS_VERSION): con la misma versión los sistemas instalados no verían
    nada nuevo, y el guion se niega a publicar un contenido distinto.

    La clave con la que se firma vive en la carpeta .claves y no se sube a
    ningún sitio. La primera vez se crea sola: guarda una copia.

    Necesita Git para Windows y que el proyecto esté ya en GitHub (remoto
    «origin»). Guía completa: docs\actualizar.md.

.PARAMETER SinSubir
    Prepara el repositorio en out\repositorio y no sube nada.

.PARAMETER Name
    Nombre de la distro WSL que compila. Por defecto «UnaiOS-Builder».

.EXAMPLE
    .\publicar.ps1
    Construye, firma y publica la actualización.

.EXAMPLE
    .\publicar.ps1 -SinSubir
    Deja el repositorio preparado en out\repositorio para revisarlo.
#>
[CmdletBinding()]
param(
    [switch]$SinSubir,
    [string]$Name = 'UnaiOS-Builder'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\comun.ps1')

$raiz = $PSScriptRoot
$destino = Join-Path $raiz 'out\repositorio'
$rama = 'gh-pages'

function Invoke-Git {
    <# Ejecuta git en una carpeta y se detiene si falla. #>
    param(
        [Parameter(Mandatory)][string]$Carpeta,
        [Parameter(Mandatory)][string[]]$Argumentos
    )
    & git.exe -C $Carpeta @Argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "«git $($Argumentos -join ' ')» terminó con el código $LASTEXITCODE."
    }
}

function Get-GitValue {
    <# Devuelve lo que responde git a una consulta, o nada si no hay respuesta. #>
    param(
        [Parameter(Mandatory)][string]$Carpeta,
        [Parameter(Mandatory)][string[]]$Argumentos
    )
    $salida = & git.exe -C $Carpeta @Argumentos
    if ($LASTEXITCODE -ne 0) { return $null }
    return $salida
}

# ── Antes de empezar ────────────────────────────────────────────────────────
$direccion = $null
if (-not $SinSubir) {
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
        throw 'Hace falta Git para Windows (https://git-scm.com/download/win). Con -SinSubir se prepara el repositorio sin subirlo.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $raiz '.git'))) {
        throw 'Esta carpeta todavía no es un repositorio de git. Con -SinSubir se prepara el repositorio sin subirlo.'
    }
    $direccion = Get-GitValue -Carpeta $raiz -Argumentos @('config', '--get', 'remote.origin.url')
    if (-not $direccion) {
        throw 'El proyecto todavía no está en GitHub: falta el remoto «origin» (git remote add origin https://github.com/USUARIO/UnaiOS.git).'
    }
    if (-not (Get-GitValue -Carpeta $raiz -Argumentos @('config', '--get', 'user.email'))) {
        throw 'Git no sabe con qué nombre guardar los cambios. En esta carpeta: git config user.name "Tu nombre" y git config user.email "tu@correo".'
    }
}

Initialize-Builder -Name $Name

# ── Copia local de lo ya publicado ──────────────────────────────────────────
$publicada = $false
if (-not $SinSubir) {
    Write-Step "Poniendo al día la copia local de la rama $rama"
    # Dentro de out\ git no debe subir a buscar el repositorio de las fuentes.
    $env:GIT_CEILING_DIRECTORIES = Join-Path $raiz 'out'
    if (-not (Test-Path -LiteralPath (Join-Path $destino '.git'))) {
        New-Item -ItemType Directory -Force -Path $destino | Out-Null
        Invoke-Git -Carpeta $destino -Argumentos @('init', '-q', '-b', $rama)
        Invoke-Git -Carpeta $destino -Argumentos @('remote', 'add', 'origin', $direccion)
    } else {
        Invoke-Git -Carpeta $destino -Argumentos @('remote', 'set-url', 'origin', $direccion)
    }
    foreach ($dato in 'user.name', 'user.email') {
        $valor = Get-GitValue -Carpeta $raiz -Argumentos @('config', '--get', $dato)
        if ($valor) { Invoke-Git -Carpeta $destino -Argumentos @('config', $dato, "$valor") }
    }

    & git.exe -C $destino ls-remote --exit-code --heads origin $rama | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $publicada = $true
        # Lo publicado manda: se parte siempre de lo que hay en GitHub.
        Invoke-Git -Carpeta $destino -Argumentos @('fetch', '-q', 'origin', $rama)
        Invoke-Git -Carpeta $destino -Argumentos @('reset', '-q', '--hard', 'FETCH_HEAD')
    } elseif ($LASTEXITCODE -ne 2) {
        throw 'No se ha podido consultar GitHub. Comprueba la conexión y que has iniciado sesión (gh auth login).'
    }
}

# ── Paquetes y repositorio ──────────────────────────────────────────────────
Write-Step 'Construyendo los paquetes y firmando el repositorio'
Invoke-Builder -Name $Name -Command @('bash', 'tools/publicar-repo.sh', 'out/repositorio')

# Por si acaso: nada que parezca una clave privada sale de aquí.
$clave = Get-ChildItem -LiteralPath $destino -Recurse -File -Force |
    Where-Object { $_.FullName -notlike (Join-Path $destino '.git\*') } |
    Select-String -Pattern 'PRIVATE KEY' -SimpleMatch -List
if ($clave) {
    throw "En $(@($clave)[0].Path) hay una clave privada. No se sube nada."
}

$versiones = @()
$indice = Get-ChildItem -LiteralPath (Join-Path $destino 'apt\dists') -Recurse -File -Filter 'Packages' | Select-Object -First 1
if ($indice) {
    $paquete = $null
    foreach ($linea in Get-Content -LiteralPath $indice.FullName) {
        if ($linea -match '^Package:\s*(\S+)') {
            $paquete = $Matches[1]
        } elseif ($paquete -and $linea -match '^Version:\s*(\S+)') {
            $versiones += "$paquete $($Matches[1])"
            $paquete = $null
        }
    }
}

if ($SinSubir) {
    Write-Host ''
    Write-Step "Repositorio preparado en $destino (no se ha subido nada)"
    Write-Host "    $($versiones -join ', ')"
    return
}

# ── Subida ──────────────────────────────────────────────────────────────────
Invoke-Git -Carpeta $destino -Argumentos @('add', '-A')
if ($publicada -and -not (Get-GitValue -Carpeta $destino -Argumentos @('status', '--porcelain', '--', 'apt/pool'))) {
    # Los índices llevan la fecha de hoy, pero los paquetes son los mismos.
    Invoke-Git -Carpeta $destino -Argumentos @('reset', '-q', '--hard', 'HEAD')
    Write-Host ''
    Write-Step 'No hay nada nuevo que publicar'
    Write-Host "    Publicado: $($versiones -join ', ')"
    Write-Host '    Para publicar un cambio, sube antes UNAIOS_VERSION en distro\unaios.conf.'
    return
}

if (Get-GitValue -Carpeta $destino -Argumentos @('status', '--porcelain')) {
    Invoke-Git -Carpeta $destino -Argumentos @('commit', '-q', '-m', "Actualización: $($versiones -join ', ')")
}
Write-Step 'Subiendo a GitHub'
Invoke-Git -Carpeta $destino -Argumentos @('push', '-q', 'origin', "HEAD:refs/heads/$rama")

Write-Host ''
Write-Step "Publicado: $($versiones -join ', ')"
Write-Host '    GitHub tarda uno o dos minutos en servirlo. Los sistemas instalados lo reciben con'
Write-Host '    «unai actualizar» o desde Discover, y solos si tienen las actualizaciones automáticas.'
if (-not $publicada) {
    Write-Host '    Es la primera vez: comprueba en GitHub (Settings > Pages) que el sitio se publica'
    Write-Host "    desde la rama $rama. Lo explica docs\actualizar.md."
}

$env:GIT_CEILING_DIRECTORIES = $null
$estado = @(Get-GitValue -Carpeta $raiz -Argumentos @('status', '--porcelain=v2', '--branch'))
$porGuardar = @($estado | Where-Object { $_ -and $_ -notmatch '^#' }).Count -gt 0
$porSubir = @($estado | Where-Object { $_ -match '^# branch\.ab \+[1-9]' }).Count -gt 0
if ($porGuardar -or $porSubir) {
    Write-Warning 'Las fuentes tienen cambios que no están en GitHub. Súbelos también: git add -A; git commit -m "..."; git push'
}
