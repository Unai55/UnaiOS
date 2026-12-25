# Funciones compartidas por compilar.ps1 y probar.ps1.
# Se carga con: . (Join-Path $PSScriptRoot 'tools\comun.ps1')

$env:WSL_UTF8 = '1'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }

$script:UnaiosRaiz = Split-Path -Parent $PSScriptRoot

function Write-Step {
    param([string]$Text)
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Invoke-Builder {
    <# Ejecuta una orden como root dentro del entorno de compilación, situada en la carpeta del proyecto. #>
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string[]]$Command,
        [switch]$NoThrow
    )
    & wsl.exe -d $Name -u root --cd $script:UnaiosRaiz -- @Command
    if ($LASTEXITCODE -ne 0 -and -not $NoThrow) {
        throw "La orden «$($Command -join ' ')» terminó con el código $LASTEXITCODE."
    }
}

function Initialize-Builder {
    <# Crea el entorno de compilación si no existe y comprueba que tiene sus herramientas. #>
    param([Parameter(Mandatory)][string]$Name)
    & (Join-Path $PSScriptRoot 'setup-builder.ps1') -Name $Name
    Invoke-Builder -Name $Name -Command @('bash', 'tools/provision-builder.sh')
}
