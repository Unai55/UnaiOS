#!/bin/bash
# UnaiOS — construye los paquetes propios (unaios-sistema y unaios-fondos).
#
#   build-deb.sh ÁRBOL SALIDA
#
#   ÁRBOL    los archivos propios tal como quedan en el sistema: lo escrito a
#            mano en distro/config/includes.chroot más lo generado
#   SALIDA   carpeta donde se dejan los .deb (se vacía antes)
#
# Lo llaman tools/build-iso.sh (al compilar la imagen y con --solo-paquetes).
# Qué entra en cada paquete y qué se queda fuera: distro/paquetes/LEEME.md.
set -euo pipefail

ARBOL="${1:?falta la carpeta con el árbol del sistema}"
SALIDA="${2:?falta la carpeta de salida}"
FUENTES="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
DEFINICION="$FUENTES/distro/paquetes"
MODULO="$FUENTES/distro/config/includes.chroot/usr/lib/calamares/modules/unaios-prepare/main.py"

fallo() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || fallo "hay que ejecutarlo como root (los archivos del paquete son de root)."
[ -d "$ARBOL/usr/share/unaios" ] || fallo "$ARBOL no parece el árbol del sistema."
for tool in dpkg-deb rsync python3 md5sum; do
    command -v "$tool" >/dev/null 2>&1 || fallo "falta «$tool»; ejecuta tools/provision-builder.sh."
done

# shellcheck disable=SC1091
. "$FUENTES/distro/unaios.conf"

mkdir -p "$SALIDA"
rm -f "$SALIDA"/*.deb
TRABAJO=$(mktemp -d "$SALIDA/.trabajo.XXXXXX")
trap 'rm -rf "$TRABAJO"' EXIT

# ── Qué se queda fuera ──────────────────────────────────────────────────────
# Lo que solo sirve en el medio de instalación (la lista es la del instalador,
# que es quien lo retira del sistema instalado) y las rutas de excluir.txt.
{
    python3 - "$MODULO" <<'PYFIN'
import ast
import sys

arbol = ast.parse(open(sys.argv[1], encoding="utf-8").read())
for nodo in arbol.body:
    if isinstance(nodo, ast.Assign) and any(
            isinstance(destino, ast.Name) and destino.id == "ARCHIVOS_DEL_MEDIO" for destino in nodo.targets):
        for ruta in ast.literal_eval(nodo.value):
            print(ruta)
        break
else:
    sys.exit("no encuentro ARCHIVOS_DEL_MEDIO en " + sys.argv[1])
PYFIN
    sed -e 's/#.*//' -e 's/[[:space:]]*$//' -e '/^$/d' "$DEFINICION/excluir.txt"
} | sed -e 's#^/*#/#' > "$TRABAJO/excluir"

SISTEMA="$TRABAJO/unaios-sistema"
FONDOS="$TRABAJO/unaios-fondos"
mkdir -p "$SISTEMA" "$FONDOS/usr/share"
rsync -a --exclude-from="$TRABAJO/excluir" "$ARBOL/" "$SISTEMA/"

# Los fondos van en su propio paquete.
if [ -d "$SISTEMA/usr/share/wallpapers" ]; then
    mv "$SISTEMA/usr/share/wallpapers" "$FONDOS/usr/share/wallpapers"
else
    fallo "el árbol no trae fondos de pantalla (usr/share/wallpapers)."
fi

# Carpetas que se han quedado vacías al apartar lo anterior.
find "$SISTEMA" "$FONDOS" -depth -type d -empty -delete

# ── Permisos ────────────────────────────────────────────────────────────────
chown -R root:root "$SISTEMA" "$FONDOS"
find "$SISTEMA" "$FONDOS" -type d -exec chmod 755 {} +
# sudo exige que sus archivos no sean legibles por todos.
find "$SISTEMA/etc/sudoers.d" -type f -exec chmod 0440 {} + 2>/dev/null || true

# ── Empaquetado ─────────────────────────────────────────────────────────────
empaquetar() {
    local nombre="$1" version="$2" raiz="$TRABAJO/$1" tamano guion
    [ -n "$version" ] || fallo "falta la versión de $nombre en distro/unaios.conf."
    [ -n "$(find "$raiz" -type f -print -quit)" ] || fallo "el paquete $nombre saldría vacío."

    tamano=$(du -sk "$raiz" | cut -f1)
    mkdir -p "$raiz/DEBIAN"
    sed -e "s|@VERSION@|$version|" -e "s|@MANTENEDOR@|$UNAIOS_MANTENEDOR|" \
        -e "s|@TAMANO@|$tamano|" -e "s|@WEB@|$UNAIOS_WEB|" \
        "$DEFINICION/$nombre/control" > "$raiz/DEBIAN/control"
    for guion in preinst postinst prerm postrm; do
        if [ -f "$DEFINICION/$nombre/$guion" ]; then
            install -m 0755 "$DEFINICION/$nombre/$guion" "$raiz/DEBIAN/$guion"
        fi
    done
    ( cd "$raiz" && find . -type f ! -path './DEBIAN/*' -printf '%P\0' | LC_ALL=C sort -z |
        xargs -0 -r md5sum > DEBIAN/md5sums )
    chmod 0644 "$raiz/DEBIAN/control" "$raiz/DEBIAN/md5sums"

    dpkg-deb --root-owner-group -Zxz --build "$raiz" "$SALIDA/${nombre}_${version}_all.deb" >/dev/null
    printf '  %-16s %-8s %5s KB  %s archivos\n' "$nombre" "$version" \
        "$(( $(stat -c %s "$SALIDA/${nombre}_${version}_all.deb") / 1024 ))" "$(wc -l < "$raiz/DEBIAN/md5sums")"
}

echo "Paquetes:"
empaquetar unaios-fondos "${UNAIOS_FONDOS_VERSION:-}"
empaquetar unaios-sistema "${UNAIOS_SISTEMA_VERSION:-}"
