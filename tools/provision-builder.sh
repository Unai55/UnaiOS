#!/bin/bash
# Prepara la distro WSL "UnaiOS-Builder": instala las herramientas que compilan
# la ISO (live-build) y las que la prueban (QEMU + OVMF).
# Es idempotente: se puede ejecutar tantas veces como haga falta. Si nada ha
# cambiado desde la última vez termina al momento (--forzar lo repite todo).
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

MARCA=/var/lib/unaios-builder/provision.sha256
HUELLA=$(sha256sum "$(readlink -f "$0")" | cut -d' ' -f1)
if [ "${1:-}" != "--forzar" ] && [ -f "$MARCA" ] && [ "$(cat "$MARCA")" = "$HUELLA" ]; then
    echo "El entorno de compilación ya está preparado."
    exit 0
fi

if [ "$(id -u)" -ne 0 ]; then
    echo "Este script debe ejecutarse como root dentro de la distro constructora." >&2
    exit 1
fi

# No heredar el PATH de Windows: evita que las herramientas de compilación
# encuentren ejecutables de Windows y acelera cada búsqueda de comandos.
cat > /etc/wsl.conf <<'EOF'
[interop]
appendWindowsPath = false

[automount]
enabled = true
EOF

apt-get update -q
apt-get install -y -q --no-install-recommends \
    live-build debootstrap debian-archive-keyring apt-utils libeatmydata1 \
    ca-certificates curl wget rsync file cpio bzip2 xz-utils zstd gnupg binutils \
    squashfs-tools xorriso mtools dosfstools grub-common fontconfig \
    qemu-system-x86 qemu-utils ovmf socat \
    python3 python3-pil python3-numpy librsvg2-bin \
    python3-pyqt6 python3-pyqt6.qtsvg python3-pyqt6.qtquick qt6-svg-plugins \
    qml6-module-qtquick qml6-module-qtquick-window \
    python3-yaml python3-jsonschema cryptsetup-bin \
    qt6-l10n-tools xkb-data \
    fonts-inter fonts-jetbrains-mono fonts-noto-core \
    git less procps iproute2 netcat-openbsd

mkdir -p /build "$(dirname "$MARCA")"
echo "$HUELLA" > "$MARCA"

echo
echo "== Constructor listo =="
lb --version | sed 's/^/live-build /'
qemu-system-x86_64 --version | head -n1
if [ -e /dev/kvm ]; then
    echo "KVM: disponible (las pruebas en máquina virtual serán rápidas)"
else
    echo "KVM: no disponible (las pruebas usarán emulación por software, más lenta)"
fi
