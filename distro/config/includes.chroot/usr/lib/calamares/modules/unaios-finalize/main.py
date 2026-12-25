#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# UnaiOS — módulo «unaios-finalize» del instalador (Calamares).
#
# Se ejecuta cuando el cargador de arranque ya está instalado. Se ocupa de dos
# detalles que dependen de lo que haya en el equipo:
#
#   1. Si UnaiOS es el único sistema de la partición UEFI, copia también el
#      cargador (firmado) a la ruta de reserva EFI/BOOT. Hay equipos que
#      olvidan o ignoran las entradas de arranque y solo miran ahí. Si hay
#      otro sistema (Windows, otra distribución) no se toca: es suya.
#   2. Si convive con Windows, el reloj del equipo se deja en hora local, que
#      es como lo usa Windows; así los dos sistemas marcan la misma hora.
#   3. Deja en el sistema instalado una copia del registro de la instalación
#      (/var/log/unaios-instalacion.log, legible solo por el administrador).
#
# Nada de esto es imprescindible para arrancar: cualquier fallo se anota en
# el registro del instalador y la instalación continúa.

import os
import re
import shutil
import subprocess

import libcalamares

# Debe coincidir con «efiBootloaderId» de /etc/calamares/modules/bootloader.conf.
CARPETA_EFI = "unaios"

ENTORNO = {
    "DEBIAN_FRONTEND": "noninteractive",
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
    "HOME": "/root",
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
}

IDIOMAS_EN_ESPANOL = ("es", "ca", "gl", "eu", "ast")


def texto(es, en):
    try:
        idiomas = libcalamares.utils.gettext_languages() or []
    except Exception:  # pylint: disable=broad-except
        idiomas = []
    primero = str(idiomas[0]).lower() if idiomas else "es"
    return es if re.split(r"[_.@-]", primero)[0] in IDIOMAS_EN_ESPANOL else en


def pretty_name():
    return texto("Dando los últimos retoques", "Applying the finishing touches")


def aviso(mensaje):
    libcalamares.utils.warning("unaios-finalize: {!s}".format(mensaje))


def nota(mensaje):
    libcalamares.utils.debug("unaios-finalize: {!s}".format(mensaje))


def ejecutar(orden, entrada=None, limite=300):
    """Ejecuta una orden y devuelve (código, salida). Nunca lanza excepciones."""
    nota("$ " + " ".join(orden))
    try:
        resultado = subprocess.run(
            orden, input=entrada, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=None if entrada is not None else subprocess.DEVNULL,
            env=dict(os.environ, **ENTORNO), timeout=limite, check=False)
    except (OSError, subprocess.TimeoutExpired) as fallo:
        nota("fallo: {!s}".format(fallo))
        return 127, str(fallo)
    salida = (resultado.stdout or b"").decode("utf-8", "replace")
    if resultado.returncode != 0:
        nota("código {} · {}".format(resultado.returncode, salida.strip()[-1500:]))
    return resultado.returncode, salida


# ── 1. Ruta de reserva UEFI ──────────────────────────────────────────────────

def otros_sistemas_en(carpeta_efi):
    """Carpetas de EFI/ que pertenecen a otros sistemas."""
    try:
        nombres = os.listdir(carpeta_efi)
    except OSError:
        return None
    return sorted(nombre for nombre in nombres
                  if os.path.isdir(os.path.join(carpeta_efi, nombre))
                  and nombre.lower() not in (CARPETA_EFI, "boot"))


def instalar_ruta_de_reserva(raiz, particion_efi):
    carpeta_efi = os.path.join(raiz, particion_efi.lstrip("/"), "EFI")
    if not os.path.isdir(os.path.join(carpeta_efi, CARPETA_EFI)):
        nota("no hay EFI/{}: no se toca la ruta de reserva".format(CARPETA_EFI))
        return False
    otros = otros_sistemas_en(carpeta_efi)
    if otros is None or otros:
        nota("hay otros sistemas en la partición UEFI ({}): no se toca EFI/BOOT".format(
            ", ".join(otros or ["?"])))
        return False
    codigo, _salida = ejecutar(
        ["chroot", raiz, "grub-install", "--target=x86_64-efi",
         "--efi-directory=" + particion_efi, "--bootloader-id=" + CARPETA_EFI,
         "--force-extra-removable"], limite=600)
    if codigo != 0:
        aviso("no se pudo copiar el cargador a la ruta de reserva (código {})".format(codigo))
        return False
    # Las futuras actualizaciones de GRUB mantendrán también esa copia.
    ejecutar(["chroot", raiz, "debconf-set-selections"],
             entrada=b"grub-efi-amd64 grub2/force_efi_extra_removable boolean true\n", limite=120)
    return True


# ── 2. Reloj del equipo ──────────────────────────────────────────────────────

def hay_windows(raiz, firmware, particion_efi):
    if firmware == "efi":
        cargador = os.path.join(raiz, particion_efi.lstrip("/"), "EFI/Microsoft/Boot/bootmgfw.efi")
        if os.path.isfile(cargador):
            return True
    try:
        with open(os.path.join(raiz, "boot/grub/grub.cfg"), "r", encoding="utf-8",
                  errors="replace") as archivo:
            return re.search(r"^\s*menuentry\s+['\"][^'\"]*Windows", archivo.read(),
                             re.MULTILINE) is not None
    except OSError:
        return False


def hora_sincronizada():
    codigo, salida = ejecutar(["timedatectl", "show", "--property=NTPSynchronized", "--value"],
                              limite=30)
    return codigo == 0 and salida.strip() == "yes"


def ajustar_reloj(raiz, con_windows):
    if con_windows:
        ruta = os.path.join(raiz, "etc/adjtime")
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write("0.0 0 0\n0\nLOCAL\n")
        nota("Windows detectado: el reloj del equipo queda en hora local")
    # Solo se escribe el reloj del equipo si la hora actual es fiable.
    if hora_sincronizada():
        ejecutar(["hwclock", "--systohc", "--localtime" if con_windows else "--utc"], limite=60)


# ── 3. Registro de la instalación ────────────────────────────────────────────

def guardar_registro(raiz):
    """Copia el registro del instalador al sistema instalado, por si hiciera
    falta consultarlo más adelante. Las contraseñas no pasan por él."""
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    candidatos = (os.path.join(cache, "calamares/session.log"), "/root/.cache/calamares/session.log")
    origen = next((ruta for ruta in candidatos if os.path.isfile(ruta)), None)
    if origen is None:
        nota("no se encuentra el registro del instalador")
        return False
    destino = os.path.join(raiz, "var/log/unaios-instalacion.log")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.lexists(destino):
        os.remove(destino)
    descriptor = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as salida, open(origen, "rb") as entrada:
        shutil.copyfileobj(entrada, salida)
    return True


# ── Entrada del módulo ───────────────────────────────────────────────────────

def run():
    almacen = libcalamares.globalstorage
    raiz = almacen.value("rootMountPoint")
    if not raiz or not os.path.isdir(raiz):
        return None
    firmware = almacen.value("firmwareType") or (
        "efi" if os.path.isdir("/sys/firmware/efi") else "bios")
    particion_efi = almacen.value("efiSystemPartition") or "/boot/efi"

    if firmware == "efi":
        try:
            instalar_ruta_de_reserva(raiz, particion_efi)
        except Exception as fallo:  # pylint: disable=broad-except
            aviso("ruta de reserva: {!s}".format(fallo))
    try:
        ajustar_reloj(raiz, hay_windows(raiz, firmware, particion_efi))
    except Exception as fallo:  # pylint: disable=broad-except
        aviso("reloj: {!s}".format(fallo))
    try:
        guardar_registro(raiz)
    except Exception as fallo:  # pylint: disable=broad-except
        aviso("registro: {!s}".format(fallo))
    return None
