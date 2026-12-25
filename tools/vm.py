#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UnaiOS — máquinas virtuales de prueba (QEMU/KVM) manejadas desde la terminal.

Sirve para comprobar la imagen ISO sin tocar ningún equipo real: arranca una
máquina virtual sin ventana, y permite capturar su pantalla, pulsar teclas,
hacer clic y ejecutar órdenes dentro de ella (mediante el agente de QEMU, que
UnaiOS trae instalado).

    vm.py probar   [NOMBRE] [--iso RUTA] [--live] [--disco-nuevo] [opciones de «iniciar»]
                   abre la máquina en una ventana para usarla a mano (necesita un
                   escritorio: WSLg en Windows, o una sesión gráfica en Linux)
    vm.py iniciar  NOMBRE [--iso RUTA] [--disco-gb 40] [--firmware bios|uefi|seguro]
                          [--memoria 4096] [--nucleos 4] [--bus virtio|sata|nvme] [--sin-red]
                          [--grafica virtio|std] [--extra "opciones de QEMU"]
                          [--live]      (sin ventana: se maneja con las órdenes de abajo)
    vm.py mirar    [NOMBRE] [--intervalo 0.7]
                   ventana que enseña en directo la pantalla de una máquina sin
                   ventana: solo mira (no envía ratón ni teclado) y cerrarla no
                   afecta a la máquina. Sin nombre, sigue a la última en arrancar
    vm.py captura  NOMBRE salida.png
    vm.py teclas   NOMBRE ret tab alt-f4 …          (nombres de tecla de QEMU, con «-» para combinar)
    vm.py texto    NOMBRE "texto a escribir" [--teclado es|us]
    vm.py clic     NOMBRE X Y [--boton left|right] [--doble]
    vm.py mover    NOMBRE X Y
    vm.py invitado NOMBRE [--segundos 120] -- orden con argumentos   (se ejecuta como root dentro)
    vm.py esperar  NOMBRE [--segundos 300]          (espera a que responda el agente)
    vm.py expulsar NOMBRE                           (saca el medio de instalación)
    vm.py estado   NOMBRE
    vm.py apagar   NOMBRE [--forzar]

Cada máquina guarda su disco y sus archivos en $UNAIOS_VM (por omisión /build/vm/NOMBRE).
El disco se conserva entre arranques: tras instalar UnaiOS en él, la máquina arranca
ya desde el disco (con --live vuelve a arrancar desde la imagen).
Necesita qemu-system-x86, qemu-utils y ovmf (los instala tools/provision-builder.sh);
«probar» necesita además qemu-system-gui, y «mirar», python3-pyqt6.
"""

import argparse
import base64
import json
import os
import shlex
import shutil
import socket
import struct
import subprocess
import sys
import time

BASE = os.environ.get("UNAIOS_VM", "/build/vm")
OVMF = "/usr/share/OVMF"
# Tamaño de la pantalla de las máquinas (y de la ventana de «probar» al abrirse).
PANTALLA = (1280, 800)

# Teclas que producen cada carácter, según la distribución del teclado de la
# máquina virtual. Las letras y las cifras coinciden en ambas.
SIMBOLOS = {
    "us": {
        " ": "spc", "-": "minus", "=": "equal", ".": "dot", ",": "comma", "/": "slash",
        ";": "semicolon", "'": "apostrophe", "[": "bracket_left", "]": "bracket_right",
        "\\": "backslash", "`": "grave_accent",
        "_": "shift-minus", "+": "shift-equal", ":": "shift-semicolon", "?": "shift-slash",
        "!": "shift-1", "@": "shift-2", "#": "shift-3", "$": "shift-4", "%": "shift-5",
        "&": "shift-7", "*": "shift-8", "(": "shift-9", ")": "shift-0", '"': "shift-apostrophe",
        "<": "shift-comma", ">": "shift-dot", "|": "shift-backslash", "~": "shift-grave_accent",
    },
    "es": {
        " ": "spc", "-": "slash", ".": "dot", ",": "comma", "'": "minus", "+": "bracket_right",
        "<": "less", "ñ": "semicolon", "ç": "backslash",
        "_": "shift-slash", ":": "shift-dot", ";": "shift-comma", "?": "shift-minus",
        "*": "shift-bracket_right", ">": "shift-less", "Ñ": "shift-semicolon",
        "!": "shift-1", '"': "shift-2", "$": "shift-4", "%": "shift-5", "&": "shift-6",
        "/": "shift-7", "(": "shift-8", ")": "shift-9", "=": "shift-0",
        "@": "alt_r-2", "#": "alt_r-3", "|": "alt_r-1", "[": "alt_r-bracket_left",
        "]": "alt_r-bracket_right", "{": "alt_r-apostrophe", "}": "alt_r-backslash",
        "\\": "alt_r-grave_accent", "~": "alt_r-4",
    },
}


def carpeta(nombre):
    return os.path.join(BASE, nombre)


def fallo(mensaje, codigo=1):
    print("vm.py: " + mensaje, file=sys.stderr)
    sys.exit(codigo)


# ── Conexiones con QEMU ──────────────────────────────────────────────────────

class Canal:
    """Conversación JSON por líneas con un zócalo de QEMU (QMP o agente)."""

    def __init__(self, ruta, espera=10.0):
        self.zocalo = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.zocalo.settimeout(espera)
        try:
            self.zocalo.connect(ruta)
        except OSError as error:
            raise ConnectionError("no se puede conectar con {}: {}".format(ruta, error)) from error
        self.pendiente = b""

    def enviar(self, mensaje):
        self.zocalo.sendall(json.dumps(mensaje).encode() + b"\n")

    def leer(self):
        while b"\n" not in self.pendiente:
            datos = self.zocalo.recv(65536)
            if not datos:
                raise ConnectionError("QEMU cerró la conexión")
            self.pendiente += datos
        linea, self.pendiente = self.pendiente.split(b"\n", 1)
        linea = linea.strip().lstrip(b"\xff")
        return json.loads(linea) if linea else {}

    def cerrar(self):
        try:
            self.zocalo.close()
        except OSError:
            pass


# Órdenes que se pueden repetir sin consecuencias si la respuesta no llega.
ORDENES_REPETIBLES = ("screendump", "query-status", "query-block", "query-name")


def qmp(nombre, orden, _espera=10.0, _intentos=5, **argumentos):
    """Ejecuta una orden del monitor de QEMU y devuelve su resultado.

    El monitor atiende a un solo cliente cada vez y una máquina muy cargada
    puede tardar en contestar: si no se llega a enviar la orden (o es de las
    que se pueden repetir), se vuelve a intentar unas cuantas veces."""
    ultimo = None
    for intento in range(max(1, _intentos)):
        if intento:
            time.sleep(min(2.0 * intento, 6.0))
        enviada = False
        canal = None
        try:
            canal = Canal(os.path.join(carpeta(nombre), "qmp.sock"), _espera)
            canal.leer()                                    # saludo
            canal.enviar({"execute": "qmp_capabilities"})
            while "return" not in canal.leer():
                pass
            mensaje = {"execute": orden}
            if argumentos:
                mensaje["arguments"] = argumentos
            enviada = True
            canal.enviar(mensaje)
            while True:
                respuesta = canal.leer()
                if "return" in respuesta:
                    return respuesta["return"]
                if "error" in respuesta:
                    raise RuntimeError(respuesta["error"].get("desc", str(respuesta["error"])))
        except (OSError, ConnectionError) as error:         # incluye el tiempo agotado
            ultimo = error
            if enviada and orden not in ORDENES_REPETIBLES:
                break
        finally:
            if canal is not None:
                canal.cerrar()
    raise ConnectionError("el monitor de «{}» no responde: {}".format(nombre, ultimo))


class Agente:
    """Agente de QEMU dentro de la máquina virtual (qemu-guest-agent)."""

    def __init__(self, nombre, espera=10.0):
        self.canal = Canal(os.path.join(carpeta(nombre), "agente.sock"), espera)
        marca = int(time.time() * 1000) % 2000000000
        self.canal.enviar({"execute": "guest-sync", "arguments": {"id": marca}})
        while self.canal.leer().get("return") != marca:
            pass

    def orden(self, nombre, **argumentos):
        mensaje = {"execute": nombre}
        if argumentos:
            mensaje["arguments"] = argumentos
        self.canal.enviar(mensaje)
        respuesta = self.canal.leer()
        if "error" in respuesta:
            raise RuntimeError(respuesta["error"].get("desc", str(respuesta["error"])))
        return respuesta.get("return")

    def cerrar(self):
        self.canal.cerrar()


# ── Órdenes ──────────────────────────────────────────────────────────────────

def imagen_por_omision():
    """La imagen compilada más reciente (out/unaios-*.iso junto a este guion)."""
    salida = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
    candidatas = []
    if os.path.isdir(salida):
        candidatas = [os.path.join(salida, nombre) for nombre in os.listdir(salida)
                      if nombre.startswith("unaios-") and nombre.endswith(".iso")]
    if not candidatas:
        fallo("no hay ninguna imagen en {}; compílala primero o indica una con --iso".format(salida))
    return max(candidatas, key=os.path.getmtime)


def titulo_ventana(nombre):
    """Nombre que lleva la ventana de «probar»: distinto para cada máquina."""
    return "UnaiOS" if nombre == "prueba" else "UnaiOS - " + nombre


def orden_qemu(opciones, ventana):
    """Prepara la carpeta de la máquina y devuelve la orden que la arranca."""
    lugar = carpeta(opciones.nombre)
    os.makedirs(lugar, exist_ok=True)
    pid = os.path.join(lugar, "pid")
    if os.path.exists(pid):
        try:
            os.kill(int(open(pid).read().strip()), 0)
            fallo("la máquina «{}» ya está en marcha".format(opciones.nombre))
        except (OSError, ValueError):
            os.remove(pid)
    for resto in ("qmp.sock", "agente.sock"):
        if os.path.exists(os.path.join(lugar, resto)):
            os.remove(os.path.join(lugar, resto))

    disco = os.path.join(lugar, "disco.qcow2")
    if getattr(opciones, "disco_nuevo", False):
        for viejo in [disco] + [os.path.join(lugar, nombre) for nombre in os.listdir(lugar)
                                if nombre.startswith("variables-")]:
            if os.path.exists(viejo):
                os.remove(viejo)
    if opciones.disco_gb and not os.path.exists(disco):
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disco,
                        "{}G".format(opciones.disco_gb)], check=True)

    kvm = os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK)
    maquina = "q35,accel={}".format("kvm" if kvm else "tcg")
    orden = ["qemu-system-x86_64", "-name",
             titulo_ventana(opciones.nombre) if ventana else "unaios-" + opciones.nombre]
    if opciones.firmware == "seguro":
        maquina += ",smm=on"
        orden += ["-global", "driver=cfi.pflash01,property=secure,value=on"]
    orden += ["-machine", maquina, "-cpu", "host" if kvm else "max",
              "-smp", str(opciones.nucleos), "-m", str(opciones.memoria)]

    if opciones.firmware in ("uefi", "seguro"):
        codigo = "OVMF_CODE_4M.secboot.fd" if opciones.firmware == "seguro" else "OVMF_CODE_4M.fd"
        variables = "OVMF_VARS_4M.ms.fd" if opciones.firmware == "seguro" else "OVMF_VARS_4M.fd"
        propias = os.path.join(lugar, "variables-{}.fd".format(opciones.firmware))
        if not os.path.exists(propias):
            shutil.copyfile(os.path.join(OVMF, variables), propias)
        orden += ["-drive", "if=pflash,format=raw,unit=0,readonly=on,file=" + os.path.join(OVMF, codigo),
                  "-drive", "if=pflash,format=raw,unit=1,file=" + propias]

    # Por omisión arranca primero el disco: vacío no arranca y se pasa a la
    # imagen; con UnaiOS ya instalado arranca el sistema instalado.
    primero, segundo = ("2", "1") if opciones.live else ("1", "2")
    if os.path.exists(disco):
        # cache=unsafe: no se espera a que el disco real confirme cada escritura. Es
        # una máquina de pruebas; a cambio, instalar en ella tarda mucho menos.
        orden += ["-drive", "if=none,id=disco,format=qcow2,discard=unmap,cache=unsafe,file=" + disco]
        serie = "UNAIOS{}".format("".join(c for c in opciones.nombre.upper() if c.isalnum())[:10])
        if opciones.bus == "sata":
            # En la placa q35 cada puerto SATA admite una sola unidad: el disco va en el
            # primero (ide.0) y el medio de instalación en el segundo (ide.1).
            orden += ["-device", "ide-hd,bus=ide.0,drive=disco,bootindex={},serial={}".format(primero, serie)]
        elif opciones.bus == "nvme":
            orden += ["-device", "nvme,drive=disco,bootindex={},serial={}".format(primero, serie)]
        else:
            orden += ["-device", "virtio-blk-pci,drive=disco,bootindex={},serial={}".format(primero, serie)]
    if opciones.iso:
        if not os.path.isfile(opciones.iso):
            fallo("no existe la imagen {}".format(opciones.iso))
        orden += ["-drive", "if=none,id=medio,format=raw,media=cdrom,readonly=on,file=" + opciones.iso,
                  "-device", "ide-cd,bus=ide.1,drive=medio,bootindex=" + segundo]

    # «virtio» es la tarjeta gráfica acelerada de las máquinas virtuales; «std» es una
    # VGA corriente, que se comporta como la pantalla básica de un equipo real.
    grafica = "VGA" if opciones.grafica == "std" else "virtio-vga"
    orden += ["-device", grafica + ",xres={},yres={}".format(*PANTALLA),
              "-device", "qemu-xhci", "-device", "usb-tablet",
              "-device", "virtio-rng-pci",
              "-nic", "none" if opciones.sin_red else "user,model=virtio-net-pci",
              "-rtc", "base=utc",
              "-chardev", "socket,id=agente,server=on,wait=off,path=" + os.path.join(lugar, "agente.sock"),
              "-device", "virtio-serial-pci",
              "-device", "virtserialport,chardev=agente,name=org.qemu.guest_agent.0",
              "-qmp", "unix:{},server=on,wait=off".format(os.path.join(lugar, "qmp.sock")),
              "-serial", "file:" + os.path.join(lugar, "serie.log"),
              "-pidfile", pid]
    # Opciones adicionales de QEMU, tal cual (para diagnósticos).
    orden += shlex.split(opciones.extra or "")
    if ventana:
        # «zoom-to-fit»: la ventana se puede agrandar y la pantalla de la máquina se
        # adapta a ella (con la gráfica virtio; con la clásica, la imagen se escala).
        orden += ["-display", "gtk,zoom-to-fit=on"]
        if os.environ.get("PULSE_SERVER") or os.path.exists("/mnt/wslg/PulseServer"):
            orden += ["-audiodev", "pa,id=sonido", "-device", "ich9-intel-hda",
                      "-device", "hda-duplex,audiodev=sonido"]
    else:
        orden += ["-display", "none", "-daemonize"]
    with open(os.path.join(lugar, "orden.txt"), "w") as archivo:
        archivo.write(" ".join(orden) + "\n")
    return orden, kvm


def iniciar(opciones):
    orden, kvm = orden_qemu(opciones, ventana=False)
    subprocess.run(orden, check=True)
    print("máquina «{}» en marcha ({}, {} MB, {} núcleos, {})".format(
        opciones.nombre, opciones.firmware, opciones.memoria, opciones.nucleos,
        "KVM" if kvm else "emulación"))


def acomodar_ventana(titulo, ancho, alto, espera=20.0):
    """Da a la ventana de QEMU el tamaño de una pantalla corriente y la centra (X11).

    QEMU abre su ventana a 640×480 y la pantalla de la máquina se adapta al tamaño
    de la ventana, así que sin esto el escritorio arrancaría a 640×480. Se hace con
    Xlib, que ya está instalada (QEMU la usa), para no depender de nada más. Si algo
    falla no se pierde nada: la ventana se agranda a mano y el escritorio la sigue.
    """
    import ctypes          # pylint: disable=import-outside-toplevel
    import ctypes.util     # pylint: disable=import-outside-toplevel
    try:
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    except OSError:
        return
    puntero, ventana, entero, natural = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_uint
    por = ctypes.POINTER
    x11.XOpenDisplay.restype = puntero
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XDefaultRootWindow.restype = ventana
    x11.XDefaultRootWindow.argtypes = [puntero]
    x11.XQueryTree.argtypes = [puntero, ventana, por(ventana), por(ventana),
                               por(por(ventana)), por(natural)]
    x11.XFetchName.argtypes = [puntero, ventana, por(puntero)]
    x11.XFree.argtypes = [puntero]
    x11.XGetGeometry.argtypes = [puntero, ventana, por(ventana), por(entero), por(entero),
                                 por(natural), por(natural), por(natural), por(natural)]
    x11.XTranslateCoordinates.argtypes = [puntero, ventana, ventana, entero, entero,
                                          por(entero), por(entero), por(ventana)]
    x11.XMoveWindow.argtypes = [puntero, ventana, entero, entero]
    x11.XResizeWindow.argtypes = [puntero, ventana, natural, natural]
    x11.XSync.argtypes = [puntero, entero]
    pantalla = x11.XOpenDisplay(None)
    if not pantalla:
        return
    # Una ventana que desaparece mientras se recorre la lista no debe acabar con esto
    # (el tratamiento de errores que trae Xlib termina el proceso).
    sin_errores = ctypes.CFUNCTYPE(entero, puntero, puntero)(lambda _pantalla, _error: 0)
    x11.XSetErrorHandler(sin_errores)
    raiz = x11.XDefaultRootWindow(pantalla)

    def geometria(cual):
        """(x, y, ancho, alto) de una ventana, con la posición respecto al escritorio."""
        otra, hija = ventana(), ventana()
        x, y, ax, ay = entero(), entero(), entero(), entero()
        an, al, borde, fondo = natural(), natural(), natural(), natural()
        if not x11.XGetGeometry(pantalla, cual, ctypes.byref(otra), ctypes.byref(x), ctypes.byref(y),
                                ctypes.byref(an), ctypes.byref(al), ctypes.byref(borde),
                                ctypes.byref(fondo)):
            return None
        x11.XTranslateCoordinates(pantalla, cual, raiz, 0, 0,
                                  ctypes.byref(ax), ctypes.byref(ay), ctypes.byref(hija))
        return ax.value, ay.value, an.value, al.value

    def buscar(desde, nivel=0):
        """La ventana cuyo título empieza por el de la máquina (None si aún no existe)."""
        otra, madre, lista, cuantas = ventana(), ventana(), por(ventana)(), natural()
        if not x11.XQueryTree(pantalla, desde, ctypes.byref(otra), ctypes.byref(madre),
                              ctypes.byref(lista), ctypes.byref(cuantas)):
            return None
        hijas = [lista[i] for i in range(cuantas.value)]
        if cuantas.value:
            x11.XFree(lista)
        for hija in hijas:
            nombre = puntero()
            if x11.XFetchName(pantalla, hija, ctypes.byref(nombre)) and nombre.value:
                texto = ctypes.string_at(nombre.value)
                x11.XFree(nombre)
                donde = geometria(hija)
                if texto.startswith(titulo.encode()) and donde and donde[2] >= 320:
                    return hija
            if nivel < 3:
                encontrada = buscar(hija, nivel + 1)
                if encontrada:
                    return encontrada
        return None

    def monitores():
        """Rectángulos (x, y, ancho, alto) de los monitores; lista vacía si no se sabe."""
        class Monitor(ctypes.Structure):  # pylint: disable=too-few-public-methods
            _fields_ = [("nombre", ctypes.c_ulong), ("principal", entero), ("automatico", entero),
                        ("salidas", entero), ("x", entero), ("y", entero), ("ancho", entero),
                        ("alto", entero), ("ancho_mm", entero), ("alto_mm", entero),
                        ("lista", puntero)]
        try:
            xrandr = ctypes.CDLL(ctypes.util.find_library("Xrandr") or "libXrandr.so.2")
            xrandr.XRRGetMonitors.restype = por(Monitor)
            xrandr.XRRGetMonitors.argtypes = [puntero, ventana, entero, por(entero)]
        except (OSError, AttributeError):
            return []
        cuantos = entero()
        lista = xrandr.XRRGetMonitors(pantalla, raiz, 1, ctypes.byref(cuantos))
        if not lista:
            return []
        return [(lista[i].x, lista[i].y, lista[i].ancho, lista[i].alto)
                for i in range(cuantos.value)]

    limite = time.time() + espera
    cual = buscar(raiz)
    while not cual and time.time() < limite:
        time.sleep(0.1)
        cual = buscar(raiz)
    donde = geometria(cual) if cual else None
    # La ventana recién abierta mide 640×480 más la barra de menús; si no es así, la
    # situación no es la prevista y es mejor no tocarla.
    if not donde or donde[2] != 640 or not 480 <= donde[3] <= 640:
        return
    x, y, _ancho, alto_inicial = donde
    menu = alto_inicial - 480
    centro = (x + 320, y + alto_inicial // 2)
    monitor = next((m for m in monitores()
                    if m[0] <= centro[0] < m[0] + m[2] and m[1] <= centro[1] < m[1] + m[3]), None)
    if monitor:
        # Que quepa entera, con sitio para el marco y la barra de tareas, y centrada.
        ancho = min(ancho, monitor[2] - 80)
        alto = min(alto, monitor[3] - menu - 120)
        x = monitor[0] + (monitor[2] - ancho) // 2
        y = monitor[1] + max(0, (monitor[3] - alto - menu - 70) // 2)
    # Tamaño y posición se piden por separado: pedidos juntos, WSLg solo atiende el tamaño.
    for _intento in range(3):
        x11.XResizeWindow(pantalla, cual, ancho, alto + menu)
        x11.XSync(pantalla, 0)
        time.sleep(0.4)
        donde = geometria(cual)
        if donde and donde[2:] == (ancho, alto + menu):
            break
    for _intento in range(3 if monitor else 0):
        x11.XMoveWindow(pantalla, cual, x, y)
        x11.XSync(pantalla, 0)
        time.sleep(0.4)
        donde = geometria(cual)
        # La posición pedida es la del marco; la ventana queda un poco más adentro.
        if donde and abs(donde[0] - x) <= 60 and abs(donde[1] - y) <= 80:
            break


def acomodar_en_segundo_plano(titulo, ancho, alto):
    """Lanza «acomodar_ventana» en un proceso aparte, que termina solo al acabar."""
    hijo = os.fork()
    if hijo:
        os.waitpid(hijo, 0)
        return
    try:
        # Dos bifurcaciones: el proceso que hace el trabajo no queda colgando de QEMU.
        if os.fork() == 0:
            nulo = os.open(os.devnull, os.O_RDWR)
            for descriptor in (0, 1, 2):
                os.dup2(nulo, descriptor)
            acomodar_ventana(titulo, ancho, alto)
    finally:
        os._exit(0)


def probar(opciones):
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        fallo("no hay ningún escritorio donde abrir la ventana (en Windows hace falta WSLg)")
    pantallas = subprocess.run(["qemu-system-x86_64", "-display", "help"],
                               capture_output=True, text=True).stdout.split()
    if "gtk" not in pantallas:
        fallo("falta la interfaz gráfica de QEMU: apt-get install qemu-system-gui")
    if not opciones.iso:
        opciones.iso = os.environ.get("UNAIOS_ISO") or imagen_por_omision()
    if os.environ.get("DISPLAY"):
        # Como ventana X11 (en WSLg lo son casi todas) se le puede dar tamaño y sitio.
        os.environ.setdefault("GDK_BACKEND", "x11")
    orden, kvm = orden_qemu(opciones, ventana=True)
    print("Abriendo UnaiOS en una ventana ({}, {} MB, {} núcleos, {}).".format(
        opciones.firmware, opciones.memoria, opciones.nucleos, "KVM" if kvm else "emulación, lenta"))
    print("Imagen: {}".format(opciones.iso))
    print("Disco:  {} (se conserva; --disco-nuevo lo vacía)".format(
        os.path.join(carpeta(opciones.nombre), "disco.qcow2")))
    print("La pantalla de UnaiOS se adapta a la ventana: puedes agrandarla o maximizarla.")
    print("Ctrl+Alt+G libera el ratón; Ctrl+Alt+F, pantalla completa. Cierra la ventana para apagar.")
    sys.stdout.flush()
    if os.environ.get("DISPLAY") and os.environ.get("GDK_BACKEND") == "x11":
        acomodar_en_segundo_plano("QEMU ({})".format(titulo_ventana(opciones.nombre)), *PANTALLA)
    os.execvp(orden[0], orden)


def en_marcha(nombre):
    """True si el proceso de la máquina sigue vivo."""
    try:
        with open(os.path.join(carpeta(nombre), "pid")) as archivo:
            os.kill(int(archivo.read().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def maquina_reciente():
    """Nombre de la máquina en marcha que arrancó la última (None si no hay ninguna)."""
    mejor, cuando = None, 0.0
    try:
        nombres = os.listdir(BASE)
    except OSError:
        return None
    for nombre in nombres:
        try:
            momento = os.path.getmtime(os.path.join(BASE, nombre, "pid"))
        except OSError:
            continue
        if momento > cuando and en_marcha(nombre):
            mejor, cuando = nombre, momento
    return mejor


def mirar(opciones):
    """Ventana que enseña la pantalla de una máquina en marcha, sin poder tocarla.

    Pide a QEMU una captura cada poco y la pinta: no envía ratón ni teclado, y
    cerrar la ventana no afecta a la máquina. Sin nombre sigue a la última que
    haya arrancado, así que sirve para ver una tanda de pruebas entera.
    """
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        fallo("no hay ningún escritorio donde abrir la ventana (en Windows hace falta WSLg)")
    if os.environ.get("QT_QPA_PLATFORM") in ("offscreen", "minimal"):
        del os.environ["QT_QPA_PLATFORM"]
    if os.environ.get("DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    try:
        from PyQt6 import QtCore, QtGui, QtWidgets  # pylint: disable=import-outside-toplevel
    except ImportError:
        fallo("falta PyQt6: apt-get install python3-pyqt6")
    import signal  # pylint: disable=import-outside-toplevel

    fija = opciones.nombre
    pausa = int(max(0.2, min(10.0, opciones.intervalo)) * 1000)

    class Lector(QtCore.QThread):
        """Pide las capturas en segundo plano, para que la ventana nunca se quede colgada."""
        pantalla = QtCore.pyqtSignal(str, bytes)
        apagada = QtCore.pyqtSignal(str)

        def run(self):
            while not self.isInterruptionRequested():
                nombre = fija or maquina_reciente()
                if nombre and en_marcha(nombre):
                    temporal = os.path.join(carpeta(nombre), "visor.png")
                    try:
                        qmp(nombre, "screendump", _espera=4.0, _intentos=1, filename=temporal, format="png")
                        with open(temporal, "rb") as archivo:
                            self.pantalla.emit(nombre, archivo.read())
                    except (OSError, ConnectionError, RuntimeError, ValueError):
                        # Ocupada un momento: se conserva la última imagen y se deja
                        # libre el monitor, que atiende a un solo cliente cada vez.
                        self.msleep(2000)
                else:
                    self.apagada.emit(nombre or "")
                self.msleep(pausa)

    class Visor(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.imagen = None
            self.estado = None
            self.setStyleSheet("background-color: #0B0F1A; color: #C9D3EA; font-size: 15px;")
            self.lienzo = QtWidgets.QLabel(self)
            self.lienzo.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            self.lienzo.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                                      QtWidgets.QSizePolicy.Policy.Ignored)
            caja = QtWidgets.QVBoxLayout(self)
            caja.setContentsMargins(0, 0, 0, 0)
            caja.addWidget(self.lienzo)
            libre = self.screen().availableGeometry()
            self.resize(min(1280, int(libre.width() * 0.9)), min(800, int(libre.height() * 0.85)))
            self.sin_maquina(fija or "")

        def sin_maquina(self, nombre):
            if self.estado == ("apagada", nombre):
                return
            self.estado = ("apagada", nombre)
            self.imagen = None
            self.lienzo.setPixmap(QtGui.QPixmap())
            self.lienzo.setText(
                ("La máquina «{}» está apagada.".format(nombre) if nombre
                 else "No hay ninguna máquina de pruebas en marcha.")
                + "\n\nEsta ventana mostrará su pantalla en cuanto arranque.")
            self.setWindowTitle("UnaiOS · máquinas de prueba (solo ver)")

        def nueva_pantalla(self, nombre, datos):
            imagen = QtGui.QImage.fromData(datos, "PNG")
            if imagen.isNull():
                return
            if self.estado != ("encendida", nombre):
                self.estado = ("encendida", nombre)
                self.setWindowTitle("UnaiOS · máquina «{}» (solo ver)".format(nombre))
            self.imagen = QtGui.QPixmap.fromImage(imagen)
            self.pintar()

        def pintar(self):
            if self.imagen is not None and self.lienzo.width() > 0 and self.lienzo.height() > 0:
                self.lienzo.setPixmap(self.imagen.scaled(
                    self.lienzo.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                    QtCore.Qt.TransformationMode.SmoothTransformation))

        def resizeEvent(self, evento):  # pylint: disable=invalid-name
            super().resizeEvent(evento)
            self.pintar()

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    aplicacion = QtWidgets.QApplication(sys.argv[:1])
    aplicacion.setApplicationName("UnaiOS")
    icono = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "branding", "logo.svg")
    if os.path.isfile(icono):
        aplicacion.setWindowIcon(QtGui.QIcon(icono))
    visor = Visor()
    lector = Lector()
    lector.pantalla.connect(visor.nueva_pantalla)
    lector.apagada.connect(visor.sin_maquina)
    lector.start()
    visor.show()
    print("Visor abierto (solo ver). Cierra la ventana para terminar; la máquina sigue a lo suyo.")
    sys.stdout.flush()
    codigo = aplicacion.exec()
    lector.requestInterruption()
    lector.wait(6000)
    sys.exit(codigo)


def tamano_png(ruta):
    with open(ruta, "rb") as archivo:
        cabecera = archivo.read(24)
    return struct.unpack(">II", cabecera[16:24])


def png_completo(ruta):
    """¿Está la imagen entera? QEMU puede tardar en terminar de escribirla."""
    try:
        with open(ruta, "rb") as archivo:
            datos = archivo.read()
    except OSError:
        return False
    return len(datos) > 57 and datos.startswith(b"\x89PNG\r\n\x1a\n") and datos[-12:-4] == b"\x00\x00\x00\x00IEND"


def captura(opciones):
    destino = os.path.abspath(opciones.salida)
    # Un archivo propio de cada captura: si una anterior se quedó a medias, no se pisan.
    temporal = os.path.join(carpeta(opciones.nombre), "captura-{}.png".format(os.getpid()))
    try:
        for _intento in range(4):
            qmp(opciones.nombre, "screendump", filename=temporal, format="png")
            limite = time.monotonic() + 8
            while not png_completo(temporal) and time.monotonic() < limite:
                time.sleep(0.5)
            if png_completo(temporal):
                break
        else:
            fallo("la máquina «{}» no entrega la imagen de su pantalla".format(opciones.nombre))
        shutil.copyfile(temporal, destino)
        ancho, alto = tamano_png(temporal)
    finally:
        try:
            os.remove(temporal)
        except OSError:
            pass
    print("{} ({}x{})".format(destino, ancho, alto))


def pulsar(nombre, combinacion, retardo=0.06):
    teclas = [{"type": "qcode", "data": tecla} for tecla in combinacion.split("-")]
    qmp(nombre, "send-key", keys=teclas)
    time.sleep(retardo)


def teclas(opciones):
    for combinacion in opciones.teclas:
        pulsar(opciones.nombre, combinacion, 0.15)


def texto(opciones):
    tabla = SIMBOLOS[opciones.teclado]
    for caracter in opciones.texto:
        if caracter.isascii() and caracter.isalnum():
            combinacion = ("shift-" + caracter.lower()) if caracter.isupper() else caracter
        elif caracter in tabla:
            combinacion = tabla[caracter]
        elif caracter == "\n":
            combinacion = "ret"
        elif caracter == "\t":
            combinacion = "tab"
        else:
            fallo("no sé escribir «{}» con el teclado «{}»".format(caracter, opciones.teclado))
        pulsar(opciones.nombre, combinacion)


def puntero(nombre, x, y):
    temporal = os.path.join(carpeta(nombre), "captura.png")
    qmp(nombre, "screendump", filename=temporal, format="png")
    ancho, alto = tamano_png(temporal)
    return [{"type": "abs", "data": {"axis": "x", "value": int(x * 32767 / max(1, ancho - 1))}},
            {"type": "abs", "data": {"axis": "y", "value": int(y * 32767 / max(1, alto - 1))}}]


def mover(opciones):
    qmp(opciones.nombre, "input-send-event", events=puntero(opciones.nombre, opciones.x, opciones.y))


def clic(opciones):
    qmp(opciones.nombre, "input-send-event", events=puntero(opciones.nombre, opciones.x, opciones.y))
    time.sleep(0.15)
    for _vez in range(2 if opciones.doble else 1):
        for abajo in (True, False):
            qmp(opciones.nombre, "input-send-event",
                events=[{"type": "btn", "data": {"down": abajo, "button": opciones.boton}}])
            time.sleep(0.07)


def esperar(opciones):
    limite = time.time() + opciones.segundos
    while time.time() < limite:
        try:
            agente = Agente(opciones.nombre, espera=4.0)
            agente.orden("guest-ping")
            agente.cerrar()
            print("el agente responde")
            return
        except (OSError, RuntimeError, ValueError, ConnectionError):
            time.sleep(3)
    fallo("el agente no responde tras {} s".format(opciones.segundos), 2)


def invitado(opciones):
    # Todo lo que sigue al nombre llega junto: se separan aquí las opciones
    # propias («--segundos N») de la orden, que va detrás de «--».
    orden = list(opciones.orden)
    while orden and orden[0] != "--":
        if orden[0] == "--segundos" and len(orden) > 1 and orden[1].isdigit():
            opciones.segundos, orden = int(orden[1]), orden[2:]
        elif orden[0].startswith("--segundos=") and orden[0][11:].isdigit():
            opciones.segundos, orden = int(orden[0][11:]), orden[1:]
        else:
            break
    if orden and orden[0] == "--":
        orden = orden[1:]
    if not orden:
        fallo("falta la orden (ponla detrás de «--»)")
    agente = Agente(opciones.nombre, espera=30.0)
    try:
        proceso = agente.orden("guest-exec", path=orden[0], arg=orden[1:],
                               **{"capture-output": True})
        limite = time.time() + opciones.segundos
        while True:
            estado = agente.orden("guest-exec-status", pid=proceso["pid"])
            if estado.get("exited"):
                break
            if time.time() > limite:
                fallo("la orden sigue en marcha tras {} s".format(opciones.segundos), 124)
            time.sleep(0.5)
    finally:
        agente.cerrar()
    for clave, flujo in (("out-data", sys.stdout), ("err-data", sys.stderr)):
        if estado.get(clave):
            flujo.write(base64.b64decode(estado[clave]).decode("utf-8", "replace"))
            flujo.flush()
    if estado.get("out-truncated") or estado.get("err-truncated"):
        print("[salida truncada por el agente]", file=sys.stderr)
    sys.exit(estado.get("exitcode", 1))


def expulsar(opciones):
    qmp(opciones.nombre, "eject", id="medio", force=True)
    print("medio de instalación expulsado")


def estado(opciones):
    try:
        print(qmp(opciones.nombre, "query-status").get("status", "?"))
    except (OSError, ConnectionError):
        print("apagada")


def apagar(opciones):
    lugar = carpeta(opciones.nombre)
    try:
        qmp(opciones.nombre, "quit" if opciones.forzar else "system_powerdown")
    except (OSError, ConnectionError, RuntimeError):
        pass
    pid = os.path.join(lugar, "pid")

    def viva():
        try:
            os.kill(int(open(pid).read().strip()), 0)
            return True
        except (OSError, ValueError):
            return False

    limite = time.time() + (5 if opciones.forzar else 90)
    while viva() and time.time() < limite:
        time.sleep(1)
    if viva():
        # No ha atendido el apagado ordenado (o tarda demasiado): se cierra sin más.
        try:
            qmp(opciones.nombre, "quit")
        except (OSError, ConnectionError, RuntimeError):
            pass
        limite = time.time() + 20
        while viva() and time.time() < limite:
            time.sleep(0.5)
    if viva():
        fallo("la máquina «{}» no se ha apagado".format(opciones.nombre))
    print("máquina «{}» apagada".format(opciones.nombre))


def principal():
    analizador = argparse.ArgumentParser(description="Máquinas virtuales de prueba de UnaiOS")
    ordenes = analizador.add_subparsers(dest="accion", required=True)

    for nombre_orden, funcion in (("iniciar", iniciar), ("probar", probar)):
        o = ordenes.add_parser(nombre_orden)
        if nombre_orden == "probar":
            o.add_argument("nombre", nargs="?", default="prueba")
            o.add_argument("--disco-nuevo", action="store_true")
        else:
            o.add_argument("nombre")
        o.add_argument("--iso")
        o.add_argument("--disco-gb", type=int, default=40)
        o.add_argument("--firmware", choices=("bios", "uefi", "seguro"), default="uefi")
        o.add_argument("--memoria", type=int, default=4096)
        o.add_argument("--nucleos", type=int, default=4)
        o.add_argument("--bus", choices=("virtio", "sata", "nvme"), default="virtio")
        o.add_argument("--sin-red", action="store_true")
        o.add_argument("--live", action="store_true")
        o.add_argument("--grafica", choices=("virtio", "std"), default="virtio")
        o.add_argument("--extra", default="")
        o.set_defaults(funcion=funcion)

    o = ordenes.add_parser("mirar")
    o.add_argument("nombre", nargs="?")
    o.add_argument("--intervalo", type=float, default=0.7)
    o.set_defaults(funcion=mirar)

    o = ordenes.add_parser("captura")
    o.add_argument("nombre")
    o.add_argument("salida")
    o.set_defaults(funcion=captura)

    o = ordenes.add_parser("teclas")
    o.add_argument("nombre")
    o.add_argument("teclas", nargs="+")
    o.set_defaults(funcion=teclas)

    o = ordenes.add_parser("texto")
    o.add_argument("nombre")
    o.add_argument("texto")
    o.add_argument("--teclado", choices=sorted(SIMBOLOS), default="es")
    o.set_defaults(funcion=texto)

    for nombre_orden, funcion in (("clic", clic), ("mover", mover)):
        o = ordenes.add_parser(nombre_orden)
        o.add_argument("nombre")
        o.add_argument("x", type=int)
        o.add_argument("y", type=int)
        if nombre_orden == "clic":
            o.add_argument("--boton", choices=("left", "right", "middle"), default="left")
            o.add_argument("--doble", action="store_true")
        o.set_defaults(funcion=funcion)

    o = ordenes.add_parser("invitado")
    o.add_argument("nombre")
    o.add_argument("--segundos", type=int, default=120)
    o.add_argument("orden", nargs=argparse.REMAINDER)
    o.set_defaults(funcion=invitado)

    o = ordenes.add_parser("esperar")
    o.add_argument("nombre")
    o.add_argument("--segundos", type=int, default=300)
    o.set_defaults(funcion=esperar)

    for nombre_orden, funcion in (("expulsar", expulsar), ("estado", estado)):
        o = ordenes.add_parser(nombre_orden)
        o.add_argument("nombre")
        o.set_defaults(funcion=funcion)

    o = ordenes.add_parser("apagar")
    o.add_argument("nombre")
    o.add_argument("--forzar", action="store_true")
    o.set_defaults(funcion=apagar)

    opciones = analizador.parse_args()
    if getattr(opciones, "orden", None) and opciones.orden[0] == "--":
        opciones.orden = opciones.orden[1:]
    try:
        opciones.funcion(opciones)
    except (ConnectionError, RuntimeError, subprocess.CalledProcessError) as error:
        fallo(str(error))


if __name__ == "__main__":
    principal()
