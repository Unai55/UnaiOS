#!/bin/bash
# UnaiOS — compila la imagen ISO dentro del entorno de compilación.
#
# Se ejecuta como root en la distro «UnaiOS-Builder» (o en cualquier Debian 13
# con las herramientas de tools/provision-builder.sh instaladas):
#
#   bash /mnt/d/UnaiOS/tools/build-iso.sh [opciones]
#
#   --rapido          compresión ligera y fondos solo en 1080p (para pruebas)
#   --limpio          descarta también la caché de paquetes y de bootstrap
#   --solo-preparar   prepara el árbol de live-build y se detiene antes de compilar
#   --solo-paquetes   construye solo los paquetes propios (unaios-sistema y
#                     unaios-fondos) en UNAIOS_WORK/paquetes, sin tocar la imagen
#
# Variables: UNAIOS_SRC (fuentes, por defecto la carpeta que contiene tools/),
#            UNAIOS_WORK (trabajo en ext4, por defecto /build/unaios).
set -euo pipefail

RAPIDO=0
LIMPIO=0
SOLO_PREPARAR=0
SOLO_PAQUETES=0
for arg in "$@"; do
    case "$arg" in
        --rapido) RAPIDO=1 ;;
        --limpio) LIMPIO=1 ;;
        --solo-preparar) SOLO_PREPARAR=1 ;;
        --solo-paquetes) SOLO_PAQUETES=1 ;;
        -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Opción desconocida: $arg" >&2; exit 2 ;;
    esac
done

SRC="${UNAIOS_SRC:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"
WORK="${UNAIOS_WORK:-/build/unaios}"
STAGE="$WORK/src"
GEN="$WORK/gen"
LIVE="$WORK/live"
OUT="$SRC/out"

paso() { printf '\n\033[1;34m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
fallo() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || fallo "hay que ejecutarlo como root."
[ -f "$SRC/distro/unaios.conf" ] || fallo "no encuentro las fuentes de UnaiOS en $SRC."
for tool in lb debootstrap mksquashfs xorriso rsync python3 rsvg-convert grub-mkfont fc-match; do
    command -v "$tool" >/dev/null 2>&1 || fallo "falta «$tool»; ejecuta tools/provision-builder.sh."
done
case "$WORK" in /mnt/*) fallo "la carpeta de trabajo debe estar en un sistema de archivos Linux, no en $WORK." ;; esac

INICIO=$(date +%s)
mkdir -p "$STAGE" "$GEN" "$LIVE" "$OUT"

# ── 1. Fuentes ───────────────────────────────────────────────────────────────
paso "Copiando las fuentes a $STAGE"
# No se copian el entorno, los resultados ni la clave privada de firma; tampoco
# lo que git ignora solo en este equipo (.git/info/exclude), que no es del proyecto.
LOCALES=()
[ -f "$SRC/.git/info/exclude" ] && LOCALES=(--exclude-from="$SRC/.git/info/exclude")
rsync -a --delete --delete-excluded --chmod=D755,F644 \
    --exclude='/.builder/' --exclude='/out/' --exclude='/.git/' --exclude='/.claude/' \
    --exclude='/.claves/' ${LOCALES[@]+"${LOCALES[@]}"} \
    --exclude='__pycache__/' --exclude='*.pyc' \
    "$SRC/" "$STAGE/"

# Finales de línea de Unix en todo lo que sea texto.
find "$STAGE" -type f ! -name '*.gpg' ! -name '*.png' ! -name '*.jpg' -print0 |
    xargs -0 -r grep -lIZ $'\r' 2>/dev/null | xargs -0 -r sed -i 's/\r$//' || true

# Son ejecutables los archivos que empiezan por «#!».
find "$STAGE" -type f -exec awk 'FNR == 1 { if (substr($0, 1, 2) == "#!") print FILENAME; nextfile }' {} + 2>/dev/null |
    while IFS= read -r file; do chmod 755 "$file"; done

# shellcheck disable=SC1091
. "$STAGE/distro/unaios.conf"

# ── 2. Recursos gráficos ─────────────────────────────────────────────────────
paso "Generando los recursos gráficos"
HASH=$( { cd "$STAGE/branding" && find . -type f -print0 | sort -z | xargs -0 sha256sum; echo "rapido=$RAPIDO"; } | sha256sum | cut -d' ' -f1)
if [ -f "$GEN/.hash" ] && [ "$(cat "$GEN/.hash")" = "$HASH" ] && [ -d "$GEN/root" ]; then
    echo "Sin cambios: se reutilizan los ya generados."
else
    rm -rf "$GEN/root"
    if [ "$RAPIDO" = 1 ]; then
        python3 "$STAGE/branding/generate.py" "$GEN/root" --rapido
    else
        python3 "$STAGE/branding/generate.py" "$GEN/root"
    fi
    echo "$HASH" > "$GEN/.hash"
fi

# ── 3. Árbol del sistema y paquetes propios ──────────────────────────────────
# Los archivos propios de UnaiOS tal como quedan en el sistema: lo escrito a
# mano más lo generado. De este mismo árbol salen la imagen y los paquetes con
# los que se actualizan los sistemas ya instalados.
montar_arbol() {
    local destino="$1"
    mkdir -p "$destino"
    rsync -a "$STAGE/distro/config/includes.chroot/" "$destino/"
    rsync -a "$GEN/root/" "$destino/"

    # Traducciones propias del menú de arranque (distro/traducciones/arranque).
    python3 "$STAGE/tools/catalogos.py" "$destino"

    # La versión se escribe en un solo sitio, distro/unaios.conf, y de ahí pasa
    # a la identidad del sistema, a las herramientas propias y al instalador.
    sed -i -e "s/^PRETTY_NAME=.*/PRETTY_NAME=\"$UNAIOS_NAME $UNAIOS_VERSION ($UNAIOS_CODENAME)\"/" \
           -e "s/^VERSION_ID=.*/VERSION_ID=\"$UNAIOS_VERSION\"/" \
           -e "s/^VERSION=.*/VERSION=\"$UNAIOS_VERSION ($UNAIOS_CODENAME)\"/" \
        "$destino/usr/share/unaios/os-release"
    sed -i -e "s/^__version__ = .*/__version__ = \"$UNAIOS_VERSION\"/" \
           -e "s|^__web__ = .*|__web__ = \"$UNAIOS_WEB\"|" \
        "$destino/usr/lib/python3/dist-packages/unaios/__init__.py"
    sed -i -e "s/^\(    version: *\).*/\1$UNAIOS_VERSION «$UNAIOS_CODENAME»/" \
           -e "s/^\(    shortVersion: *\).*/\1\"$UNAIOS_VERSION\"/" \
           -e "s/^\(    versionedName: *\).*/\1$UNAIOS_NAME $UNAIOS_VERSION «$UNAIOS_CODENAME»/" \
           -e "s/^\(    shortVersionedName: *\).*/\1$UNAIOS_NAME $UNAIOS_VERSION/" \
        "$destino/etc/calamares/branding/unaios/branding.desc"

    # Repositorio de actualizaciones de UnaiOS. Se guarda aquí y no en
    # /etc/apt: lo da de alta el propio sistema al arrancar
    # (usr/lib/tmpfiles.d/unaios-repositorio.conf), de modo que mientras se
    # construye la imagen apt no lo consulta.
    mkdir -p "$destino/usr/share/unaios/apt"
    cat > "$destino/usr/share/unaios/apt/unaios.sources" <<EOF
# UnaiOS — repositorio de actualizaciones propio.
# Para dejar de recibirlas añade la línea «Enabled: no» (no borres el archivo).
Types: deb
URIs: ${UNAIOS_REPO_URL}
Suites: ${UNAIOS_REPO_SERIE}
Components: main
Signed-By: /usr/share/keyrings/unaios-archive-keyring.gpg
EOF
}

PAQUETES="$WORK/paquetes"
construir_paquetes() {
    bash "$STAGE/tools/build-deb.sh" "$1" "$PAQUETES"
}

if [ "$SOLO_PAQUETES" = 1 ]; then
    paso "Construyendo los paquetes propios en $PAQUETES"
    rm -rf "$WORK/arbol"
    montar_arbol "$WORK/arbol"
    construir_paquetes "$WORK/arbol"
    rm -rf "$WORK/arbol"
    exit 0
fi

# ── 4. Árbol de live-build ───────────────────────────────────────────────────
paso "Preparando el árbol de compilación en $LIVE"
cd "$LIVE"

# Restos de una compilación interrumpida.
awk -v base="$LIVE/" 'index($2, base) == 1 { print $2 }' /proc/mounts | sort -r | while IFS= read -r mount; do
    umount -l "$mount" 2>/dev/null || true
done

rsync -a --delete "$STAGE/distro/auto/" "$LIVE/auto/"
cp "$STAGE/distro/unaios.conf" "$LIVE/unaios.conf"

if [ -d "$LIVE/.build" ] || [ -d "$LIVE/chroot" ]; then
    if [ "$LIMPIO" = 1 ]; then lb clean --purge; else lb clean; fi
fi
rm -rf "$LIVE/config"
mkdir -p "$LIVE/config"
rsync -a --exclude='/includes.chroot/' "$STAGE/distro/config/" "$LIVE/config/"

INC="$LIVE/config/includes.chroot_after_packages"
montar_arbol "$INC"

# Traducciones del instalador, corregidas y completadas según
# distro/traducciones/instalador/reglas.json. Parten de las originales de
# Calamares, que se descargan una vez del repositorio de Debian (se comprueba
# su huella) y se guardan para las siguientes compilaciones.
idiomas_del_instalador() {
    local reglas="$STAGE/distro/traducciones/instalador/reglas.json" dato version url huella cache paquete
    dato() { python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); print(d["calamares"] if sys.argv[2] == "version" else d["fuentes"][sys.argv[2]])' "$reglas" "$1"; }
    version=$(dato version) && url=$(dato url) && huella=$(dato sha256) || return 1
    cache="$WORK/fuentes/calamares-$version"
    if [ ! -f "$cache/lang/calamares_es.ts" ]; then
        rm -rf "$cache" "$cache.tmp"
        mkdir -p "$cache.tmp/lang"
        paquete="$cache.tmp/fuentes.tar.gz"
        curl -fsSL --retry 3 -o "$paquete" "$url" || return 1
        echo "$huella  $paquete" | sha256sum -c --status || { echo "La huella de $url no coincide." >&2; return 1; }
        tar -xf "$paquete" -C "$cache.tmp/lang" --strip-components=2 --wildcards '*/lang/calamares_*.ts' || return 1
        rm -f "$paquete"
        mv "$cache.tmp" "$cache"
    fi
    python3 "$STAGE/tools/instalador-idiomas.py" "$cache/lang" "$INC"
}
if ! idiomas_del_instalador; then
    rm -rf "$INC/usr/share/calamares/lang"
    echo "AVISO: no se han podido preparar las traducciones corregidas del instalador;"
    echo "       se usarán las originales de Calamares (funciona igual, con alguna errata)."
fi

# El menú de arranque del medio usa el mismo tema que el sistema instalado.
BOOT="$LIVE/config/bootloaders/grub-pc"
mkdir -p "$BOOT/themes"
rm -rf "$BOOT/themes/unaios"
cp -a "$INC/usr/share/grub/themes/unaios" "$BOOT/themes/unaios"
cp "$INC/usr/share/grub/themes/unaios/background.png" "$BOOT/splash.png"

# Datos de la compilación, visibles luego en el sistema.
mkdir -p "$INC/usr/share/unaios"
{
    echo "UNAIOS_BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "UNAIOS_BUILD_MODE=$([ "$RAPIDO" = 1 ] && echo rapido || echo final)"
} > "$INC/usr/share/unaios/build-stamp"

# Los paquetes propios, construidos con este mismo árbol. La imagen los lleva
# ya instalados (los registra el gancho 9900-unaios-final): así el sistema
# sabe qué versión tiene y recibe las siguientes como una actualización más.
paso "Construyendo los paquetes propios"
construir_paquetes "$INC"
mkdir -p "$INC/usr/share/unaios/paquetes"
cp "$PAQUETES"/*.deb "$INC/usr/share/unaios/paquetes/"

if [ "$RAPIDO" = 1 ]; then
    export UNAIOS_ZSTD_LEVEL=3
fi

paso "Configurando live-build"
lb config

if [ "$SOLO_PREPARAR" = 1 ]; then
    echo "Árbol preparado en $LIVE (no se compila: --solo-preparar)."
    exit 0
fi

# ── 5. Compilación ───────────────────────────────────────────────────────────
paso "Compilando la imagen (puede tardar bastante la primera vez)"
rm -f "$LIVE"/*.iso

# Al instalar miles de paquetes, dpkg espera archivo por archivo a que el disco
# confirme cada escritura. En un disco mecánico eso multiplica el tiempo por
# diez y aquí no protege nada: si la compilación se interrumpe, se repite.
# Durante la fase «chroot» apt llama a dpkg a través de libeatmydata, que deja
# esas esperas sin efecto. En la imagen final no queda nada de esto.
ATAJO="$LIVE/chroot/.unaios-compilacion"
AJUSTE_ATAJO="$LIVE/chroot/etc/apt/apt.conf.d/99unaios-compilacion"

preparar_atajo() {
    local biblioteca
    biblioteca=$(find /usr/lib -name 'libeatmydata.so*' -type f 2>/dev/null | head -n 1)
    if [ -z "$biblioteca" ]; then
        echo "libeatmydata no está instalada: se compila sin acelerar la instalación de paquetes."
        return 0
    fi
    mkdir -p "$ATAJO"
    install -m 0644 "$biblioteca" "$ATAJO/libeatmydata.so"
    printf '%s\n' '#!/bin/sh' 'LD_PRELOAD=/.unaios-compilacion/libeatmydata.so' 'export LD_PRELOAD' \
        'exec /usr/bin/dpkg "$@"' > "$ATAJO/dpkg"
    chmod 755 "$ATAJO/dpkg"
    # Solo se usa si funciona tal cual dentro del sistema que se está construyendo.
    if [ "$(chroot "$LIVE/chroot" /.unaios-compilacion/dpkg --print-architecture 2>&1)" = "$UNAIOS_ARCH" ]; then
        echo 'Dir::Bin::dpkg "/.unaios-compilacion/dpkg";' > "$AJUSTE_ATAJO"
        echo "Instalación de paquetes acelerada (sin esperas de sincronización a disco)."
    else
        rm -rf "$ATAJO"
        echo "La aceleración de la instalación no funciona en este entorno: se compila sin ella."
    fi
}

retirar_atajo() {
    rm -rf "$ATAJO" "$AJUSTE_ATAJO"
}

# Las mismas fases que «lb build», con el atajo puesto solo durante «chroot».
compilar() {
    local estado=0
    lb bootstrap || return 1
    preparar_atajo
    lb chroot || estado=$?
    retirar_atajo
    [ "$estado" = 0 ] || return "$estado"
    lb installer && lb binary && lb source
}

compilar 2>&1 | tee "$LIVE/build.log" || true

ISO=$(find "$LIVE" -maxdepth 1 -name '*.iso' -print -quit)
if [ -z "$ISO" ]; then
    cp -f "$LIVE/build.log" "$OUT/build.log" 2>/dev/null || true
    fallo "la compilación no ha producido ninguna imagen. Revisa $OUT/build.log"
fi

# ── 6. Resultado ─────────────────────────────────────────────────────────────
paso "Copiando el resultado a $OUT"
NOMBRE="unaios-${UNAIOS_VERSION}-${UNAIOS_ARCH}.iso"
# Se copia con otro nombre y se cambia al final: si una máquina virtual está usando
# la imagen anterior (probar.cmd), sigue con ella en vez de leer una mezcla de las dos.
cp -f "$ISO" "$OUT/$NOMBRE.nueva"
if ! mv -f "$OUT/$NOMBRE.nueva" "$OUT/$NOMBRE" 2>/dev/null; then
    # Hay sistemas de archivos que no dejan sustituir un archivo que está abierto.
    cp -f "$OUT/$NOMBRE.nueva" "$OUT/$NOMBRE"
    rm -f "$OUT/$NOMBRE.nueva"
fi
( cd "$OUT" && sha256sum "$NOMBRE" > "$NOMBRE.sha256.nueva" && mv -f "$NOMBRE.sha256.nueva" "$NOMBRE.sha256" )
cp -f "$LIVE/build.log" "$OUT/build.log" 2>/dev/null || true
cp -f "$LIVE/chroot.packages.live" "$OUT/paquetes.txt" 2>/dev/null || true

FIN=$(date +%s)
printf '\n\033[1;32mHecho\033[0m en %d min %d s\n' $(((FIN - INICIO) / 60)) $(((FIN - INICIO) % 60))
ls -lh "$OUT/$NOMBRE"
cat "$OUT/$NOMBRE.sha256"
