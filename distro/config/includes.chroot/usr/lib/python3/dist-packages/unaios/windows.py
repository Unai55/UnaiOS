"""Programas de Windows: los abre con Wine preparándolo todo la primera vez."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import sistema
from .i18n import _

TITULO = _("Programas de Windows")
CONFIADOS = sistema.CARPETA_ESTADO / "windows-confiados.json"
EXTENSIONES = (".exe", ".msi", ".bat", ".cmd", ".lnk", ".com")


# ── Avisos ───────────────────────────────────────────────────────────────────

def _kdialog(*argumentos: str) -> int:
    if not sistema.existe("kdialog") or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return -1
    return subprocess.call(["kdialog", "--title", TITULO, "--icon", "unaios-windows", *argumentos])


def avisar(texto: str, error: bool = False) -> None:
    if _kdialog("--error" if error else "--msgbox", texto) < 0:
        print(texto, file=sys.stderr if error else sys.stdout)


def notificar(texto: str) -> None:
    """Aviso que no interrumpe: una notificación del escritorio."""
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS") and sistema.existe("busctl"):
        estado = subprocess.call(
            ["busctl", "--user", "call", "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
             "org.freedesktop.Notifications", "Notify", "susssasa{sv}i",
             "UnaiOS", "0", "unaios-windows", TITULO, texto, "0", "0", "15000"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if estado == 0:
            return
    if _kdialog("--passivepopup", texto, "15") < 0:
        print(texto)


def confirmar(texto: str, boton: str) -> bool:
    estado = _kdialog("--warningcontinuecancel", texto, "--continue-label", boton)
    if estado < 0:
        if not sys.stdin.isatty():
            return False
        respuesta = input("%s [s/N] " % texto).strip().lower()
        return respuesta in ("s", "si", "sí", "y", "yes")
    return estado == 0


# ── Confianza ────────────────────────────────────────────────────────────────

def _huella(ruta: Path) -> str:
    datos = ruta.stat()
    return "%s|%d|%d" % (ruta, datos.st_size, int(datos.st_mtime))


def _es_de_confianza(ruta: Path) -> bool:
    try:
        return _huella(ruta) in json.loads(CONFIADOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False


def _recordar(ruta: Path) -> None:
    try:
        lista = json.loads(CONFIADOS.read_text(encoding="utf-8"))
        if not isinstance(lista, list):
            lista = []
    except (OSError, ValueError):
        lista = []
    lista.append(_huella(ruta))
    try:
        CONFIADOS.parent.mkdir(parents=True, exist_ok=True)
        CONFIADOS.write_text(json.dumps(lista[-500:], indent=1) + "\n", encoding="utf-8")
    except OSError:
        pass


# ── Wine ─────────────────────────────────────────────────────────────────────

def _entorno(preparando: bool = False) -> dict[str, str]:
    entorno = dict(os.environ)
    entorno.setdefault("WINEDEBUG", "-all")
    if preparando:
        # Sin preguntas al crear la carpeta de Windows: los componentes extra
        # (.NET, etc.) se instalan después, si hacen falta, desde el Centro UnaiOS.
        entorno["WINEDLLOVERRIDES"] = "mscoree,mshtml="
    return entorno


def preparar(avisos: bool = True) -> bool:
    """Crea la carpeta de Windows del usuario (~/.wine) si aún no existe."""
    if not sistema.existe("wine"):
        avisar(_("La compatibilidad con Windows (Wine) no está instalada.\n"
                 "Instálala con:  unai instalar wine"), error=True)
        return False
    if sistema.wine_preparado():
        return True
    if avisos:
        # Wine muestra su propia ventana de espera en cuanto empieza a crear
        # la carpeta; este aviso cubre los primeros segundos y explica qué pasa.
        notificar(_("Preparando la compatibilidad con Windows. Solo ocurre la primera vez y puede tardar unos minutos."))
    orden = ["wineboot", "--init"] if sistema.existe("wineboot") else ["wine", "wineboot", "--init"]
    estado = subprocess.call(orden, env=_entorno(preparando=True))
    if sistema.existe("wineserver"):
        subprocess.call(["wineserver", "--wait"], env=_entorno())
    if estado != 0 or not sistema.wine_preparado():
        avisar(_("No se ha podido preparar la compatibilidad con Windows."), error=True)
        return False
    return True


def abrir_programa(archivo: str, argumentos: list[str] | None = None) -> int:
    """Abre un .exe, .msi, .bat o acceso directo de Windows."""
    ruta = Path(archivo).expanduser()
    if not ruta.is_file():
        avisar(_("No existe el archivo: %s") % archivo, error=True)
        return 2
    ruta = ruta.resolve()

    if not _es_de_confianza(ruta):
        pregunta = _("¿Quieres abrir «%s»?\n\n"
                     "Es un programa de Windows y tendrá acceso a tus archivos. "
                     "Ábrelo solo si confías en su procedencia.") % ruta.name
        if not confirmar(pregunta, _("Abrir")):
            return 1
        _recordar(ruta)

    if not preparar():
        return 3

    if ruta.suffix.lower() in (".exe", ".com"):
        orden = ["wine", str(ruta)]
    else:
        orden = ["wine", "start", "/wait", "/unix", str(ruta)]
    orden += argumentos or []

    inicio = time.monotonic()
    try:
        estado = subprocess.call(orden, cwd=str(ruta.parent), env=_entorno())
    except OSError as error:
        avisar(_("No se ha podido iniciar Wine: %s") % error, error=True)
        return 126
    if estado != 0 and time.monotonic() - inicio < 8:
        avisar(_("«%s» no ha podido iniciarse (código %d).\n\n"
                 "Algunos programas necesitan componentes adicionales de Windows: "
                 "puedes instalarlos desde el Centro UnaiOS → Windows → Componentes.") % (ruta.name, estado),
               error=True)
    return estado


def configurar() -> int:
    if not preparar():
        return 3
    return subprocess.call(["winecfg"] if sistema.existe("winecfg") else ["wine", "winecfg"], env=_entorno())


def componentes() -> int:
    if not sistema.existe("winetricks"):
        avisar(_("Winetricks no está instalado. Instálalo con:  unai instalar winetricks"), error=True)
        return 127
    if not preparar():
        return 3
    return subprocess.call(["winetricks", "--gui"], env=_entorno())


def abrir_unidad_c() -> bool:
    if not preparar():
        return False
    return sistema.abrir(["xdg-open", str(sistema.carpeta_wine() / "drive_c")])


def principal(argumentos: list[str] | None = None) -> int:
    """Punto de entrada de «unaios-winrun» (lo usa el explorador de archivos)."""
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if not argumentos or argumentos[0] in ("-h", "--help"):
        print(_("Uso: unaios-winrun PROGRAMA.exe [argumentos]"))
        return 0 if argumentos else 2
    return abrir_programa(argumentos[0], argumentos[1:])
