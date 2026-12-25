#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# UnaiOS — módulo «unaios-prepare» del instalador (Calamares).
#
# Se ejecuta cuando el sistema ya está copiado en el disco y configurado
# (usuario, idioma, teclado…), justo antes de instalar el cargador de arranque.
# Deja el sistema como debe quedar en un equipo de verdad:
#
#   1. decide si el equipo podrá hibernar y completa el cifrado de disco
#      (crypttab, llaves y compatibilidad con GRUB);
#   2. deja configurada la hibernación, o la desactiva si no es posible;
#   3. retira el instalador y las piezas del medio en vivo;
#   4. comprueba que se sabe dónde va el cargador de arranque e instala el
#      paquete de GRUB que corresponde al equipo (BIOS o UEFI);
#   5. regenera el initramfs con todo lo anterior.
#
# Nada de lo que hace necesita conexión a Internet. Las contraseñas de cifrado
# solo se pasan a cryptsetup por su entrada estándar: nunca van en la línea de
# órdenes ni en el registro.

import glob
import json
import os
import re
import shutil
import signal
import subprocess

import libcalamares

# Paquetes que solo tienen sentido en el medio de instalación.
PAQUETES_DEL_MEDIO = (
    "calamares",
    "calamares-settings-debian",
    "live-boot",
    "live-boot-doc",
    "live-boot-initramfs-tools",
    "live-config",
    "live-config-doc",
    "live-config-systemd",
    "live-tools",
)

# Archivos propios de UnaiOS que solo sirven en el medio de instalación.
ARCHIVOS_DEL_MEDIO = (
    "usr/bin/unaios-instalar",
    "usr/lib/unaios/instalador-root",
    "usr/lib/unaios/sesion-en-vivo",
    "usr/share/polkit-1/actions/org.unaios.instalador.policy",
    "usr/share/applications/unaios-instalador.desktop",
    "etc/xdg/autostart/unaios-sesion-en-vivo.desktop",
    "usr/lib/live/config/2000-unaios-live",
    "usr/lib/systemd/system/apt-daily.timer.d/10-unaios-live.conf",
    "usr/lib/systemd/system/apt-daily-upgrade.timer.d/10-unaios-live.conf",
    "etc/calamares",
    "usr/lib/calamares",
    "usr/share/calamares",
)

# Carpetas que se borran si, tras lo anterior, quedan vacías.
CARPETAS_DEL_MEDIO = (
    "usr/lib/systemd/system/apt-daily.timer.d",
    "usr/lib/systemd/system/apt-daily-upgrade.timer.d",
    "usr/lib/live/config",
    "usr/lib/live",
)

# Si la limpieza automática de dependencias quisiera llevarse algo de esto,
# no se hace: es preferible dejar unos megas de más que un sistema cojo.
PROTEGIDOS = re.compile(
    r"^(linux-|grub|shim|systemd|udev|dbus|libc6|libc-bin|apt|dpkg|base-|bash|coreutils|"
    r"plasma|kde|kwin|sddm|kf6|libkf6|qt6|libqt6|qml6|firmware|network-manager|pipewire|"
    r"wireplumber|xserver|xwayland|mesa|libgl|libegl|cryptsetup|lvm2|btrfs|xfsprogs|f2fs|"
    r"e2fsprogs|dosfstools|initramfs|plymouth|sudo|polkit|pkexec|flatpak|wine|firefox|"
    r"libreoffice|python3|unaios|locales|console-setup|keyboard-configuration|efibootmgr|"
    r"mokutil|os-prober|ufw|apparmor|cups|bluez|fonts-|papirus|breeze)"
)
MAXIMO_A_LIMPIAR = 60

ENTORNO = {
    "DEBIAN_FRONTEND": "noninteractive",
    "DEBCONF_NONINTERACTIVE_SEEN": "true",
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
    "HOME": "/root",
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
}

IDIOMAS_EN_ESPANOL = ("es", "ca", "gl", "eu", "ast")
ETAPA = {"texto": ""}


class ErrorDePreparacion(Exception):
    """Fallo que impide dejar un sistema capaz de arrancar."""

    def __init__(self, titulo, detalle):
        super().__init__(titulo)
        self.titulo = titulo
        self.detalle = detalle


# ── Textos ───────────────────────────────────────────────────────────────────

def texto(es, en):
    """Devuelve el texto en español o en inglés según el idioma del instalador."""
    try:
        idiomas = libcalamares.utils.gettext_languages() or []
    except Exception:  # pylint: disable=broad-except
        idiomas = []
    primero = str(idiomas[0]).lower() if idiomas else "es"
    return es if re.split(r"[_.@-]", primero)[0] in IDIOMAS_EN_ESPANOL else en


def pretty_name():
    return texto("Preparando el sistema para su primer arranque",
                 "Preparing the system for its first start")


def pretty_status_message():
    return ETAPA["texto"] or pretty_name()


def etapa(es, en, progreso):
    ETAPA["texto"] = texto(es, en)
    try:
        libcalamares.job.setprogress(progreso)
    except Exception:  # pylint: disable=broad-except
        pass


def aviso(mensaje):
    libcalamares.utils.warning("unaios-prepare: {!s}".format(mensaje))


def nota(mensaje):
    libcalamares.utils.debug("unaios-prepare: {!s}".format(mensaje))


# ── Órdenes ──────────────────────────────────────────────────────────────────

def ejecutar(orden, entrada=None, limite=600, errores=True):
    """Ejecuta una orden y devuelve (código, salida). Nunca lanza excepciones.

    «entrada» son bytes para la entrada estándar (no se registran). Si se
    supera «limite» (segundos) se mata la orden con todos sus procesos hijos
    y el código devuelto es 124. Con errores=False la salida de error se
    descarta, para poder interpretar la salida normal."""
    nota("$ " + " ".join(orden))
    try:
        proceso = subprocess.Popen(
            orden,
            stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if errores else subprocess.DEVNULL,
            env=dict(os.environ, **ENTORNO),
            start_new_session=True,
        )
    except OSError as fallo:
        nota("no se pudo ejecutar: {!s}".format(fallo))
        return 127, str(fallo)
    try:
        salida, _nada = proceso.communicate(entrada, timeout=limite)
        codigo = proceso.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except OSError:
            pass
        salida, _nada = proceso.communicate()
        codigo = 124
    salida = (salida or b"").decode("utf-8", "replace")
    if codigo != 0:
        nota("código {} · {}".format(codigo, salida.strip()[-1500:]))
    return codigo, salida


def en_destino(raiz, orden, **opciones):
    """Ejecuta una orden dentro del sistema instalado."""
    return ejecutar(["chroot", raiz] + list(orden), **opciones)


def escribir(raiz, relativa, contenido, modo=0o644):
    ruta = os.path.join(raiz, relativa)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write(contenido)
    os.chmod(ruta, modo)


def borrar(raiz, relativas):
    for relativa in relativas:
        ruta = os.path.join(raiz, relativa)
        try:
            if os.path.isdir(ruta) and not os.path.islink(ruta):
                shutil.rmtree(ruta)
            elif os.path.lexists(ruta):
                os.remove(ruta)
        except OSError as fallo:
            aviso("no se pudo borrar {}: {!s}".format(relativa, fallo))


def protegido(funcion, *argumentos):
    """Ejecuta un paso que no es imprescindible: si falla, se avisa y se sigue."""
    try:
        return funcion(*argumentos)
    except Exception as fallo:  # pylint: disable=broad-except
        aviso("{}: {!s}".format(funcion.__name__, fallo))
        return None


# ── Particiones ──────────────────────────────────────────────────────────────

def particion_en(particiones, punto):
    for particion in particiones:
        if particion.get("mountPoint") == punto:
            return particion
    return None


def esta_cifrada(particion):
    return bool(particion and particion.get("luksMapperName"))


def es_intercambio(particion):
    return particion.get("fs") == "linuxswap" and bool(particion.get("claimed"))


def nombre_cifrado(particion):
    """Nombre con el que se abre una partición cifrada («luks-…»), o ''."""
    nombre = str((particion or {}).get("luksMapperName") or "")
    return nombre if re.fullmatch(r"[A-Za-z0-9_.+-]+", nombre) else ""


def tamano_de(dispositivo):
    """Tamaño en bytes de un dispositivo de bloques (0 si no se puede saber)."""
    if not dispositivo:
        return 0
    codigo, salida = ejecutar(["blockdev", "--getsize64", str(dispositivo)], limite=30, errores=False)
    try:
        return int(salida.strip()) if codigo == 0 else 0
    except ValueError:
        return 0


def memoria_del_equipo():
    """Memoria RAM del equipo, en bytes (0 si no se puede saber)."""
    try:
        with open("/proc/meminfo", "r", encoding="ascii", errors="replace") as archivo:
            for linea in archivo:
                if linea.startswith("MemTotal:"):
                    return int(linea.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


# ── 1. Cifrado ───────────────────────────────────────────────────────────────

def metadatos_luks2(dispositivo):
    """Descripción de un volumen LUKS2 tal como la guarda su cabecera.
    Devuelve None si no es LUKS2 o no se puede leer."""
    codigo, salida = ejecutar(["cryptsetup", "luksDump", "--dump-json-metadata", dispositivo],
                              limite=60, errores=False)
    if codigo != 0:
        return None
    try:
        datos = json.loads(salida)
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


def ranuras(dispositivo):
    """Ranuras de claves de un volumen LUKS2: {número: tipo de derivación}.
    Devuelve None si no es LUKS2 (LUKS1 siempre usa PBKDF2) o no se puede leer."""
    datos = metadatos_luks2(dispositivo)
    if datos is None:
        return None
    return {str(numero): str((ranura.get("kdf") or {}).get("type", ""))
            for numero, ranura in (datos.get("keyslots") or {}).items()}


def crear_llaves_secundarias(raiz, particiones, particion_raiz, omitir=None):
    """Con la raíz cifrada y /boot sin cifrar, el initramfs pide la contraseña
    para abrir la raíz. Para que no se vuelva a pedir por cada volumen cifrado
    adicional (intercambio, /home…), se les añade una llave guardada dentro
    de la propia raíz cifrada. «omitir» es una partición que no la necesita.

    La llave son 2048 bytes al azar: estirarla como si fuera una contraseña
    escrita a mano no la hace más segura y sí cuesta un par de segundos en cada
    arranque, así que se guarda con la derivación mínima y se anota su ranura
    para ir a ella directamente.

    Devuelve {nombre del volumen: (ruta de su llave, ranura o None)}."""
    llaves = {}
    carpeta = os.path.join(raiz, "etc/cryptsetup-keys.d")
    for particion in particiones:
        if particion is particion_raiz or particion is omitir or not esta_cifrada(particion):
            continue
        if not (particion.get("mountPoint") or es_intercambio(particion)):
            continue
        nombre = nombre_cifrado(particion)
        dispositivo = particion.get("device")
        frase = particion.get("luksPassphrase")
        if not frase or not dispositivo or not nombre:
            continue
        os.makedirs(carpeta, mode=0o700, exist_ok=True)
        os.chmod(carpeta, 0o700)
        ruta = os.path.join(carpeta, nombre + ".key")
        try:
            descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        except FileExistsError:
            continue
        with os.fdopen(descriptor, "wb") as archivo:
            archivo.write(os.urandom(2048))
        antes = ranuras(dispositivo)
        orden = ["cryptsetup", "luksAddKey", "--batch-mode", "--key-file=-"]
        codigo, _salida = ejecutar(
            orden + ["--pbkdf", "pbkdf2", "--pbkdf-force-iterations", "1000", dispositivo, ruta],
            entrada=str(frase).encode("utf-8"), limite=300)
        if codigo != 0:
            codigo, _salida = ejecutar(orden + [dispositivo, ruta],
                                       entrada=str(frase).encode("utf-8"), limite=300)
        if codigo != 0:
            os.remove(ruta)
            aviso("no se pudo añadir la llave de {}: se pedirá su contraseña al arrancar".format(nombre))
            continue
        despues = ranuras(dispositivo)
        nuevas = sorted(set(despues or {}) - set(antes or {})) if antes is not None else []
        ranura = nuevas[0] if len(nuevas) == 1 and nuevas[0].isdigit() else None
        llaves[nombre] = ("/etc/cryptsetup-keys.d/" + nombre + ".key", ranura)
    return llaves


def lineas_de_crypttab(raiz):
    """Líneas de /etc/crypttab del sistema instalado ([] si no existe)."""
    try:
        with open(os.path.join(raiz, "etc/crypttab"), "r", encoding="utf-8",
                  errors="replace") as archivo:
            return archivo.read().splitlines()
    except OSError:
        return []


def volumenes_en_crypttab(raiz):
    """Nombres de los volúmenes cifrados que describe /etc/crypttab."""
    nombres = set()
    for linea in lineas_de_crypttab(raiz):
        campos = linea.split()
        if len(campos) >= 3 and not campos[0].startswith("#"):
            nombres.add(campos[0])
    return nombres


def reescribir_crypttab(raiz, llaves, compartidos=()):
    """Completa /etc/crypttab, que Calamares deja a medias:
      · todas las líneas llevan «luks,discard» (TRIM en discos SSD);
      · las que usan la llave del initramfs llevan además «keyscript=/bin/cat»,
        que es como Debian la lee dentro del initramfs;
      · los volúmenes secundarios usan la llave creada para ellos, con su ranura;
      · «compartidos» (la raíz y el intercambio del que se reanuda tras
        hibernar) se abren los dos antes de montar nada, con una sola petición
        de contraseña: «decrypt_keyctl» la recuerda un minuto para el segundo.
        El intercambio lleva «initramfs» para que se abra ahí aunque nada más
        lo necesite."""
    ruta = os.path.join(raiz, "etc/crypttab")
    originales = lineas_de_crypttab(raiz)
    if not originales:
        return False
    de_ranura = ("key-slot=", "keyslot=")
    nuevas = []
    for linea in originales:
        campos = linea.split()
        if not campos or campos[0].startswith("#") or len(campos) < 3:
            nuevas.append(linea)
            continue
        nombre, dispositivo, clave = campos[:3]
        opciones = [opcion for opcion in (campos[3].split(",") if len(campos) > 3 else [])
                    if opcion and opcion != "initramfs" and not opcion.startswith("keyscript=")]
        for obligatoria in ("luks", "discard"):
            if obligatoria not in opciones:
                opciones.append(obligatoria)
        if nombre in compartidos:
            clave = "none"
            opciones = [opcion for opcion in opciones if not opcion.startswith(de_ranura)]
            opciones.append("keyscript=decrypt_keyctl")
            if nombre != compartidos[0]:
                opciones.append("initramfs")
        elif nombre in llaves and clave in ("none", "-", llaves[nombre][0]):
            clave, ranura = llaves[nombre]
            opciones = [opcion for opcion in opciones if not opcion.startswith(de_ranura)]
            if ranura is not None:
                opciones.append("key-slot=" + ranura)
        if clave == "/crypto_keyfile.bin":
            opciones.append("keyscript=/bin/cat")
        nuevas.append("{:21} {:<45} {} {}".format(nombre, dispositivo, clave, ",".join(opciones)))
    if nuevas == originales:
        return False
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write("\n".join(nuevas) + "\n")
    os.chmod(ruta, 0o600)
    return True


def ranuras_por_tipo(dispositivo):
    """Devuelve (ranuras con Argon2, ranuras con PBKDF2) de un volumen LUKS2,
    o None si no es LUKS2 (LUKS1 siempre usa PBKDF2)."""
    todas = ranuras(dispositivo)
    if todas is None:
        return None
    argon = sorted(numero for numero, tipo in todas.items() if tipo.startswith("argon2"))
    pbkdf = sorted(numero for numero, tipo in todas.items() if not tipo.startswith("argon2"))
    return argon, pbkdf


def hacer_legible_para_grub(particion):
    """GRUB sabe abrir LUKS2 solo si la contraseña está protegida con PBKDF2
    (cryptsetup usa Argon2 por omisión). Cuando /boot queda dentro del disco
    cifrado se convierte la ranura de la contraseña; los datos no se tocan."""
    dispositivo = particion.get("device")
    if not dispositivo:
        return
    tipos = ranuras_por_tipo(dispositivo)
    if tipos is None or not tipos[0]:
        return
    frase = particion.get("luksPassphrase")
    if frase:
        ejecutar(["cryptsetup", "luksConvertKey", "--batch-mode", "--pbkdf", "pbkdf2",
                  "--key-file=-", dispositivo],
                 entrada=str(frase).encode("utf-8"), limite=600)
    tipos = ranuras_por_tipo(dispositivo)
    if tipos is None or not tipos[1]:
        raise ErrorDePreparacion(
            texto("No se pudo preparar el disco cifrado",
                  "The encrypted disk could not be prepared"),
            texto("El cargador de arranque no podría abrir el disco cifrado, así que el "
                  "equipo no arrancaría. Repite la instalación; si usas el particionado "
                  "manual, crea una partición /boot sin cifrar.",
                  "The boot loader would not be able to open the encrypted disk, so the "
                  "computer would not start. Please repeat the installation; if you use "
                  "manual partitioning, create an unencrypted /boot partition."))


def aligerar_llave_del_arranque(raiz, particiones):
    """Cuando /boot está dentro del disco cifrado, el instalador añade a cada
    volumen una llave (/crypto_keyfile.bin, 2048 bytes al azar) que viaja en el
    initramfs para no pedir la contraseña dos veces. La guarda como si fuera
    una contraseña escrita a mano: con Argon2, que tarda un par de segundos y
    pide hasta 1 GB de memoria por volumen en cada arranque. Estirar una llave
    aleatoria no la hace más segura, así que se pasa a la derivación mínima.
    Devuelve los dispositivos cambiados."""
    llave = os.path.join(raiz, "crypto_keyfile.bin")
    cambiados = []
    for particion in particiones:
        dispositivo = particion.get("device")
        if not esta_cifrada(particion) or not dispositivo or dispositivo in cambiados:
            continue
        if ranuras(dispositivo) is None:
            continue
        codigo, _salida = ejecutar(
            ["cryptsetup", "luksConvertKey", "--batch-mode", "--pbkdf", "pbkdf2",
             "--pbkdf-force-iterations", "1000", "--key-file", llave, dispositivo], limite=300)
        if codigo == 0:
            cambiados.append(dispositivo)
    return cambiados


# GRUB abre el disco cifrado antes de poder leer nada de él, así que todo lo
# que necesite tiene que ir dentro de su primera pieza («core.img»). Al crearla,
# «grub-install» deduce el cifrado del volumen, pero de un LUKS2 no sabe leer
# qué algoritmos de resumen usa y solo incluye SHA-256; el particionador de
# Calamares crea los volúmenes con SHA-512. Sin ese módulo GRUB rechaza la
# contraseña aunque sea la correcta.
MODULOS_DE_RESUMEN = {
    "sha1": "gcry_sha1",
    "sha224": "gcry_sha256",
    "sha256": "gcry_sha256",
    "sha384": "gcry_sha512",
    "sha512": "gcry_sha512",
    "ripemd160": "gcry_rmd160",
    "whirlpool": "gcry_whirlpool",
}
MODULOS_QUE_GRUB_YA_INCLUYE = frozenset(("gcry_sha256",))
GRUB_INSTALL = "usr/sbin/grub-install"
GRUB_INSTALL_ORIGINAL = GRUB_INSTALL + ".distrib"

ENVOLTORIO_DE_GRUB = r"""#!/bin/sh
# UnaiOS — envoltorio de «grub-install», creado por el instalador.
#
# En este equipo /boot está dentro del disco cifrado y el arranque es de tipo
# BIOS: GRUB tiene que abrir el disco él solo, antes de poder leer nada de él,
# así que todo lo que necesita debe ir dentro de su primera pieza (core.img).
# «grub-install» no sabe deducir qué algoritmos de resumen usa un volumen
# LUKS2, y sin ellos GRUB rechaza la contraseña aunque sea la correcta. Este
# envoltorio los añade cada vez que se instala GRUB, también cuando lo hace
# una actualización del sistema.
#
# El programa original es @ORIGINAL@. Para deshacerlo:
#   sudo rm /@REAL@
#   sudo dpkg-divert --local --rename --remove /@REAL@
MODULOS="@MODULOS@"
ORIGINAL="@ORIGINAL@"

if [ ! -x "$ORIGINAL" ]; then
    echo "grub-install: no se encuentra $ORIGINAL" >&2
    exit 127
fi

objetivo=""
pedidos=""
previo=""
for argumento in "$@"; do
    case "$previo" in
        --target) objetivo=$argumento ;;
        --modules) pedidos=$argumento ;;
    esac
    case "$argumento" in
        --target=*) objetivo=${argumento#--target=} ;;
        --modules=*) pedidos=${argumento#--modules=} ;;
    esac
    previo=$argumento
done
if [ -z "$objetivo" ] && [ ! -d /sys/firmware/efi ]; then
    objetivo=i386-pc
fi

if [ "$objetivo" = i386-pc ]; then
    if [ -n "$pedidos" ]; then
        # Si se repite la opción vale la última: se le suman los pedidos.
        exec "$ORIGINAL" "$@" --modules="$pedidos $MODULOS"
    fi
    exec "$ORIGINAL" --modules="$MODULOS" "$@"
fi
exec "$ORIGINAL" "$@"
"""


def modulos_de_grub_para(datos):
    """Módulos de resumen que GRUB necesita para abrir con contraseña el volumen
    LUKS2 que describe «datos»: los de cada ranura que sabe usar (PBKDF2; las
    de Argon2 las salta) y el de la comprobación de la clave. Devuelve
    (módulos, algoritmos para los que GRUB no tiene módulo)."""
    resumenes = set()
    for ranura in (datos.get("keyslots") or {}).values():
        derivacion = ranura.get("kdf") or {}
        if str(derivacion.get("type") or "") != "pbkdf2":
            continue
        resumenes.add(str(derivacion.get("hash") or ""))
        resumenes.add(str((ranura.get("af") or {}).get("hash") or ""))
    for comprobacion in (datos.get("digests") or {}).values():
        resumenes.add(str(comprobacion.get("hash") or ""))
    resumenes.discard("")
    modulos = {MODULOS_DE_RESUMEN[resumen] for resumen in resumenes if resumen in MODULOS_DE_RESUMEN}
    return modulos, sorted(resumen for resumen in resumenes if resumen not in MODULOS_DE_RESUMEN)


def texto_del_envoltorio(modulos, original="/" + GRUB_INSTALL_ORIGINAL):
    return (ENVOLTORIO_DE_GRUB.replace("@MODULOS@", " ".join(modulos))
            .replace("@ORIGINAL@", original).replace("@REAL@", GRUB_INSTALL))


def instalar_envoltorio_de_grub(raiz, modulos):
    """Hace que «grub-install» incluya siempre «modulos» en un equipo BIOS. El
    programa original se aparta con dpkg-divert, que es la forma prevista en
    Debian: así las actualizaciones de GRUB siguen pasando por el envoltorio
    en vez de sustituirlo. Devuelve si quedó instalado."""
    carpeta = os.path.join(raiz, "usr/lib/grub/i386-pc")
    ausentes = [modulo for modulo in modulos
                if not os.path.isfile(os.path.join(carpeta, modulo + ".mod"))]
    if ausentes:
        aviso("GRUB no trae los módulos {}".format(", ".join(ausentes)))
        return False
    real = os.path.join(raiz, GRUB_INSTALL)
    original = os.path.join(raiz, GRUB_INSTALL_ORIGINAL)
    codigo, _salida = en_destino(
        raiz, ["dpkg-divert", "--local", "--rename", "--divert", "/" + GRUB_INSTALL_ORIGINAL,
               "--add", "/" + GRUB_INSTALL], limite=120)
    if codigo != 0 or not os.path.isfile(original):
        aviso("no se pudo apartar grub-install para añadirle los módulos de cifrado")
        return False
    provisional = real + ".unaios-nuevo"
    with open(provisional, "w", encoding="utf-8") as archivo:
        archivo.write(texto_del_envoltorio(modulos))
    os.chmod(provisional, 0o755)
    os.replace(provisional, real)
    return True


def preparar_grub_para_cifrado(raiz, particion):
    """Equipo BIOS con /boot dentro del disco cifrado: deja «grub-install»
    preparado para que GRUB pueda abrir el volumen. Devuelve los módulos que
    se añadirán ([] si no hace falta ninguno)."""
    dispositivo = (particion or {}).get("device")
    datos = metadatos_luks2(dispositivo) if dispositivo else None
    if datos is None:
        return []           # LUKS1: «grub-install» lo deduce todo él solo.
    necesarios, sin_modulo = modulos_de_grub_para(datos)
    if not sin_modulo and necesarios <= MODULOS_QUE_GRUB_YA_INCLUYE:
        return []
    if sin_modulo:
        aviso("GRUB no sabe usar {}".format(", ".join(sin_modulo)))
    elif instalar_envoltorio_de_grub(raiz, sorted(necesarios)):
        return sorted(necesarios)
    raise ErrorDePreparacion(
        texto("No se pudo preparar el disco cifrado",
              "The encrypted disk could not be prepared"),
        texto("El cargador de arranque no podría abrir el disco cifrado, así que el "
              "equipo no arrancaría. Repite la instalación; si usas el particionado "
              "manual, crea una partición /boot sin cifrar.",
              "The boot loader would not be able to open the encrypted disk, so the "
              "computer would not start. Please repeat the installation; if you use "
              "manual partitioning, create an unencrypted /boot partition."))


def completar_cifrado(raiz, particiones, reanudacion):
    """«reanudacion» es la partición de intercambio desde la que se quiere
    reanudar tras hibernar (o None). Devuelve (si /boot queda dentro de un
    volumen cifrado, la partición de reanudación que de verdad se usará)."""
    particion_raiz = particion_en(particiones, "/")
    particion_boot = particion_en(particiones, "/boot")
    raiz_cifrada = esta_cifrada(particion_raiz)
    arranque_cifrado = esta_cifrada(particion_boot) if particion_boot else raiz_cifrada
    llave_inicial = os.path.isfile(os.path.join(raiz, "crypto_keyfile.bin"))

    # Para reanudar desde un intercambio cifrado hay que abrirlo antes de montar
    # la raíz, así que su llave no puede estar guardada en ella: se abre con la
    # misma contraseña que la raíz, pedida una sola vez.
    compartidos = ()
    if reanudacion is not None and esta_cifrada(reanudacion):
        pareja = (nombre_cifrado(particion_raiz), nombre_cifrado(reanudacion))
        if all(pareja) and set(pareja) <= volumenes_en_crypttab(raiz):
            compartidos = pareja
        else:
            aviso("crypttab no describe la raíz y el intercambio cifrados: no habrá hibernación")
            reanudacion = None

    llaves = {}
    if raiz_cifrada and not llave_inicial:
        llaves = crear_llaves_secundarias(raiz, particiones, particion_raiz,
                                          omitir=reanudacion if compartidos else None)
    reescribir_crypttab(raiz, llaves, compartidos)

    if llave_inicial:
        # La llave viaja dentro del initramfs: que solo lo lea el administrador.
        escribir(raiz, "etc/initramfs-tools/conf.d/unaios-permisos", "UMASK=0077\n")
        protegido(aligerar_llave_del_arranque, raiz, particiones)

    if arranque_cifrado:
        hacer_legible_para_grub(particion_boot or particion_raiz)
    return arranque_cifrado, reanudacion


# ── 2. Hibernación y parámetros de arranque ──────────────────────────────────

SIN_HIBERNACION = """\
# UnaiOS — este equipo se instaló sin hibernación: no tiene una partición de
# intercambio preparada para guardar la memoria al apagar. Con esta línea el
# sistema no ofrece «Hibernar», que aquí no podría devolverte la sesión.
#
# Para activarla más adelante hace falta una partición de intercambio al menos
# tan grande como la memoria, indicarla en /etc/initramfs-tools/conf.d/resume,
# ejecutar «sudo update-initramfs -u» y borrar este archivo.
[Sleep]
AllowHibernation=no
"""


def nucleo_bloqueado():
    """Con el arranque seguro activo el núcleo trabaja «bloqueado» (lockdown)
    y, entre otras cosas, no permite hibernar."""
    try:
        with open("/sys/kernel/security/lockdown", "r", encoding="ascii",
                  errors="replace") as archivo:
            estado = archivo.read()
    except OSError:
        return False
    return "[integrity]" in estado or "[confidentiality]" in estado


def grafica_sin_hibernacion():
    """La tarjeta gráfica «virtio» de las máquinas virtuales no sabe volver de
    la hibernación con este núcleo: la sesión se pierde al poco de reanudar."""
    return bool(glob.glob("/sys/bus/virtio/drivers/virtio_gpu/virtio*"))


def elegir_reanudacion(raiz, particiones, eleccion):
    """Decide si el equipo podrá hibernar. Devuelve la partición de intercambio
    desde la que reanudará, o None si no habrá hibernación.

    Se quiere hibernación cuando así se pidió en el instalador («Con swap y
    con hibernación») o, si las particiones se hicieron a mano, cuando el
    intercambio es al menos tan grande como la memoria. Y solo se configura
    donde funciona y es seguro: lo que se guarda al hibernar es la memoria
    entera, con las claves del disco dentro."""
    candidatas = [particion for particion in particiones
                  if es_intercambio(particion) and particion.get("device")]
    if not candidatas:
        return None
    intercambio = max(candidatas, key=lambda particion: tamano_de(particion.get("device")))

    eleccion = eleccion if isinstance(eleccion, dict) else {}
    if str(eleccion.get("install") or "") == "erase":
        if str(eleccion.get("swap") or "") != "suspend":
            nota("hibernación: no se pidió en el instalador")
            return None
    else:
        memoria = memoria_del_equipo()
        if not memoria or tamano_de(intercambio.get("device")) < memoria:
            nota("hibernación: el intercambio es menor que la memoria")
            return None

    particion_raiz = particion_en(particiones, "/")
    if nucleo_bloqueado():
        nota("hibernación: el arranque seguro no la permite")
        return None
    if grafica_sin_hibernacion():
        nota("hibernación: la tarjeta gráfica de esta máquina virtual no la admite")
        return None
    if esta_cifrada(particion_raiz) != esta_cifrada(intercambio):
        nota("hibernación: la raíz y el intercambio no están cifrados por igual")
        return None
    if esta_cifrada(intercambio):
        if os.path.isfile(os.path.join(raiz, "crypto_keyfile.bin")):
            nota("hibernación: no se configura cuando /boot está dentro del disco cifrado")
            return None
        if not nombre_cifrado(intercambio) or not nombre_cifrado(particion_raiz):
            return None
    elif not re.fullmatch(r"[0-9A-Fa-f-]{8,40}", str(intercambio.get("uuid") or "")):
        return None
    return intercambio


def configurar_reanudacion(raiz, reanudacion):
    """Indica al initramfs de dónde reanudar («none» si no hay hibernación: así
    el arranque no espera a un dispositivo que no va a aparecer) y, si no la
    hay, retira «Hibernar» de los menús. Devuelve el origen de la reanudación
    tal como lo entiende el arranque, o None."""
    if reanudacion is None:
        origen = None
    elif esta_cifrada(reanudacion):
        origen = "/dev/mapper/" + nombre_cifrado(reanudacion)
    else:
        origen = "UUID=" + str(reanudacion.get("uuid"))
    escribir(raiz, "etc/initramfs-tools/conf.d/resume", "RESUME={}\n".format(origen or "none"))
    relativa = "etc/systemd/sleep.conf.d/50-unaios-hibernacion.conf"
    if origen:
        borrar(raiz, [relativa])
    else:
        escribir(raiz, relativa, SIN_HIBERNACION)
    return origen


def arranque_en_modo_seguro():
    """True si el medio de instalación arrancó en «modo gráfico seguro», es
    decir, con «nomodeset» en la línea del núcleo."""
    try:
        with open("/proc/cmdline", "r", encoding="ascii", errors="replace") as archivo:
            return "nomodeset" in archivo.read().split()
    except OSError:
        return False


def escribir_ajustes_de_grub(raiz, arranque_cifrado, reanudacion, grafico_seguro=False):
    relativa = "etc/default/grub.d/55-unaios-instalacion.cfg"
    lineas = []
    if arranque_cifrado:
        lineas += ["# /boot está dentro del disco cifrado: GRUB tiene que abrirlo.",
                   "GRUB_ENABLE_CRYPTODISK=y", ""]
    if reanudacion:
        lineas += ["# Partición de intercambio desde la que se reanuda tras hibernar.",
                   'GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:+${GRUB_CMDLINE_LINUX_DEFAULT} }'
                   'resume=' + reanudacion + '"', ""]
    if grafico_seguro:
        # Quien instala desde el modo gráfico seguro es porque el arranque normal
        # no le daba imagen: el sistema instalado tiene que arrancar igual.
        lineas += ["# UnaiOS se instaló desde el «modo gráfico seguro» y arranca así: sin el",
                   "# controlador de vídeo (por eso el escritorio va sin aceleración). Cuando",
                   "# el equipo tenga un controlador que funcione, borra la línea siguiente,",
                   "# ejecuta «sudo update-grub» y reinicia.",
                   'GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:+${GRUB_CMDLINE_LINUX_DEFAULT} }'
                   'nomodeset"', ""]
    if not lineas:
        borrar(raiz, [relativa])
        return False
    cabecera = ["# UnaiOS — ajustes que el instalador ha deducido de este equipo.",
                "# Si cambias las particiones, revisa este archivo y ejecuta «sudo update-grub».",
                ""]
    escribir(raiz, relativa, "\n".join(cabecera + lineas))
    return True


# ── 3. Retirada del instalador ───────────────────────────────────────────────

def paquetes_instalados(raiz, nombres):
    _codigo, salida = en_destino(
        raiz, ["dpkg-query", "-W", "-f", "${Package}\\t${db:Status-Abbrev}\\n"] + list(nombres),
        limite=120, errores=False)
    instalados = []
    for linea in salida.splitlines():
        paquete, _separador, estado = linea.partition("\t")
        if paquete in nombres and estado.startswith("i") and paquete not in instalados:
            instalados.append(paquete)
    return instalados


def simular(raiz, orden):
    """Devuelve los paquetes que eliminaría una orden de apt-get, o None."""
    codigo, salida = en_destino(raiz, ["apt-get", "-s", "-o", "Debug::NoLocking=1"] + orden,
                                limite=300, errores=False)
    if codigo != 0:
        return None
    return sorted({linea.split()[1] for linea in salida.splitlines()
                   if linea.startswith(("Remv ", "Purg ")) and len(linea.split()) > 1})


def retirar_instalador(raiz):
    presentes = paquetes_instalados(raiz, PAQUETES_DEL_MEDIO)
    if presentes:
        afectados = simular(raiz, ["purge"] + presentes)
        if afectados is None:
            aviso("no se pudo calcular la retirada del instalador; se deja instalado")
        elif set(afectados) - set(presentes):
            aviso("retirar el instalador arrastraría {}; se deja instalado".format(
                ", ".join(sorted(set(afectados) - set(presentes)))))
        else:
            codigo, _salida = en_destino(
                raiz, ["apt-get", "-y", "-q", "-o", "Dpkg::Use-Pty=0", "purge"] + presentes,
                limite=1200)
            if codigo != 0:
                aviso("la retirada del instalador terminó con el código {}".format(codigo))

    borrar(raiz, ARCHIVOS_DEL_MEDIO)
    for relativa in CARPETAS_DEL_MEDIO:
        try:
            os.rmdir(os.path.join(raiz, relativa))
        except OSError:
            pass

    # Dependencias que ya no usa nadie, solo si no hay sorpresas.
    sobrantes = simular(raiz, ["autoremove", "--purge"])
    if not sobrantes:
        return
    delicados = [paquete for paquete in sobrantes if PROTEGIDOS.match(paquete)]
    if delicados or len(sobrantes) > MAXIMO_A_LIMPIAR:
        aviso("no se limpian dependencias ({} paquetes; delicados: {})".format(
            len(sobrantes), ", ".join(delicados) or "ninguno"))
        return
    en_destino(raiz, ["apt-get", "-y", "-q", "-o", "Dpkg::Use-Pty=0", "autoremove", "--purge"],
               limite=1200)


# ── 4. Cargador de arranque ──────────────────────────────────────────────────

DISCOS_QUE_NO_ARRANCAN = ("dm-", "md", "loop", "zram", "ram", "sr", "fd", "nbd")


def registro_de_la_sesion():
    """Texto del registro de esta sesión del instalador ('' si no se puede leer)."""
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    for ruta in (os.path.join(cache, "calamares/session.log"), "/root/.cache/calamares/session.log"):
        try:
            with open(ruta, "r", encoding="utf-8", errors="replace") as archivo:
                return archivo.read()
        except OSError:
            continue
    return ""


def es_disco(nodo):
    """¿Es un disco entero, de los que pueden llevar el cargador de arranque?"""
    nombre = os.path.basename(os.path.realpath(str(nodo)))
    return (bool(nombre) and os.path.isdir("/sys/block/" + nombre)
            and not nombre.startswith(DISCOS_QUE_NO_ARRANCAN))


def eleccion_de_cargador(registro):
    """Lo último que se eligió en el instalador como destino del cargador, según
    su registro: una ruta, '' si se eligió no instalarlo, o None si el
    instalador no llegó a anotar ninguna elección."""
    elecciones = re.findall(r'PCM::setBootLoaderInstallPath\s+"([^"\n]*)"', registro)
    return elecciones[-1] if elecciones else None


def disco_ofrecido(registro):
    """Disco que el particionado manual mostraba como destino del cargador
    mientras no se tocara: el primero de la lista de discos del instalador."""
    partes = registro.split("LIST OF DETECTED DEVICES:")
    if len(partes) < 2:
        return ""
    for linea in partes[-1].splitlines()[1:]:
        if "capacity" in linea and "node" in linea:      # cabecera de la tabla
            continue
        encontrado = re.search(r'\.\.\s+"(/dev/[^"\s]+)"\s+\d+\s', linea)
        if not encontrado:
            break
        if es_disco(encontrado.group(1)):
            return encontrado.group(1)
    return ""


def disco_de(dispositivo):
    """Disco entero sobre el que está un dispositivo (partición, volumen
    cifrado, volumen lógico…), o '' si no se puede saber."""
    if not dispositivo:
        return ""
    codigo, salida = ejecutar(["lsblk", "--noheadings", "--raw", "--inverse", "--output",
                               "NAME,TYPE", str(dispositivo)], limite=30, errores=False)
    if codigo != 0:
        return ""
    for linea in salida.splitlines():
        campos = linea.split()
        if len(campos) == 2 and campos[1] == "disk" and es_disco("/dev/" + campos[0]):
            return "/dev/" + campos[0]
    return ""


def recuperar_destino_del_cargador(particiones, firmware, cargador, registro):
    """En el particionado manual de un equipo BIOS, Calamares solo anota dónde
    instalar el cargador si se toca el desplegable «Instalar el gestor de
    arranque en». Si se deja como viene —lo normal—, no anota nada, el paso
    siguiente no instala GRUB y el equipo no arranca, sin ningún aviso.

    Aquí se recupera lo que se veía en pantalla. Elegir «No instalar el gestor
    de arranque» sí queda anotado, y se respeta. Devuelve el disco en el que
    debe ir el cargador, o None si no hay nada que corregir."""
    if firmware == "efi" or (cargador or {}).get("installPath"):
        return None
    if not registro:
        aviso("no se puede leer el registro del instalador: no se sabe dónde va el cargador")
        return None
    if eleccion_de_cargador(registro) == "":
        nota("cargador: se eligió no instalarlo")
        return None
    destino = disco_ofrecido(registro)
    if not destino:
        propia = particion_en(particiones, "/boot") or particion_en(particiones, "/")
        destino = disco_de((propia or {}).get("device"))
    if not destino:
        aviso("no se encuentra un disco para el cargador de arranque")
        return None
    return destino



def ruta_estable(dispositivo):
    """Nombre del disco que no cambia entre arranques (/dev/disk/by-id/…)."""
    if not dispositivo or not os.path.exists(dispositivo):
        return ""
    real = os.path.realpath(dispositivo)
    candidatos = [enlace for enlace in sorted(glob.glob("/dev/disk/by-id/*"))
                  if os.path.realpath(enlace) == real]
    for prefijo in ("ata-", "nvme-", "scsi-", "virtio-", "usb-", "mmc-"):
        for enlace in candidatos:
            nombre = os.path.basename(enlace)
            if nombre.startswith(prefijo) and not nombre.startswith(("nvme-eui.", "nvme-nvme.")):
                return enlace
    return candidatos[0] if candidatos else dispositivo


def instalar_paquete_de_grub(raiz, firmware, cargador):
    """La imagen trae los dos paquetes finales de GRUB sin instalar (no pueden
    convivir). Se instala el que corresponde, ya configurado, para que las
    futuras actualizaciones de GRUB se apliquen solas al disco de arranque."""
    objetivo = "grub-efi-amd64" if firmware == "efi" else "grub-pc"
    carpeta = os.path.join(raiz, "usr/share/unaios/pool", objetivo)
    paquetes = sorted(glob.glob(os.path.join(carpeta, "*.deb")))
    if not paquetes:
        aviso("no está el paquete {} en la imagen".format(objetivo))
        return False

    if firmware == "efi":
        respuestas = "grub-efi-amd64 grub2/update_nvram boolean true\n"
    else:
        disco = ruta_estable((cargador or {}).get("installPath"))
        if disco:
            respuestas = ("grub-pc grub-pc/install_devices multiselect {}\n"
                          "grub-pc grub-pc/install_devices_empty boolean false\n").format(disco)
        else:
            respuestas = ("grub-pc grub-pc/install_devices multiselect \n"
                          "grub-pc grub-pc/install_devices_empty boolean true\n")
    en_destino(raiz, ["debconf-set-selections"], entrada=respuestas.encode("utf-8"), limite=120)

    relativos = ["/" + os.path.relpath(paquete, raiz) for paquete in paquetes]
    codigo, _salida = en_destino(raiz, ["dpkg", "--install"] + relativos, limite=600)
    if codigo != 0:
        aviso("no se pudo instalar {} (código {}); se retira para no dejarlo a medias".format(
            objetivo, codigo))
        en_destino(raiz, ["dpkg", "--purge", "--force-remove-reinstreq", objetivo], limite=300)
        return False
    return True


# ── 5. Initramfs y limpieza ──────────────────────────────────────────────────

def regenerar_initramfs(raiz):
    codigo, _salida = en_destino(raiz, ["update-initramfs", "-u", "-k", "all"], limite=1800)
    if codigo != 0:
        codigo, _salida = en_destino(raiz, ["update-initramfs", "-c", "-k", "all"], limite=1800)
    return codigo == 0


def abrir_parentesis(raiz):
    """Mientras se trabaja dentro del sistema instalado no deben arrancar
    servicios, y dpkg puede ahorrarse sincronizar el disco a cada paso."""
    creados = []
    politica = os.path.join(raiz, "usr/sbin/policy-rc.d")
    if not os.path.lexists(politica):
        escribir(raiz, "usr/sbin/policy-rc.d", "#!/bin/sh\nexit 101\n", 0o755)
        creados.append("usr/sbin/policy-rc.d")
    escribir(raiz, "etc/dpkg/dpkg.cfg.d/unaios-instalador", "force-unsafe-io\n")
    creados.append("etc/dpkg/dpkg.cfg.d/unaios-instalador")
    return creados


def cerrar_parentesis(raiz, creados):
    borrar(raiz, creados)
    en_destino(raiz, ["apt-get", "clean"], limite=120)
    try:
        os.sync()
    except OSError:
        pass


# ── Entrada del módulo ───────────────────────────────────────────────────────

def preparar(raiz, particiones, firmware, cargador, eleccion):
    raiz_cifrada = esta_cifrada(particion_en(particiones, "/"))

    etapa("Completando el cifrado del disco", "Completing disk encryption", 0.02)
    reanudacion = protegido(elegir_reanudacion, raiz, particiones, eleccion)
    try:
        arranque_cifrado, reanudacion = completar_cifrado(raiz, particiones, reanudacion)
        if arranque_cifrado and firmware != "efi":
            # En UEFI el GRUB firmado ya lleva dentro todos los módulos.
            preparar_grub_para_cifrado(
                raiz, particion_en(particiones, "/boot") or particion_en(particiones, "/"))
    except ErrorDePreparacion:
        raise
    except Exception as fallo:  # pylint: disable=broad-except
        if raiz_cifrada:
            raise ErrorDePreparacion(
                texto("No se pudo completar el cifrado del disco",
                      "Disk encryption could not be completed"),
                str(fallo)) from fallo
        aviso("cifrado: {!s}".format(fallo))
        arranque_cifrado, reanudacion = False, None

    etapa("Configurando la hibernación", "Setting up hibernation", 0.10)
    origen = protegido(configurar_reanudacion, raiz, reanudacion)
    grafico_seguro = arranque_en_modo_seguro()
    if grafico_seguro:
        nota("modo gráfico seguro: el sistema instalado arrancará también con «nomodeset»")
    protegido(escribir_ajustes_de_grub, raiz, arranque_cifrado, origen, grafico_seguro)

    etapa("Retirando el instalador del sistema", "Removing the installer from the system", 0.15)
    protegido(retirar_instalador, raiz)

    etapa("Preparando el cargador de arranque", "Preparing the boot loader", 0.55)
    protegido(instalar_paquete_de_grub, raiz, firmware, cargador)
    borrar(raiz, ["usr/share/unaios/pool"])

    etapa("Generando la imagen de arranque", "Building the start-up image", 0.70)
    if not regenerar_initramfs(raiz):
        if raiz_cifrada:
            raise ErrorDePreparacion(
                texto("No se pudo generar la imagen de arranque",
                      "The start-up image could not be built"),
                texto("Sin ella el equipo no podría abrir el disco cifrado al arrancar.",
                      "Without it the computer could not open the encrypted disk at start-up."))
        aviso("no se pudo regenerar el initramfs; se conserva el que traía la imagen")

    etapa("Últimos retoques", "Finishing touches", 0.97)


def run():
    almacen = libcalamares.globalstorage
    raiz = almacen.value("rootMountPoint")
    if not raiz or not os.path.isdir(raiz):
        return (texto("No se encuentra el sistema instalado", "The installed system was not found"),
                texto("El instalador no ha montado el disco de destino.",
                      "The installer has not mounted the target disk."))
    particiones = almacen.value("partitions") or []
    firmware = almacen.value("firmwareType") or (
        "efi" if os.path.isdir("/sys/firmware/efi") else "bios")
    cargador = almacen.value("bootLoader") or {}
    eleccion = almacen.value("partitionChoices") or {}

    destino = protegido(recuperar_destino_del_cargador, particiones, firmware, cargador,
                        registro_de_la_sesion())
    if destino:
        nota("cargador: el instalador no anotó el destino; irá en {}".format(destino))
        cargador = {"installPath": destino}
        almacen.insert("bootLoader", cargador)

    creados = abrir_parentesis(raiz)
    try:
        preparar(raiz, particiones, firmware, cargador, eleccion)
    except ErrorDePreparacion as fallo:
        return (fallo.titulo, fallo.detalle)
    finally:
        cerrar_parentesis(raiz, creados)
    return None
