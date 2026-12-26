#!/bin/bash
# UnaiOS — monta y firma el repositorio APT de actualizaciones.
#
#   build-repo.sh PAQUETES REPOSITORIO CLAVE_PRIVADA
#
#   PAQUETES        carpeta con los .deb recién construidos (tools/build-deb.sh)
#   REPOSITORIO     carpeta que se publica (la rama gh-pages de GitHub); el
#                   repositorio APT queda en REPOSITORIO/apt
#   CLAVE_PRIVADA   archivo con la clave de firma (tools/repo-clave.sh)
#
# De cada paquete se publica solo la última versión. Si un paquete ya está
# publicado con la misma versión y el mismo contenido, se deja como está; si
# el contenido ha cambiado sin subir la versión, se detiene: los sistemas
# instalados no verían el cambio.
set -euo pipefail

PAQUETES="${1:?falta la carpeta de los paquetes}"
REPO="${2:?falta la carpeta del repositorio}"
PRIVADA="${3:?falta el archivo de la clave privada}"
FUENTES="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"

fallo() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

for tool in dpkg-deb apt-ftparchive gpg gzip; do
    command -v "$tool" >/dev/null 2>&1 || fallo "falta «$tool»; ejecuta tools/provision-builder.sh."
done
[ -s "$PRIVADA" ] || fallo "no encuentro la clave privada en $PRIVADA (tools/repo-clave.sh la crea)."
ls "$PAQUETES"/*.deb >/dev/null 2>&1 || fallo "no hay paquetes en $PAQUETES."

# shellcheck disable=SC1091
. "$FUENTES/distro/unaios.conf"
SERIE="$UNAIOS_REPO_SERIE"
APT="$REPO/apt"
TRABAJO=$(mktemp -d /tmp/unaios-repo.XXXXXX)
CASA="$TRABAJO/gnupg"
trap 'gpgconf --homedir "$CASA" --kill all >/dev/null 2>&1 || true; rm -rf "$TRABAJO"' EXIT

# Lo que identifica el contenido de un paquete: sus datos de control y las
# sumas de sus archivos (dos compilaciones iguales no dan el mismo .deb byte a
# byte, porque cambian las fechas).
contenido() {
    local destino="$TRABAJO/control.$RANDOM"
    dpkg-deb -e "$1" "$destino"
    ( cd "$destino" && find . -type f -printf '%P\0' | LC_ALL=C sort -z | xargs -0 sha256sum ) | sha256sum | cut -d' ' -f1
    rm -rf "$destino"
}

# ── Paquetes ───────────────────────────────────────────────────────────────�
echo "Repositorio ($APT):"
for deb in "$PAQUETES"/*.deb; do
    nombre=$(dpkg-deb -f "$deb" Package)
    version=$(dpkg-deb -f "$deb" Version)
    carpeta="$APT/pool/main/$nombre"
    destino="$carpeta/${nombre}_${version}_all.deb"
    mkdir -p "$carpeta"

    for publicado in "$carpeta"/*.deb; do
        [ -f "$publicado" ] || continue
        anterior=$(dpkg-deb -f "$publicado" Version)
        if [ "$anterior" = "$version" ]; then
            continue
        fi
        if dpkg --compare-versions "$anterior" gt "$version"; then
            fallo "$nombre $anterior ya está publicado y es posterior a $version: revisa la versión en distro/unaios.conf."
        fi
        rm -f "$publicado"
    done

    if [ -f "$destino" ]; then
        if [ "$(contenido "$destino")" = "$(contenido "$deb")" ]; then
            printf '  %-16s %-8s sin cambios\n' "$nombre" "$version"
            continue
        fi
        fallo "$nombre $version ya está publicado con otro contenido: sube su versión en distro/unaios.conf."
    fi
    cp -f "$deb" "$destino"
    printf '  %-16s %-8s NUEVO\n' "$nombre" "$version"
done

# ── Índices ────────────────────────────────────────────────────────────────�
# Uno por arquitectura. Los paquetes de UnaiOS valen para todas («all»), pero
# apt pide el índice de cada arquitectura que el sistema tiene activada, y
# UnaiOS activa también la de 32 bits (para los programas de Windows). Si el
# repositorio no la declarase, cada consulta acabaría con el aviso de que «no
# admite la arquitectura i386».
ARQUITECTURAS="$UNAIOS_ARCH${UNAIOS_ARCH_EXTRA:+ $UNAIOS_ARCH_EXTRA}"
for arquitectura in $ARQUITECTURAS; do
    binarios="$APT/dists/$SERIE/main/binary-$arquitectura"
    mkdir -p "$binarios"
    ( cd "$APT" && apt-ftparchive --arch "$arquitectura" packages pool > "$binarios/Packages" )
    gzip -9nc "$binarios/Packages" > "$binarios/Packages.gz"
done
BINARIOS="$APT/dists/$SERIE/main/binary-$UNAIOS_ARCH"

rm -f "$APT/dists/$SERIE/Release" "$APT/dists/$SERIE/Release.gpg" "$APT/dists/$SERIE/InRelease"
( cd "$APT" && apt-ftparchive \
    -o "APT::FTPArchive::Release::Origin=$UNAIOS_NAME" \
    -o "APT::FTPArchive::Release::Label=$UNAIOS_NAME" \
    -o "APT::FTPArchive::Release::Suite=$SERIE" \
    -o "APT::FTPArchive::Release::Codename=$SERIE" \
    -o "APT::FTPArchive::Release::Architectures=$ARQUITECTURAS" \
    -o "APT::FTPArchive::Release::Components=main" \
    -o "APT::FTPArchive::Release::Description=Actualizaciones de $UNAIOS_NAME" \
    release "dists/$SERIE" > "$TRABAJO/Release" )
mv "$TRABAJO/Release" "$APT/dists/$SERIE/Release"

# ── Firma ──────────────────────────────────────────────────────────────────�
mkdir -m 700 "$CASA"
GPG=(gpg --homedir "$CASA" --batch --quiet --no-tty)
"${GPG[@]}" --import "$PRIVADA"
"${GPG[@]}" --digest-algo SHA512 --clearsign -o "$APT/dists/$SERIE/InRelease" "$APT/dists/$SERIE/Release"
"${GPG[@]}" --digest-algo SHA512 --armor --detach-sign -o "$APT/dists/$SERIE/Release.gpg" "$APT/dists/$SERIE/Release"
"${GPG[@]}" --export > "$APT/unaios-archive-keyring.gpg"

LLAVERO="$FUENTES/distro/config/includes.chroot/usr/share/keyrings/unaios-archive-keyring.gpg"
cmp -s "$LLAVERO" "$APT/unaios-archive-keyring.gpg" ||
    fallo "la clave pública de las fuentes ($LLAVERO) no es la de la clave de firma: los sistemas rechazarían el repositorio."

# ── Página de presentación ─────────────────────────────────────────────────�
# GitHub Pages no debe pasar los archivos por Jekyll, ni git cambiarles los
# finales de línea: un índice firmado tiene que llegar byte a byte.
: > "$REPO/.nojekyll"
printf '%s\n' '* -text' > "$REPO/.gitattributes"
cat > "$REPO/index.html" <<EOF
<!doctype html>
<html lang="es">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Actualizaciones de $UNAIOS_NAME</title>
<style>
  body { font: 16px/1.6 system-ui, sans-serif; max-width: 46rem; margin: 3rem auto; padding: 0 1rem; color: #1c2333; }
  pre { background: #f2f4f8; padding: 1rem; border-radius: 8px; overflow-x: auto; }
  code { font-family: ui-monospace, "JetBrains Mono", monospace; font-size: .92em; }
  a { color: #3b6ee0; }
</style>
<h1>Actualizaciones de $UNAIOS_NAME</h1>
<p>Este es el repositorio de paquetes de <a href="$UNAIOS_WEB">$UNAIOS_NAME</a>. Los sistemas
instalados desde una imagen reciente ya lo tienen dado de alta y reciben de aquí las mejoras
propias de $UNAIOS_NAME junto con las de Debian (desde Discover o con
<code>sudo apt update &amp;&amp; sudo apt full-upgrade</code>).</p>
<p>Para darlo de alta en un sistema anterior, abre Konsole y ejecuta:</p>
<pre><code>sudo curl -fsSLo /usr/share/keyrings/unaios-archive-keyring.gpg $UNAIOS_REPO_URL/unaios-archive-keyring.gpg
printf '%s\n' 'Types: deb' 'URIs: $UNAIOS_REPO_URL' 'Suites: $SERIE' 'Components: main' 'Signed-By: /usr/share/keyrings/unaios-archive-keyring.gpg' | sudo tee /etc/apt/sources.list.d/unaios.sources
sudo apt update
sudo apt install unaios-sistema</code></pre>
<p>Huella de la clave de firma: <code>$("${GPG[@]}" --list-keys --with-colons | awk -F: '$1 == "fpr" { print $10; exit }')</code></p>
</html>
EOF

echo "Firmado. Paquetes publicados:"
awk '/^Package:/ { p = $2 } /^Version:/ { printf "  %s %s\n", p, $2 }' "$BINARIOS/Packages"
