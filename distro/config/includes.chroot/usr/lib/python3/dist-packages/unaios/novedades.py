"""Avisos de versiones nuevas de UnaiOS.

Lo lanza cada cierto tiempo, en la sesión de cada usuario, el temporizador
«unaios-novedades.timer» (systemd del usuario). Mira dos cosas y, si hace
falta, muestra una notificación en el escritorio:

  · si el repositorio de UnaiOS ofrece una versión más nueva que la instalada,
    la anuncia, con un botón que abre el Centro UnaiOS y la instala;
  · si el sistema ha pasado a una versión nueva desde la última vez (por
    ejemplo, con las actualizaciones automáticas), lo cuenta.

De las demás actualizaciones —las de Debian— avisa Discover, como siempre.
Aquí no hace falta ningún permiso: solo se lee. Quien pregunta al repositorio
es «unaios-novedades.service», del sistema (/usr/lib/unaios/buscar-novedades).

    novedades            comprueba y avisa si hay algo que contar
    novedades --prueba   enseña el aviso aunque no haya versión nueva
"""

from __future__ import annotations

import json
import os
import re
import select
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, __web__, sistema
from .i18n import _

PAQUETE = "unaios-sistema"
# Lo deja el paquete cada vez que se actualiza: «versión_anterior versión_nueva».
REGISTRO = Path("/var/lib/unaios/actualizado")
SERVICIO = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")
REPETIR_CADA = 24 * 3600    # un aviso que nadie ha atendido se repite al día siguiente
ATENCION = 12 * 3600        # tiempo máximo que se espera a que se pulse un botón
REVISION = 600              # cada cuánto se mira, mientras tanto, si el aviso sigue valiendo


# ── Versiones ────────────────────────────────────────────────────────────────

def versiones() -> tuple[str, str]:
    """Versión instalada y versión que ofrece el repositorio ('' si no se sabe)."""
    try:
        salida = subprocess.run(["apt-cache", "policy", PAQUETE], env=dict(os.environ, LC_ALL="C"),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, errors="replace", timeout=120, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "", ""

    def campo(nombre: str) -> str:
        encontrado = re.search(r"^\s*%s:\s*(\S+)" % nombre, salida, re.MULTILINE)
        valor = encontrado.group(1) if encontrado else ""
        return "" if valor.startswith("(") else valor

    return campo("Installed"), campo("Candidate")


def es_posterior(una: str, otra: str) -> bool:
    """¿Es la versión «una» posterior a «otra»?"""
    try:
        return subprocess.call(["dpkg", "--compare-versions", una, "gt", otra],
                               stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    except OSError:
        return False


def _version_anterior(instalada: str) -> str:
    """De qué versión viene el sistema, según el paquete ('' si no se ha
    actualizado, o si esta cuenta es posterior a la actualización)."""
    try:
        partes = REGISTRO.read_text(encoding="utf-8").split()
        primera_sesion = (sistema.CARPETA_ESTADO / "primera-sesion").stat().st_mtime
        if len(partes) == 2 and partes[1] == instalada and primera_sesion < REGISTRO.stat().st_mtime:
            return partes[0]
    except OSError:
        pass
    return ""


def _actualizada_en_este_arranque() -> bool:
    try:
        encendido = float(sistema.leer("/proc/uptime").split()[0])
        return time.time() - REGISTRO.stat().st_mtime < encendido
    except (OSError, ValueError, IndexError):
        return False


# ── Notificaciones con botones ───────────────────────────────────────────────

class Avisos:
    """Notificaciones del escritorio que se quedan en pantalla hasta atenderlas.

    Para saber qué botón se pulsa hay que estar escuchando: mientras haya un
    aviso a la vista, un proceso de «busctl» sigue las señales del servicio de
    notificaciones.
    """

    def __init__(self) -> None:
        self.pases: dict[int, str] = {}
        self._resto = b""
        orden = ["busctl", "--user", "--json=short", "monitor"]
        for senal in ("ActionInvoked", "NotificationClosed", "ActivationToken"):
            orden += ["--match", "type='signal',interface='%s',member='%s'" % (SERVICIO[2], senal)]
        self._oyente = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL)
        time.sleep(0.5)  # que se conecte antes de que salga el primer aviso

    def mostrar(self, titulo: str, texto: str, botones: list[tuple[str, str]]) -> int | None:
        """Muestra un aviso con los botones dados, pares (clave, rótulo). La
        clave «default» es pulsar el propio aviso. Devuelve su número."""
        acciones = [parte for boton in botones for parte in boton]
        codigo, salida = sistema.ejecutar(
            ["busctl", "--user", "--json=short", "call", *SERVICIO, "Notify", "susssasa{sv}i",
             "UnaiOS", "0", "system-software-update", titulo, texto,
             str(len(acciones)), *acciones,
             "2", "desktop-entry", "s", "unaios-hub", "urgency", "y", "1",
             "0"], 30)
        if codigo != 0:
            return None
        try:
            return int(json.loads(salida.splitlines()[-1])["data"][0])
        except (ValueError, KeyError, IndexError, TypeError):
            return None

    def retirar(self, numero: int) -> None:
        sistema.ejecutar(["busctl", "--user", "call", *SERVICIO, "CloseNotification", "u", str(numero)], 15)

    def _suceso(self, espera: float) -> tuple[str, int, str] | None:
        """Siguiente señal: (nombre, número de aviso, dato). None si pasa el tiempo."""
        fin = time.monotonic() + espera
        while True:
            if b"\n" in self._resto:
                linea, self._resto = self._resto.split(b"\n", 1)
                try:
                    mensaje = json.loads(linea.strip(b"\x1e \r").decode("utf-8", "replace"))
                    datos = mensaje["payload"]["data"]
                    return str(mensaje["member"]), int(datos[0]), str(datos[1]) if len(datos) > 1 else ""
                except (ValueError, KeyError, IndexError, TypeError):
                    continue
            quedan = fin - time.monotonic()
            if quedan <= 0:
                return None
            listo, _escritura, _error = select.select([self._oyente.stdout], [], [], quedan)
            if not listo:
                return None
            trozo = os.read(self._oyente.stdout.fileno(), 65536)
            if not trozo:
                raise EOFError
            self._resto += trozo

    def atender(self, numero: int, sigue_valiendo) -> str:
        """Espera a que se pulse un botón del aviso y devuelve su clave; '' si
        se cierra sin pulsar ninguno. Si deja de tener sentido o nadie lo
        atiende en mucho tiempo, lo retira y devuelve «caducado»."""
        fin = time.monotonic() + ATENCION
        while time.monotonic() < fin:
            try:
                suceso = self._suceso(REVISION)
            except (EOFError, OSError):
                break
            if suceso is None:
                if not sigue_valiendo():
                    break
                continue
            senal, aviso, dato = suceso
            if senal == "ActivationToken":
                self.pases[aviso] = dato
            elif aviso == numero and senal == "ActionInvoked":
                return dato
            elif aviso == numero and senal == "NotificationClosed":
                return ""
        self.retirar(numero)
        return "caducado"

    def terminar(self) -> None:
        try:
            self._oyente.terminate()
            self._oyente.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _lanzar(orden: list[str], pase: str = "") -> None:
    """Abre un programa fuera de este servicio (si no, se cerraría con él).
    «pase» es el permiso que da el escritorio para ponerlo en primer plano."""
    previo = ["systemd-run", "--user", "--quiet", "--collect", "--no-block"]
    if pase:
        previo.append("--setenv=XDG_ACTIVATION_TOKEN=" + pase)
    if sistema.ejecutar(previo + orden, 20)[0] != 0:
        sistema.abrir(orden)


# ── Los dos avisos ───────────────────────────────────────────────────────────

def avisar_disponible(instalada: str, candidata: str, prueba: bool = False) -> int:
    avisos = Avisos()
    try:
        if prueba:
            texto = _("Esto es una prueba del aviso: no hay ninguna versión nueva (tienes la %s).") % instalada
        else:
            texto = _("Ya está disponible la versión %s. Tienes la %s.") % (candidata, instalada)
        numero = avisos.mostrar(_("Hay una versión nueva de UnaiOS"), texto, [
            ("default", _("Actualizar ahora")), ("actualizar", _("Actualizar ahora")), ("luego", _("Más tarde"))])
        if numero is None:
            return 1
        if not prueba:
            sistema.guardar_estado(novedad_avisada=candidata, novedad_avisada_el=int(time.time()))
        respuesta = avisos.atender(numero, lambda: prueba or versiones() == (instalada, candidata))
        if respuesta in ("default", "actualizar"):
            _lanzar(["unaios-hub", "--actualizar"], avisos.pases.get(numero, ""))
        return 0
    finally:
        avisos.terminar()


def avisar_actualizada(instalada: str) -> int:
    pagina = __web__.rstrip("/") + "/blob/main/CAMBIOS.md" if __web__.startswith("https://github.com/") else ""
    texto = _("Ahora tienes la versión %s.") % instalada
    if _actualizada_en_este_arranque():
        texto += " " + _("Algunos cambios terminan de aplicarse al reiniciar el equipo.")
    avisos = Avisos()
    try:
        botones = [("default", _("Ver novedades")), ("novedades", _("Ver novedades"))] if pagina else []
        numero = avisos.mostrar(_("UnaiOS se ha actualizado"), texto, botones)
        if numero is None:
            return 1
        respuesta = avisos.atender(numero, lambda: True)
        if pagina and respuesta in ("default", "novedades"):
            _lanzar(["xdg-open", pagina], avisos.pases.get(numero, ""))
        return 0
    finally:
        avisos.terminar()


# ── Entrada ──────────────────────────────────────────────────────────────────

def principal(argumentos: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if "-h" in argumentos or "--help" in argumentos:
        print(_("Uso: novedades [--prueba]"))
        return 0
    if not sistema.existe("busctl") or not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        return 0
    instalada, candidata = versiones()
    if "--prueba" in argumentos:
        return avisar_disponible(instalada or __version__, candidata, prueba=True)
    if not instalada or sistema.es_sesion_en_vivo():
        return 0

    estado = sistema.leer_estado()
    conocida = str(estado.get("version_conocida") or "")
    anterior = conocida or _version_anterior(instalada)
    if conocida != instalada:
        sistema.guardar_estado(version_conocida=instalada)

    if candidata and es_posterior(candidata, instalada):
        try:
            hace = time.time() - float(estado.get("novedad_avisada_el") or 0)
        except (TypeError, ValueError):
            hace = REPETIR_CADA
        if estado.get("novedad_avisada") == candidata and 0 <= hace < REPETIR_CADA:
            return 0
        return avisar_disponible(instalada, candidata)
    if anterior and es_posterior(instalada, anterior):
        return avisar_actualizada(instalada)
    return 0
