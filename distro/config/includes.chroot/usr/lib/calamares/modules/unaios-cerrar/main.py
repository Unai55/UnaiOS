#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# UnaiOS — módulo «unaios-cerrar» del instalador (Calamares).
#
# Último paso de la instalación, con el sistema instalado ya desmontado. Para
# poder instalar, Calamares activa la memoria de intercambio del disco de
# destino y abre sus volúmenes cifrados, pero al terminar no los suelta. Aquí
# se desactiva ese intercambio y se cierran esos volúmenes: el disco queda
# libre (y, si se cifró, cerrado con su contraseña) aunque el equipo siga
# encendido en la sesión de prueba.
#
# Solo se toca lo que pertenece a la instalación. Nada de esto es necesario
# para que el sistema instalado arranque: cualquier fallo se anota en el
# registro y la instalación termina bien igualmente.

import os
import re
import subprocess
import time

import libcalamares

IDIOMAS_EN_ESPANOL = ("es", "ca", "gl", "eu", "ast")

ENTORNO = {
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
}

# Memoria que debe quedar libre después de recoger lo que hubiera en el
# intercambio del disco. Si no la hay, ese intercambio se deja como está.
MARGEN = 512 * 1024 * 1024


def texto(es, en):
    try:
        idiomas = libcalamares.utils.gettext_languages() or []
    except Exception:  # pylint: disable=broad-except
        idiomas = []
    primero = str(idiomas[0]).lower() if idiomas else "es"
    return es if re.split(r"[_.@-]", primero)[0] in IDIOMAS_EN_ESPANOL else en


def pretty_name():
    return texto("Cerrando el disco", "Closing the disk")


def nota(mensaje):
    libcalamares.utils.debug("unaios-cerrar: {!s}".format(mensaje))


def ejecutar(orden, limite=60):
    """Ejecuta una orden y devuelve su código. Nunca lanza excepciones."""
    nota("$ " + " ".join(orden))
    try:
        resultado = subprocess.run(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, env=dict(os.environ, **ENTORNO),
                                   timeout=limite, check=False)
    except (OSError, subprocess.TimeoutExpired) as fallo:
        nota("fallo: {!s}".format(fallo))
        return 127
    if resultado.returncode != 0:
        nota("código {} · {}".format(
            resultado.returncode,
            (resultado.stdout or b"").decode("utf-8", "replace").strip()[-500:]))
    return resultado.returncode


def nombre_cifrado(particion):
    nombre = str(particion.get("luksMapperName") or "")
    return nombre if re.fullmatch(r"[A-Za-z0-9_.+-]+", nombre) else ""


def es_intercambio(particion):
    return particion.get("fs") == "linuxswap" and bool(particion.get("claimed"))


def intercambio_en_uso():
    """{dispositivo real: bytes ocupados} de la memoria de intercambio activa."""
    activos = {}
    try:
        with open("/proc/swaps", "r", encoding="utf-8", errors="replace") as archivo:
            lineas = archivo.read().splitlines()[1:]
    except OSError:
        return activos
    for linea in lineas:
        campos = linea.split()
        if len(campos) >= 4 and campos[3].isdigit():
            activos[os.path.realpath(campos[0])] = int(campos[3]) * 1024
    return activos


def memoria_disponible():
    try:
        with open("/proc/meminfo", "r", encoding="ascii", errors="replace") as archivo:
            for linea in archivo:
                if linea.startswith("MemAvailable:"):
                    return int(linea.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def soltar(particiones):
    propias = [particion for particion in particiones
               if particion.get("mountPoint") or es_intercambio(particion)]

    # 1. Memoria de intercambio del disco de destino.
    for particion in propias:
        if not es_intercambio(particion):
            continue
        nombre = nombre_cifrado(particion)
        ruta = "/dev/mapper/" + nombre if nombre else str(particion.get("device") or "")
        if not ruta or not os.path.exists(ruta):
            continue
        ocupado = intercambio_en_uso().get(os.path.realpath(ruta))
        if ocupado is None:
            continue
        # Lo que haya ahí tiene que volver a la memoria: solo si cabe de sobra.
        if ocupado + MARGEN > memoria_disponible():
            nota("{} se deja activo: la sesión lo está usando".format(ruta))
            continue
        ejecutar(["swapoff", ruta], limite=300)

    # 2. Volúmenes cifrados de la instalación (los que sigan en uso no se cierran).
    ejecutar(["udevadm", "settle", "--timeout=10"], limite=30)
    for particion in propias:
        nombre = nombre_cifrado(particion)
        if not nombre:
            continue
        for _intento in range(3):
            if not os.path.exists("/dev/mapper/" + nombre):
                break
            if ejecutar(["cryptsetup", "close", nombre]) == 0:
                break
            time.sleep(1)


def run():
    try:
        soltar(libcalamares.globalstorage.value("partitions") or [])
    except Exception as fallo:  # pylint: disable=broad-except
        libcalamares.utils.warning("unaios-cerrar: {!s}".format(fallo))
    return None
