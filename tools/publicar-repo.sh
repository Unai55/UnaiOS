#!/bin/bash
# UnaiOS — prepara lo que se publica como actualización.
#
#   publicar-repo.sh REPOSITORIO
#
#   REPOSITORIO   carpeta que se publica (la rama gh-pages de GitHub); el
#                 repositorio APT queda en REPOSITORIO/apt
#
# Construye los paquetes propios con el estado actual de las fuentes y los
# añade, firmados, al repositorio. No sube nada a ningún sitio: de eso se
# ocupa publicar.ps1 (o, a mano, un «git push» de esa carpeta).
#
# Variables: UNAIOS_CLAVE (clave privada de firma; por defecto
#            .claves/unaios-repositorio.clave-privada.asc en la carpeta del
#            proyecto) y UNAIOS_WORK (como en build-iso.sh).
set -euo pipefail

RAIZ="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
[ -n "${1:-}" ] || { echo "Uso: publicar-repo.sh REPOSITORIO" >&2; exit 2; }
mkdir -p "$1"
REPO="$(cd "$1" && pwd)"
CLAVE="${UNAIOS_CLAVE:-$RAIZ/.claves/unaios-repositorio.clave-privada.asc}"
WORK="${UNAIOS_WORK:-/build/unaios}"
LLAVERO="$RAIZ/distro/config/includes.chroot/usr/share/keyrings/unaios-archive-keyring.gpg"

# La clave va primero: si se crea ahora, su parte pública tiene que estar en
# las fuentes antes de construir los paquetes, que la llevan dentro.
bash "$RAIZ/tools/repo-clave.sh" "$CLAVE" "$LLAVERO"
bash "$RAIZ/tools/build-iso.sh" --solo-paquetes
bash "$WORK/src/tools/build-repo.sh" "$WORK/paquetes" "$REPO" "$CLAVE"
