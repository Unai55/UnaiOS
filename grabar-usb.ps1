#Requires -Version 5.1

<#
.SYNOPSIS
    Prepara una memoria USB para arrancar un equipo con UnaiOS.

.DESCRIPTION
    Deja la memoria con una sola partición FAT32 y copia dentro los archivos
    de la imagen. La memoria arranca en equipos UEFI —también con arranque
    seguro—, que son casi todos los fabricados desde 2012, y sigue siendo una
    memoria normal: se puede abrir desde Windows.

    Con -Imagen vuelca la imagen tal cual, sector a sector (lo que otros
    programas llaman «modo DD»): esa memoria arranca además en equipos BIOS
    antiguos. Windows no siempre lo permite: si en Seguridad de Windows está
    activado el «acceso controlado a carpetas», impide a este guion escribir
    directamente en el disco.

    De las dos formas se borra TODO lo que haya en la memoria. Por eso el
    guion enseña antes qué memoria es y qué contiene, y pide confirmación.
    Solo acepta memorias y discos USB de hasta 256 GB, y nunca el disco de
    Windows ni el que guarda este proyecto.

    Para borrarla hacen falta permisos de administrador: Windows los pide con
    su aviso habitual. Con -SinBorrar no se borra nada ni hacen falta: los
    archivos de UnaiOS se añaden a una memoria que ya tenga formato FAT32.

    Al terminar se relee la memoria para comprobar la copia.

.PARAMETER Unidad
    Letra de la memoria USB (por ejemplo, H). Sin ella, el guion enseña las
    memorias conectadas y no toca nada.

.PARAMETER Disco
    Número del disco, para las memorias que Windows no muestra con una letra
    (por ejemplo, las recién vaciadas). Lo dice la lista.

.PARAMETER Iso
    Imagen que se usa. Por defecto, la más reciente de la carpeta out.

.PARAMETER Imagen
    Vuelca la imagen sector a sector en lugar de copiar sus archivos.

.PARAMETER SinBorrar
    No borra la memoria ni le da formato: copia UnaiOS a una memoria que ya
    tiene formato FAT32 (casi todas vienen así) y conserva lo que haya en
    ella. No pide permisos de administrador.

.PARAMETER Si
    No pide confirmación antes de borrar la memoria.

.PARAMETER SinComprobar
    No relee la memoria al terminar.

.EXAMPLE
    .\grabar-usb.ps1
    Enseña las memorias USB conectadas.

.EXAMPLE
    .\grabar-usb.ps1 H
    Prepara la memoria que Windows muestra como H:.

.EXAMPLE
    .\grabar-usb.ps1 H -SinBorrar
    Añade UnaiOS a la memoria H: sin borrar lo que tiene.

.EXAMPLE
    .\grabar-usb.ps1 -Disco 5 -Imagen
    Vuelca la imagen en el disco 5 para arrancar también equipos BIOS.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Unidad,
    [int]$Disco = -1,
    [string]$Iso,
    [switch]$Imagen,
    [switch]$SinBorrar,
    [switch]$Si,
    [switch]$SinComprobar,
    # De uso interno. Los dos primeros los pasa el propio guion cuando se relanza
    # con permisos de administrador; los otros dos son para sus pruebas (el
    # destino es un archivo o una carpeta corrientes y no se toca ningún disco).
    [string]$Huella,
    [string]$Registro,
    [string]$ArchivoDePrueba,
    [string]$CarpetaDePrueba
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\comun.ps1')

# Por encima de este tamaño no se considera una memoria: protege los discos
# externos de copias de seguridad, que también se conectan por USB.
$LIMITE = 256GB
$BLOQUE = 4MB

$CodigoDeDisco = @'
using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class UnaiosDisco
{
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    private static extern SafeFileHandle CreateFile(string nombre, uint acceso, uint compartir, IntPtr seguridad,
                                                    uint creacion, uint atributos, IntPtr plantilla);

    // Abre un disco entero (\\.\PhysicalDriveN) para leer y escribir en él.
    public static FileStream Abrir(string ruta, bool exclusivo)
    {
        SafeFileHandle asa = CreateFile(ruta, 0xC0000000, exclusivo ? 0u : 3u, IntPtr.Zero, 3, 0, IntPtr.Zero);
        if (asa.IsInvalid)
        {
            throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        return new FileStream(asa, FileAccess.ReadWrite, 512, false);
    }
}
'@

function Write-Linea {
    <# Escribe en pantalla y, si lo hay, en el registro que lee quien lanzó el guion. #>
    param([string]$Texto = '', [ConsoleColor]$Color = [ConsoleColor]::Gray)
    Write-Host $Texto -ForegroundColor $Color
    if ($Registro) { Add-Content -LiteralPath $Registro -Value $Texto -Encoding UTF8 }
}

function Write-Paso {
    param([string]$Texto)
    Write-Step $Texto
    if ($Registro) { Add-Content -LiteralPath $Registro -Value "==> $Texto" -Encoding UTF8 }
}

function Format-Tamano {
    param([double]$Bytes)
    if ($Bytes -ge 1GB) { return ('{0:N1} GB' -f ($Bytes / 1GB)) }
    return ('{0:N0} MB' -f ($Bytes / 1MB))
}

function Format-Duracion {
    param([TimeSpan]$Tiempo)
    if ($Tiempo.TotalMinutes -ge 1) { return ('{0} min {1} s' -f [int][Math]::Floor($Tiempo.TotalMinutes), $Tiempo.Seconds) }
    return ('{0} s' -f [int][Math]::Ceiling($Tiempo.TotalSeconds))
}

function Get-HuellaDeDisco {
    <# Identifica un disco concreto, para comprobar que sigue siendo el mismo al ir a escribir. #>
    param($D)
    return ('{0}-{1}-{2}' -f $D.Number, $D.Size, ("$($D.SerialNumber)$($D.FriendlyName)" -replace '[^A-Za-z0-9]', ''))
}

function Get-LetrasDeDisco {
    param([int]$Numero)
    return @(Get-Partition -DiskNumber $Numero -ErrorAction SilentlyContinue |
             Where-Object { $_.DriveLetter } | ForEach-Object { ([string]$_.DriveLetter).ToUpper() })
}

function Test-Destino {
    <# Devuelve por qué NO se debe escribir en ese disco, o nada si se puede. #>
    param($D, [string]$Origen)
    if ($D.BusType -ne 'USB') { return ('no es una memoria USB (está conectado por {0}).' -f $D.BusType) }
    if ($D.IsBoot -or $D.IsSystem) { return 'es un disco del sistema.' }
    if ($D.Size -le 0 -or "$($D.OperationalStatus)" -ne 'Online') { return 'no está listo (¿un lector sin tarjeta?).' }
    if ($D.Size -gt $LIMITE) {
        return ('es demasiado grande ({0}) para ser una memoria: por seguridad no se usan discos de más de {1}.' -f
                (Format-Tamano $D.Size), (Format-Tamano $LIMITE))
    }
    if ($D.IsReadOnly) { return 'está protegido contra escritura.' }
    $protegidas = @($env:SystemDrive, $PSScriptRoot, $Origen) | Where-Object { $_ -match '^[A-Za-z]:' } |
                  ForEach-Object { $_.Substring(0, 1).ToUpper() }
    foreach ($letra in (Get-LetrasDeDisco $D.Number)) {
        if ($protegidas -contains $letra) { return ('contiene la unidad {0}:, que usan Windows, este proyecto o la propia imagen.' -f $letra) }
    }
    if ($Origen -and $D.Size -lt ((Get-Item -LiteralPath $Origen).Length + 64MB)) {
        return ('es más pequeña ({0}) que la imagen.' -f (Format-Tamano $D.Size))
    }
    return $null
}

function Show-Memorias {
    $discos = @(Get-Disk | Where-Object { $_.BusType -eq 'USB' } | Sort-Object Number)
    if ($discos.Count -eq 0) {
        Write-Host 'No hay ninguna memoria USB conectada.'
        return
    }
    Write-Host 'Memorias y discos USB conectados:'
    Write-Host ''
    foreach ($d in $discos) {
        $letras = Get-LetrasDeDisco $d.Number
        $nombre = if ($letras.Count) { ($letras | ForEach-Object { "$($_):" }) -join ' ' } else { '(sin letra)' }
        $motivo = Test-Destino $d $null
        $estado = if ($motivo) { "no se puede usar: $motivo" } else { 'se puede usar' }
        Write-Host ('  {0,-11} disco {1}   {2}, {3}   -> {4}' -f $nombre, $d.Number, $d.FriendlyName, (Format-Tamano $d.Size), $estado)
    }
    Write-Host ''
    Write-Host 'Para prepararla:  .\grabar-usb.cmd LETRA     (o  -Disco NÚMERO  si no tiene letra)'
    Write-Host 'Se borrará todo lo que haya en la memoria elegida.'
}

function Read-Lleno {
    <# Lee hasta llenar la cuenta pedida (o hasta el final). Devuelve lo leído. #>
    param([IO.Stream]$Flujo, [byte[]]$Bufer, [int]$Cuenta)
    $leido = 0
    while ($leido -lt $Cuenta) {
        $n = $Flujo.Read($Bufer, $leido, $Cuenta - $leido)
        if ($n -le 0) { break }
        $leido += $n
    }
    return $leido
}

function ConvertTo-Hex {
    param([byte[]]$Bytes)
    return (($Bytes | ForEach-Object { $_.ToString('x2') }) -join '')
}

# ── Copiando archivos (lo normal) ────────────────────────────────────────────

function Initialize-Memoria {
    <# Deja la memoria con una sola partición FAT32 y devuelve su letra. #>
    param($D)
    # Windows no da formato FAT32 a volúmenes de más de 32 GB: en las memorias
    # grandes se usa solo una parte, que sobra para UnaiOS.
    $recortar = $D.Size -gt 31GB
    try {
        if (@(Get-Partition -DiskNumber $D.Number -ErrorAction SilentlyContinue).Count -gt 0) {
            Clear-Disk -Number $D.Number -RemoveData -RemoveOEM -Confirm:$false
        }
        if ("$((Get-Disk -Number $D.Number).PartitionStyle)" -eq 'RAW') {
            Initialize-Disk -Number $D.Number -PartitionStyle MBR
        }
        $parametros = @{ DiskNumber = $D.Number }
        if ($recortar) { $parametros.Size = 30GB } else { $parametros.UseMaximumSize = $true }
        if ("$((Get-Disk -Number $D.Number).PartitionStyle)" -eq 'MBR') {
            $parametros.MbrType = 'FAT32'
            $parametros.IsActive = $true
        }
        $nueva = New-Partition @parametros
        [void](Format-Volume -Partition $nueva -FileSystem FAT32 -NewFileSystemLabel 'UNAIOS' -Confirm:$false)
    } catch {
        # Con algunas memorias estas órdenes no pueden: diskpart hace lo mismo por otro camino.
        Write-Linea ('    ({0} Se intenta con diskpart.)' -f "$($_.Exception.Message)".Trim())
        $guion = Join-Path ([IO.Path]::GetTempPath()) ('unaios-diskpart-{0}.txt' -f $PID)
        $crear = if ($recortar) { 'create partition primary size=30000' } else { 'create partition primary' }
        @("select disk $($D.Number)", 'clean', $crear, 'format fs=fat32 quick label=UNAIOS', 'assign', 'active') |
            Set-Content -LiteralPath $guion -Encoding ASCII
        try { [void](& diskpart.exe /s $guion) } finally { Remove-Item -LiteralPath $guion -ErrorAction SilentlyContinue }
    }

    # Lo que cuenta es el resultado: una partición FAT32 con letra.
    $letra = $null
    for ($intento = 0; $intento -lt 30 -and -not $letra; $intento++) {
        $actual = @(Get-Partition -DiskNumber $D.Number -ErrorAction SilentlyContinue | Sort-Object Size -Descending)[0]
        if ($actual -and $actual.DriveLetter) {
            $letra = ([string]$actual.DriveLetter).ToUpper()
        } elseif ($actual -and $intento -eq 2) {
            try { Add-PartitionAccessPath -DiskNumber $D.Number -PartitionNumber $actual.PartitionNumber -AssignDriveLetter } catch { }
        } else {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $letra) { throw 'Windows no ha dado una letra a la memoria. Desconéctala, vuelve a conectarla e inténtalo otra vez.' }
    $formato = "$((Get-Volume -DriveLetter $letra -ErrorAction SilentlyContinue).FileSystem)"
    if ($formato -ne 'FAT32') { throw ('No se ha podido dar formato FAT32 a la memoria (unidad {0}:).' -f $letra) }
    return $letra
}

function Copy-Archivos {
    <# Copia el árbol de Origen a Destino (raíces acabadas en «\») y devuelve la huella SHA-256 de cada archivo. #>
    param([string]$Origen, [string]$Destino)
    $archivos = @(Get-ChildItem -LiteralPath $Origen -Recurse -Force -File)
    $total = [long]($archivos | Measure-Object -Property Length -Sum).Sum
    $grande = @($archivos | Where-Object { $_.Length -ge 4GB })
    if ($grande.Count) {
        throw ('La imagen contiene un archivo de más de 4 GB ({0}), que no cabe en FAT32. Usa -Imagen.' -f $grande[0].Name)
    }
    $huellas = @{}
    $bufer = New-Object byte[] $BLOQUE
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    $hecho = [long]0
    $aviso = 10
    foreach ($archivo in $archivos) {
        # Ojo: PowerShell no distingue mayúsculas en los nombres de variable, así
        # que aquí no puede haber una «$destino» (pisaría al parámetro).
        $relativa = $archivo.FullName.Substring($Origen.Length)
        $copia = Join-Path $Destino $relativa
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $copia))
        $sha = [Security.Cryptography.SHA256]::Create()
        $entrada = [IO.File]::Open($archivo.FullName, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
        try {
            $salida = [IO.File]::Open($copia, [IO.FileMode]::Create, [IO.FileAccess]::Write, [IO.FileShare]::None)
            try {
                while (($n = $entrada.Read($bufer, 0, $bufer.Length)) -gt 0) {
                    [void]$sha.TransformBlock($bufer, 0, $n, $null, 0)
                    $salida.Write($bufer, 0, $n)
                    $hecho += $n
                    # Sin [Math]::Max: con un 1 delante elige la versión de 32 bits y
                    # desborda en cuanto el total pasa de 2 GB.
                    $porciento = if ($total -gt 0) { [int][Math]::Floor(100.0 * $hecho / $total) } else { 100 }
                    Write-Progress -Activity 'Copiando UnaiOS a la memoria' -PercentComplete $porciento `
                                   -Status ('{0} de {1}' -f (Format-Tamano $hecho), (Format-Tamano $total))
                    if ($porciento -ge $aviso -and $porciento -lt 100) {
                        Write-Linea ('    {0,3} %   {1:N1} MB/s' -f $porciento, ($hecho / 1MB / [Math]::Max(0.001, $reloj.Elapsed.TotalSeconds)))
                        $aviso = $porciento - ($porciento % 10) + 10
                    }
                }
                $salida.Flush($true)
            } finally {
                $salida.Dispose()
            }
            [void]$sha.TransformFinalBlock($bufer, 0, 0)
            $huellas[$relativa] = ConvertTo-Hex $sha.Hash
        } finally {
            $entrada.Dispose()
            $sha.Dispose()
        }
    }
    Write-Progress -Activity 'Copiando UnaiOS a la memoria' -Completed
    Write-Linea ('    {0} archivos, {1}, copiados en {2} ({3:N1} MB/s).' -f $archivos.Count, (Format-Tamano $total),
                 (Format-Duracion $reloj.Elapsed), ($total / 1MB / [Math]::Max(0.001, $reloj.Elapsed.TotalSeconds)))
    return $huellas
}

function Get-HuellaDeArchivo {
    <# SHA-256 de un archivo. Con SinCache se lee del dispositivo, no de la copia que Windows guarda en memoria. #>
    param([string]$Ruta, [byte[]]$Bufer, [bool]$SinCache)
    # 0x20000000 es «sin memoria intermedia» (FILE_FLAG_NO_BUFFERING): .NET lo
    # admite, pero FileOptions no le da nombre y PowerShell no deja convertirlo.
    $opciones = [IO.FileOptions]::SequentialScan
    if ($SinCache) { $opciones = [Enum]::ToObject([IO.FileOptions], 0x28000000) }
    $flujo = New-Object IO.FileStream($Ruta, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read, 4096, $opciones)
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        while (($n = $flujo.Read($Bufer, 0, $Bufer.Length)) -gt 0) {
            [void]$sha.TransformBlock($Bufer, 0, $n, $null, 0)
        }
        [void]$sha.TransformFinalBlock($Bufer, 0, 0)
        return (ConvertTo-Hex $sha.Hash)
    } finally {
        $flujo.Dispose()
        $sha.Dispose()
    }
}

function Test-Archivos {
    <# Relee cada archivo copiado y lo compara con la huella de su original. #>
    param([string]$Destino, [hashtable]$Huellas)
    $bufer = New-Object byte[] $BLOQUE
    $sinCache = $true
    $hecho = 0
    foreach ($relativa in @($Huellas.Keys | Sort-Object)) {
        $ruta = Join-Path $Destino $relativa
        try {
            $huella = Get-HuellaDeArchivo $ruta $bufer $sinCache
        } catch {
            if (-not $sinCache) { throw }
            # Hay memorias que no admiten la lectura directa: se lee de la forma normal.
            $sinCache = $false
            $huella = Get-HuellaDeArchivo $ruta $bufer $false
        }
        if ($huella -ne $Huellas[$relativa]) {
            throw ('Lo copiado no coincide con la imagen ({0}): la memoria puede estar defectuosa. Prueba con otra.' -f $relativa)
        }
        $hecho++
        Write-Progress -Activity 'Comprobando la copia' -PercentComplete ([int][Math]::Floor(100.0 * $hecho / $Huellas.Count)) `
                       -Status ('{0} de {1} archivos' -f $hecho, $Huellas.Count)
    }
    Write-Progress -Activity 'Comprobando la copia' -Completed
    # Dice si se ha leído del dispositivo o de lo que Windows guardaba en memoria.
    return $sinCache
}

function Test-Sumas {
    <# Si la imagen trae la lista de sumas de sus archivos, comprueba que lo leído de ella coincide. #>
    param([string]$Origen, [hashtable]$Huellas)
    $lista = Join-Path $Origen 'sha256sum.txt'
    if (-not (Test-Path -LiteralPath $lista)) { return }
    $mal = 0
    $vistos = 0
    foreach ($linea in (Get-Content -LiteralPath $lista)) {
        if ($linea -notmatch '^([0-9a-fA-F]{64})\s+\*?(?:\./)?(.+)$') { continue }
        $relativa = $Matches[2] -replace '/', '\'
        if (-not $Huellas.ContainsKey($relativa)) { continue }
        $vistos++
        if ($Huellas[$relativa] -ne $Matches[1].ToLower()) { $mal++ }
    }
    if ($mal) { throw "La imagen está dañada: $mal de sus archivos no coinciden con sus sumas SHA-256. Vuelve a compilarla." }
    if ($vistos) { Write-Linea ('    La imagen coincide con sus sumas SHA-256 ({0} archivos).' -f $vistos) }
}

function Assert-Convivencia {
    <#
    Para copiar sin borrar la memoria: comprueba que UnaiOS no se mezclaría con
    otro sistema de arranque que ya esté en ella y que cabe. Una copia anterior
    del mismo sistema sí se admite: sus archivos se sustituyen.
    #>
    param([string]$Origen, [string]$Destino)
    $mia = Join-Path $Origen '.disk\info'
    $suya = Join-Path $Destino '.disk\info'
    $mismoSistema = $false
    if ((Test-Path -LiteralPath $mia) -and (Test-Path -LiteralPath $suya)) {
        $nombreMio = ("$(Get-Content -LiteralPath $mia -TotalCount 1)".Trim() -split '\s+')[0]
        $nombreSuyo = ("$(Get-Content -LiteralPath $suya -TotalCount 1)".Trim() -split '\s+')[0]
        $mismoSistema = [bool]$nombreMio -and ($nombreMio -eq $nombreSuyo)
    }
    if (-not $mismoSistema) {
        $choques = @(Get-ChildItem -LiteralPath $Origen -Force |
                     Where-Object { Test-Path -LiteralPath (Join-Path $Destino $_.Name) } | ForEach-Object { $_.Name })
        if ($choques.Count) {
            throw ('La memoria ya contiene {0}: sin borrarla, UnaiOS se mezclaría con lo que hay. ' -f ($choques -join ', ')) +
                  'Quita -SinBorrar para borrarla entera, o usa otra memoria.'
        }
    }
    $falta = [long]0
    foreach ($archivo in (Get-ChildItem -LiteralPath $Origen -Recurse -Force -File)) {
        $falta += $archivo.Length
        $ya = Join-Path $Destino $archivo.FullName.Substring($Origen.Length)
        if (Test-Path -LiteralPath $ya -PathType Leaf) { $falta -= (Get-Item -LiteralPath $ya -Force).Length }
    }
    $libre = (New-Object IO.DriveInfo($Destino.Substring(0, 1))).AvailableFreeSpace
    # El margen es por lo que cada archivo desperdicia al final de su último bloque.
    if (($falta + 32MB) -gt $libre) {
        throw ('En la memoria no hay sitio: hacen falta {0} libres y hay {1}. Libera espacio o quita -SinBorrar.' -f
               (Format-Tamano ($falta + 32MB)), (Format-Tamano $libre))
    }
}

function Copy-ImagenPorArchivos {
    <#
    Abre la imagen como hace Windows con un disco óptico y copia su contenido al
    destino (raíz acabada en «\»). Con Convivir, el destino no se ha borrado antes.
    #>
    param([string]$Origen, [string]$Destino, [bool]$Convivir = $false)
    $montada = Mount-DiskImage -ImagePath $Origen -PassThru
    try {
        $letra = $null
        for ($intento = 0; $intento -lt 20 -and -not $letra; $intento++) {
            $letra = ($montada | Get-Volume -ErrorAction SilentlyContinue).DriveLetter
            if (-not $letra) { Start-Sleep -Milliseconds 500 }
        }
        if (-not $letra) { throw 'Windows no ha podido abrir la imagen.' }
        $raiz = "$($letra):\"
        if ($Convivir) { Assert-Convivencia $raiz $Destino }
        $huellas = Copy-Archivos $raiz $Destino
        Test-Sumas $raiz $huellas
    } finally {
        [void](Dismount-DiskImage -ImagePath $Origen)
    }
    if (-not $SinComprobar) {
        Write-Paso 'Comprobando la copia…'
        $releida = Test-Archivos $Destino $huellas
        if ($releida) { Write-Linea '    La copia es exacta (releída del dispositivo).' } else { Write-Linea '    La copia es exacta.' }
    }
}

# ── Volcando la imagen (-Imagen) ─────────────────────────────────────────────

function Copy-Imagen {
    <#
    Copia la imagen al destino y devuelve la huella SHA-256 de lo copiado.
    El primer bloque —donde está la tabla de particiones— se escribe el último:
    así Windows no descubre particiones a medio grabar ni intenta montarlas.
    Un disco solo admite escrituras de sectores enteros: el final se rellena con ceros.
    #>
    param([IO.Stream]$Origen, [IO.Stream]$Destino, [long]$Total, [int]$Sector)
    $sha = [Security.Cryptography.SHA256]::Create()
    $primero = New-Object byte[] $BLOQUE
    $bufer = New-Object byte[] $BLOQUE
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    try {
        $n0 = Read-Lleno $Origen $primero ([int][Math]::Min([long]$BLOQUE, $Total))
        [void]$sha.TransformBlock($primero, 0, $n0, $null, 0)
        $hecho = [long]$n0
        $aviso = 10
        if ($hecho -lt $Total) { $Destino.Position = $hecho }
        while ($hecho -lt $Total) {
            $n = Read-Lleno $Origen $bufer ([int][Math]::Min([long]$BLOQUE, $Total - $hecho))
            if ($n -le 0) { throw 'La imagen se ha acabado antes de tiempo: ¿se está modificando?' }
            [void]$sha.TransformBlock($bufer, 0, $n, $null, 0)
            $escribir = [int]([Math]::Ceiling($n / $Sector) * $Sector)
            if ($escribir -gt $n) { [Array]::Clear($bufer, $n, $escribir - $n) }
            $Destino.Write($bufer, 0, $escribir)
            $hecho += $n
            $porciento = [int](100 * $hecho / $Total)
            Write-Progress -Activity 'Volcando UnaiOS en la memoria' -PercentComplete $porciento `
                           -Status ('{0} de {1}' -f (Format-Tamano $hecho), (Format-Tamano $Total))
            if ($porciento -ge $aviso -and $porciento -lt 100) {
                Write-Linea ('    {0,3} %   {1:N1} MB/s' -f $porciento, ($hecho / 1MB / [Math]::Max(0.001, $reloj.Elapsed.TotalSeconds)))
                $aviso = $porciento - ($porciento % 10) + 10
            }
        }
        $escribir = [int]([Math]::Ceiling($n0 / $Sector) * $Sector)
        if ($escribir -gt $n0) { [Array]::Clear($primero, $n0, $escribir - $n0) }
        $Destino.Position = 0
        $Destino.Write($primero, 0, $escribir)
        $Destino.Flush($true)
        [void]$sha.TransformFinalBlock($bufer, 0, 0)
        Write-Progress -Activity 'Volcando UnaiOS en la memoria' -Completed
        return (ConvertTo-Hex $sha.Hash)
    } finally {
        $sha.Dispose()
    }
}

function Get-HuellaGrabada {
    <# Relee del destino los primeros Total bytes y devuelve su huella SHA-256. #>
    param([IO.Stream]$Destino, [long]$Total, [int]$Sector)
    $sha = [Security.Cryptography.SHA256]::Create()
    $bufer = New-Object byte[] $BLOQUE
    try {
        $Destino.Position = 0
        $hecho = [long]0
        while ($hecho -lt $Total) {
            $falta = $Total - $hecho
            $pedir = [int][Math]::Min([long]$BLOQUE, [long]([Math]::Ceiling($falta / $Sector) * $Sector))
            $n = Read-Lleno $Destino $bufer $pedir
            if ($n -le 0) { throw 'La memoria no devuelve todo lo que se grabó.' }
            $usar = [int][Math]::Min([long]$n, $falta)
            [void]$sha.TransformBlock($bufer, 0, $usar, $null, 0)
            $hecho += $usar
            Write-Progress -Activity 'Comprobando la copia' -PercentComplete ([int](100 * $hecho / $Total)) `
                           -Status ('{0} de {1}' -f (Format-Tamano $hecho), (Format-Tamano $Total))
        }
        [void]$sha.TransformFinalBlock($bufer, 0, 0)
        Write-Progress -Activity 'Comprobando la copia' -Completed
        return (ConvertTo-Hex $sha.Hash)
    } finally {
        $sha.Dispose()
    }
}

function Write-EnDestino {
    <# Vuelca la imagen en un flujo ya abierto y la comprueba. Lanza un error si no coincide. #>
    param([string]$Origen, [IO.Stream]$Destino, [int]$Sector)
    $entrada = [IO.File]::Open($Origen, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try {
        $total = $entrada.Length
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        $huella = Copy-Imagen $entrada $Destino $total $Sector
        Write-Linea ('    Volcada en {0} ({1:N1} MB/s).' -f (Format-Duracion $reloj.Elapsed), ($total / 1MB / [Math]::Max(0.001, $reloj.Elapsed.TotalSeconds)))
    } finally {
        $entrada.Dispose()
    }

    # Si junto a la imagen está su suma, se comprueba también que la imagen es la buena.
    $suma = "$Origen.sha256"
    if (Test-Path -LiteralPath $suma) {
        $esperada = ((Get-Content -LiteralPath $suma -TotalCount 1) -split '\s+')[0].ToLower()
        if ($esperada -and $esperada -ne $huella) {
            throw "La imagen no coincide con su suma SHA-256 ($suma): está dañada o a medio copiar. Vuelve a compilarla."
        }
    }

    if (-not $SinComprobar) {
        Write-Paso 'Comprobando la copia…'
        $grabada = Get-HuellaGrabada $Destino $total $Sector
        if ($grabada -ne $huella) {
            throw 'Lo grabado no coincide con la imagen: la memoria puede estar defectuosa. Prueba con otra.'
        }
        Write-Linea '    La copia es exacta.'
    }
    Write-Linea ('    SHA-256: {0}' -f $huella)
}

function Write-ImagenEnDisco {
    param($D, [string]$Origen)
    Add-Type -TypeDefinition $CodigoDeDisco
    if (@(Get-Partition -DiskNumber $D.Number -ErrorAction SilentlyContinue).Count -gt 0) {
        Write-Paso 'Vaciando la memoria…'
        Clear-Disk -Number $D.Number -RemoveData -RemoveOEM -Confirm:$false
        Start-Sleep -Seconds 2
    }
    Write-Paso 'Volcando la imagen… (no desconectes la memoria)'
    $ruta = '\\.\PhysicalDrive{0}' -f $D.Number
    try { $destino = [UnaiosDisco]::Abrir($ruta, $true) } catch { $destino = [UnaiosDisco]::Abrir($ruta, $false) }
    try {
        Write-EnDestino $Origen $destino ([int]$D.LogicalSectorSize)
    } catch {
        $causa = $_.Exception
        while ($causa.InnerException) { $causa = $causa.InnerException }
        if ($causa -is [UnauthorizedAccessException]) {
            throw ('Windows no deja escribir directamente en la memoria. Suele ser el «acceso controlado a carpetas» ' +
                   'de Seguridad de Windows (Protección contra ransomware), que bloquea a PowerShell. ' +
                   'Prepárala sin -Imagen: arranca en equipos UEFI y no necesita esa escritura.')
        }
        throw
    } finally {
        $destino.Dispose()
    }
    try { Update-Disk -Number $D.Number -ErrorAction SilentlyContinue } catch { }
    try { Update-HostStorageCache -ErrorAction SilentlyContinue } catch { }
}

# ── Principal ────────────────────────────────────────────────────────────────

function Write-Despedida {
    Write-Linea '    Sácala con «Quitar hardware de forma segura», conéctala al otro equipo y arráncalo'
    Write-Linea '    desde ella (normalmente con F12, F8, F2 o Esc al encender).'
}

function Invoke-Grabacion {
    # Sin destino: solo se enseña qué hay conectado.
    if (-not $Unidad -and $Disco -lt 0 -and -not $ArchivoDePrueba -and -not $CarpetaDePrueba) {
        Show-Memorias
        return
    }

    # ── La imagen ────────────────────────────────────────────────────────────
    if (-not $Iso) {
        $candidatas = @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'out') -Filter 'unaios-*.iso' -ErrorAction SilentlyContinue |
                        Sort-Object LastWriteTime -Descending)
        if ($candidatas.Count -eq 0) {
            throw 'No hay ninguna imagen en la carpeta out. Compílala con .\compilar.cmd o indica una con -Iso.'
        }
        $script:Iso = $candidatas[0].FullName
    }
    if (-not (Test-Path -LiteralPath $Iso -PathType Leaf)) { throw "No existe la imagen $Iso." }
    $script:Iso = (Resolve-Path -LiteralPath $Iso).Path
    $tamano = (Get-Item -LiteralPath $Iso).Length

    # ── Pruebas del propio guion: el destino es un archivo o una carpeta ─────
    if ($ArchivoDePrueba) {
        $destino = [IO.File]::Open($ArchivoDePrueba, [IO.FileMode]::Create, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
        try { Write-EnDestino $Iso $destino 512 } finally { $destino.Dispose() }
        return
    }
    if ($CarpetaDePrueba) {
        [void][IO.Directory]::CreateDirectory($CarpetaDePrueba)
        Copy-ImagenPorArchivos $Iso ((Resolve-Path -LiteralPath $CarpetaDePrueba).Path.TrimEnd('\') + '\') ([bool]$SinBorrar)
        return
    }

    # ── La memoria ───────────────────────────────────────────────────────────
    $elegida = $null
    if ($Unidad) {
        $letra = ($Unidad.Trim() -replace '[:\\/]', '').ToUpper()
        if ($letra -notmatch '^[A-Z]$') { throw "«$Unidad» no es una letra de unidad. Ejemplo:  .\grabar-usb.cmd H" }
        $particion = @(Get-Partition -DriveLetter $letra -ErrorAction SilentlyContinue)
        if ($particion.Count -eq 0) {
            throw "No encuentro la unidad $($letra):. Ejecuta .\grabar-usb.cmd sin nada más para ver las memorias conectadas."
        }
        $Disco = [int]$particion[0].DiskNumber
        $elegida = $letra
    }
    $d = Get-Disk -Number $Disco -ErrorAction SilentlyContinue
    if (-not $d) { throw "No existe el disco $Disco." }
    $motivo = Test-Destino $d $Iso
    if ($motivo) { throw ('No se usa «{0}» (disco {1}): {2}' -f $d.FriendlyName, $d.Number, $motivo) }
    if ($Huella -and (Get-HuellaDeDisco $d) -ne $Huella) {
        throw 'La memoria ya no es la que se eligió (¿se ha desconectado?). No se ha tocado nada.'
    }

    Write-Paso 'Preparar una memoria USB con UnaiOS'
    Write-Linea ('    Imagen:   {0}  ({1})' -f $Iso, (Format-Tamano $tamano))
    Write-Linea ('    Memoria:  {0}, {1}  (disco {2})' -f $d.FriendlyName, (Format-Tamano $d.Size), $d.Number)
    $letras = Get-LetrasDeDisco $d.Number
    if ($letras.Count -eq 0) { Write-Linea '    Sin unidades: Windows no ve nada en ella.' }
    foreach ($letra in $letras) {
        $volumen = Get-Volume -DriveLetter $letra -ErrorAction SilentlyContinue
        $cosas = @(Get-ChildItem -LiteralPath "$($letra):\" -Force -ErrorAction SilentlyContinue |
                   Where-Object { $_.Name -ne 'System Volume Information' } | ForEach-Object { $_.Name })
        $contenido = if ($cosas.Count -eq 0) { 'vacía' }
                     elseif ($cosas.Count -le 6) { 'contiene: ' + ($cosas -join ', ') }
                     else { 'contiene: ' + (($cosas | Select-Object -First 6) -join ', ') + (' y {0} más' -f ($cosas.Count - 6)) }
        $ocupado = if ($volumen) { ', {0} ocupados' -f (Format-Tamano ($volumen.Size - $volumen.SizeRemaining)) } else { '' }
        Write-Linea ('    Unidad {0}:{1} — {2}' -f $letra, $ocupado, $contenido)
    }
    # ── Sin borrarla: no hace falta ni confirmación ni permisos ──────────────
    if ($SinBorrar) {
        if ($Imagen) { throw '-SinBorrar y -Imagen no se pueden combinar: volcar la imagen borra la memoria.' }
        $posibles = if ($elegida) { @($elegida) } else { @($letras) }
        $fat = @($posibles | Where-Object { "$((Get-Volume -DriveLetter $_ -ErrorAction SilentlyContinue).FileSystem)" -eq 'FAT32' })
        if ($fat.Count -eq 0) {
            throw 'Sin borrarla solo sirve una memoria con formato FAT32, y esta no lo tiene. Quita -SinBorrar para prepararla entera.'
        }
        Write-Linea '    Forma:    copiando los archivos sin borrar la memoria: arranca en equipos UEFI'
        Write-Linea ''
        Write-Paso ('Copiando UnaiOS a la unidad {0}:… (no desconectes la memoria)' -f $fat[0])
        Copy-ImagenPorArchivos $Iso ('{0}:\' -f $fat[0]) $true
        Write-Paso ('Memoria lista en la unidad {0}: — arranca en equipos UEFI, también con arranque seguro.' -f $fat[0])
        Write-Despedida
        return
    }

    $forma = if ($Imagen) { 'volcando la imagen: arranca en equipos UEFI y BIOS' } else { 'copiando los archivos: arranca en equipos UEFI' }
    Write-Linea ('    Forma:    {0}' -f $forma)
    Write-Linea ''
    Write-Linea '    Se borrará TODO lo que hay en la memoria.' Yellow

    if (-not $Si) {
        $respuesta = Read-Host '    Escribe BORRAR para continuar (cualquier otra cosa cancela)'
        if ($respuesta -cne 'BORRAR') {
            Write-Linea 'Cancelado: no se ha tocado la memoria.'
            return
        }
    }

    # ── Permisos de administrador ────────────────────────────────────────────
    $identidad = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $identidad.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        $registroHijo = Join-Path ([IO.Path]::GetTempPath()) ('unaios-grabar-usb-{0}.txt' -f $PID)
        Remove-Item -LiteralPath $registroHijo -ErrorAction SilentlyContinue
        $argumentos = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath),
                        '-Disco', $d.Number, '-Huella', (Get-HuellaDeDisco $d), '-Iso', ('"{0}"' -f $Iso),
                        '-Si', '-Registro', ('"{0}"' -f $registroHijo))
        if ($Imagen) { $argumentos += '-Imagen' }
        if ($SinComprobar) { $argumentos += '-SinComprobar' }
        Write-Step 'Windows va a pedir permiso de administrador (hace falta para preparar la memoria)…'
        try {
            [void](Start-Process -FilePath 'powershell.exe' -ArgumentList $argumentos -Verb RunAs -PassThru -Wait)
        } catch {
            throw ('No se ha concedido el permiso de administrador: no se ha tocado la memoria. ' +
                   'El aviso de Windows caduca a los dos minutos y a veces aparece minimizado, ' +
                   'como un escudo que parpadea en la barra de tareas.')
        }
        $lineas = @()
        if (Test-Path -LiteralPath $registroHijo) {
            $lineas = @(Get-Content -LiteralPath $registroHijo -Encoding UTF8)
            Remove-Item -LiteralPath $registroHijo -ErrorAction SilentlyContinue
        }
        # Lo anterior a la petición de permiso ya se ha visto aquí: se enseña el resto.
        $desde = [Array]::IndexOf($lineas, '[grabación]')
        $lineas | Select-Object -Skip ($desde + 1) | Where-Object { $_ -ne '[hecho]' } | ForEach-Object { Write-Host $_ }
        if ($lineas -notcontains '[hecho]') { throw 'La memoria no ha quedado preparada.' }
        return
    }

    # ── Manos a la obra ──────────────────────────────────────────────────────
    # Las dos marcas son para quien lanzó este proceso: dicen dónde empieza lo
    # que aún no ha visto y que se ha llegado al final.
    if ($Registro) { Add-Content -LiteralPath $Registro -Value '[grabación]' -Encoding UTF8 }
    if ($Imagen) {
        Write-ImagenEnDisco $d $Iso
        Write-Paso 'Memoria lista: arranca en equipos UEFI y BIOS.'
        Write-Linea '    Si Windows propone formatearla, cancela: no entiende su contenido, pero está bien.'
    } else {
        Write-Paso 'Preparando la memoria (una partición FAT32)…'
        $letra = Initialize-Memoria $d
        Write-Paso ('Copiando UnaiOS a la unidad {0}:… (no desconectes la memoria)' -f $letra)
        Copy-ImagenPorArchivos $Iso ('{0}:\' -f $letra)
        try { Write-VolumeCache -DriveLetter $letra -ErrorAction SilentlyContinue } catch { }
        Write-Paso ('Memoria lista en la unidad {0}: — arranca en equipos UEFI, también con arranque seguro.' -f $letra)
    }
    Write-Despedida
    if ($Registro) { Add-Content -LiteralPath $Registro -Value '[hecho]' -Encoding UTF8 }
}

if ($Registro) {
    # Lanzado por el propio guion con permisos de administrador: el resultado se
    # deja en el registro, que es lo que lee quien lo lanzó.
    try {
        Invoke-Grabacion
    } catch {
        Write-Linea ('ERROR: {0}' -f $_.Exception.Message) Red
        Start-Sleep -Seconds 4
        exit 1
    }
} else {
    Invoke-Grabacion
}
