#!/bin/bash
# UnaiOS — clave con la que se firma el repositorio de actualizaciones.
#
#   repo-clave.sh CLAVE_PRIVADA LLAVERO_PÚBLICO
#
#   CLAVE_PRIVADA     archivo con la clave privada (se crea si no existe)
#   LLAVERO_PÚBLICO   archivo con la clave pública, el que llevan los sistemas
#                     (distro/config/includes.chroot/usr/share/keyrings/…)
#
# La primera vez crea la clave. Después solo comprueba que el llavero público
# de las fuentes corresponde a la clave privada: si no coincidieran, los
# sistemas instalados rechazarían las actualizaciones.
#
# La clave privada no lleva contraseña (se usa sin nadie delante) y no debe
# salir del equipo: quien la tenga puede publicar actualizaciones que los
# sistemas instalados aceptarán. Guarda una copia en un lugar seguro; si se
# pierde hay que crear otra y volver a dar de alta el repositorio en cada
# sistema instalado.
set -euo pipefail

PRIVADA="${1:?falta el archivo de la clave privada}"
PUBLICA="${2:?falta el archivo del llavero público}"

fallo() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }
command -v gpg >/dev/null 2>&1 || fallo "falta «gpg»; ejecuta tools/provision-builder.sh."

# GnuPG exige una carpeta con permisos de Unix: se trabaja en una temporal.
CASA=$(mktemp -d /tmp/unaios-gpg.XXXXXX)
trap 'gpgconf --homedir "$CASA" --kill all >/dev/null 2>&1 || true; rm -rf "$CASA"' EXIT
chmod 700 "$CASA"
GPG=(gpg --homedir "$CASA" --batch --quiet --no-tty)

if [ ! -s "$PRIVADA" ]; then
    if [ -s "$PUBLICA" ]; then
        fallo "no encuentro la clave privada ($PRIVADA), pero las fuentes ya llevan
       la parte pública de una ($PUBLICA).
       Si la guardas en otro sitio, cópiala ahí. Si se ha perdido, o este proyecto es una
       copia del de otra persona, borra ese archivo público y vuelve a empezar: se creará
       una clave nueva. Los sistemas ya instalados dejarán de aceptar las actualizaciones
       hasta que den de alta el repositorio otra vez (docs/actualizar.md)."
    fi
    echo "Creando la clave de firma del repositorio…"
    cat > "$CASA/parametros" <<'EOF'
%no-protection
Key-Type: EDDSA
Key-Curve: ed25519
Key-Usage: sign
Name-Real: UnaiOS
Name-Comment: repositorio de actualizaciones
Expire-Date: 0
%commit
EOF
    "${GPG[@]}" --generate-key "$CASA/parametros"
    mkdir -p "$(dirname "$PRIVADA")"
    "${GPG[@]}" --armor --export-secret-keys > "$PRIVADA.nueva"
    mv -f "$PRIVADA.nueva" "$PRIVADA"
    mkdir -p "$(dirname "$PUBLICA")"
    "${GPG[@]}" --export > "$PUBLICA"
    echo "Clave creada. Privada: $PRIVADA"
else
    "${GPG[@]}" --import "$PRIVADA"
fi

huella_privada=$("${GPG[@]}" --list-secret-keys --with-colons | awk -F: '$1 == "fpr" { print $10; exit }')
[ -n "$huella_privada" ] || fallo "no se ha podido leer la clave privada de $PRIVADA."

if [ ! -s "$PUBLICA" ]; then
    mkdir -p "$(dirname "$PUBLICA")"
    "${GPG[@]}" --export > "$PUBLICA"
fi
huella_publica=$(gpg --homedir "$CASA" --batch --no-tty --show-keys --with-colons "$PUBLICA" 2>/dev/null |
    awk -F: '$1 == "fpr" { print $10; exit }')
[ "$huella_privada" = "$huella_publica" ] ||
    fallo "el llavero público ($PUBLICA) no corresponde a la clave privada ($PRIVADA)."

echo "Clave de firma: $huella_privada"
