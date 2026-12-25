#!/bin/bash
# Comprueba que todos los paquetes de las listas existen en la base elegida y
# que el conjunto se puede instalar sin conflictos, sin compilar nada.
# Usa un estado de apt aparte, así que no altera el constructor.
#
# Uso: check-packages.sh [directorio-del-proyecto]
set -euo pipefail

PROJECT="${1:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"
# shellcheck disable=SC1091
. "${PROJECT}/distro/unaios.conf"

WORK=/build/aptcheck
mkdir -p "${WORK}"/{state/lists/partial,cache/archives/partial,etc/apt.conf.d,etc/preferences.d}
: > "${WORK}/status"

cat > "${WORK}/etc/sources.list" <<EOF
deb ${UNAIOS_MIRROR} ${UNAIOS_BASE} main contrib non-free non-free-firmware
deb ${UNAIOS_MIRROR} ${UNAIOS_BASE}-updates main contrib non-free non-free-firmware
deb ${UNAIOS_MIRROR_SECURITY} ${UNAIOS_BASE}-security main contrib non-free non-free-firmware
EOF

APT_OPTS=(
    -o "Dir::State=${WORK}/state"
    -o "Dir::State::status=${WORK}/status"
    -o "Dir::Cache=${WORK}/cache"
    -o "Dir::Etc::sourcelist=${WORK}/etc/sources.list"
    -o "Dir::Etc::sourceparts=/dev/null"
    -o "Dir::Etc::preferencesparts=${WORK}/etc/preferences.d"
    -o "APT::Architecture=amd64"
    -o "APT::Architectures::=amd64"
    -o "APT::Architectures::=i386"
    -o "APT::Install-Recommends=true"
    -o "Acquire::Languages=none"
)

echo "== Actualizando índices (${UNAIOS_BASE}) =="
apt-get "${APT_OPTS[@]}" update -q 2>&1 | tail -n 3

mapfile -t PACKAGES < <(
    cat "${PROJECT}"/distro/config/package-lists/*.list.chroot |
        sed -e 's/#.*//' -e 's/[[:space:]]*$//' | grep -v '^$' | sort -u
)
echo "== ${#PACKAGES[@]} paquetes en las listas =="

MISSING=0
for pkg in "${PACKAGES[@]}"; do
    if ! apt-cache "${APT_OPTS[@]}" show "${pkg}" >/dev/null 2>&1; then
        echo "  NO EXISTE: ${pkg}"
        MISSING=$((MISSING + 1))
    fi
done
if [ "${MISSING}" -gt 0 ]; then
    echo "== ${MISSING} paquetes no existen en ${UNAIOS_BASE} =="
    exit 1
fi
echo "== Todos los paquetes existen =="

EXTRA=("$@")
EXTRA=("${EXTRA[@]:1}")

echo "== Simulando la instalación completa =="
if ! apt-get "${APT_OPTS[@]}" -s install linux-image-amd64 "${PACKAGES[@]}" "${EXTRA[@]}" > "${WORK}/simulacion.log" 2>&1; then
    tail -n 40 "${WORK}/simulacion.log"
    echo "== La simulación ha fallado =="
    exit 1
fi
grep -E '^[0-9]+ (upgraded|actualizados)|^Need to get|^After this operation|newly installed' "${WORK}/simulacion.log" || true
echo "Paquetes que se instalarían: $(grep -c '^Inst ' "${WORK}/simulacion.log")"
