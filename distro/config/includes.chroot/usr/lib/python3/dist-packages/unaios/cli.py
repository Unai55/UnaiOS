"""La orden «unai»: UnaiOS desde el terminal."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from . import __version__, sistema
from .i18n import _

_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _pinta(texto: str, codigo: str) -> str:
    return "\033[%sm%s\033[0m" % (codigo, texto) if _COLOR else texto


def azul(texto: str) -> str:
    return _pinta(texto, "38;2;91;140;255")


def tenue(texto: str) -> str:
    return _pinta(texto, "2")


def negrita(texto: str) -> str:
    return _pinta(texto, "1")


def punto(valor: bool | None, si: str, no: str, sin_dato: str = "—") -> str:
    if valor is None:
        return tenue("—  " + sin_dato)
    return (_pinta("●", "38;2;61;220;151") + "  " + si) if valor else (_pinta("○", "38;2;255;180;84") + "  " + no)


def fila(etiqueta: str, valor: str) -> None:
    print("  %s %s" % (tenue((etiqueta + " ").ljust(30, "·")), valor))


def error(texto: str) -> int:
    print(_pinta("unai:", "1;38;2;255;92;122") + " " + texto, file=sys.stderr)
    return 1


def resultado(correcto: bool, mensaje: str, hecho: str) -> int:
    if correcto:
        print(_pinta("✓", "38;2;61;220;151") + " " + hecho)
        return 0
    return error(mensaje or _("no se ha podido completar la operación."))


# ── Órdenes ──────────────────────────────────────────────────────────────────

def o_estado(argumentos: list[str]) -> int:
    memoria = sistema.memoria()
    total, libre = sistema.disco_raiz()
    print(negrita(azul(sistema.nombre_del_sistema())))
    fila(_("Núcleo"), "Linux %s · %s" % (sistema.nucleo(), sistema.tipo_de_sesion()))
    fila(_("Tema"), "%s · %s %s · %s %s" % (
        sistema.tema_actual() or _("personalizado"), _("acento"), sistema.acento_actual(),
        _("disposición"), sistema.disposicion_actual() or "—"))
    perfil = sistema.perfil_energia()
    if perfil:
        fila(_("Energía"), perfil)
    fila(_("Memoria"), _("%s libres de %s") % (
        sistema.tamano_legible(memoria["disponible"]), sistema.tamano_legible(memoria["total"])))
    comprimida = sistema.zram()
    if comprimida and comprimida["datos"]:
        fila(_("Memoria comprimida"), _("%s guardados en %s") % (
            sistema.tamano_legible(comprimida["datos"]), sistema.tamano_legible(comprimida["ocupado"])))
    elif comprimida:
        fila(_("Memoria comprimida"), _("preparada (%s), aún sin usar") % sistema.tamano_legible(comprimida["tamano"]))
    fila(_("Disco del sistema"), _("%s libres de %s") % (sistema.tamano_legible(libre), sistema.tamano_legible(total)))
    arranque = sistema.tiempo_de_arranque()
    if arranque:
        fila(_("Último arranque"), arranque)
    fila(_("Cortafuegos"), punto(sistema.cortafuegos_activo(), _("activo"), _("desactivado"), _("no instalado")))
    fila(_("Actualizaciones automáticas"), punto(sistema.actualizaciones_automaticas(), _("activas"), _("desactivadas")))
    fila(_("Aislamiento de aplicaciones"), punto(sistema.apparmor_activo(), "AppArmor", _("desactivado")))
    fila(_("Arranque seguro"), punto(sistema.arranque_seguro(), _("activo"), _("desactivado"), _("equipo sin UEFI")))
    fila(_("Disco cifrado"), punto(sistema.disco_cifrado(), _("sí"), _("no")))
    print(tenue("\n  " + _("Escribe «unai ayuda» para ver todo lo que puedes hacer.")))
    return 0


def o_info(argumentos: list[str]) -> int:
    if sistema.existe("fastfetch"):
        os.execvp("fastfetch", ["fastfetch", *argumentos])
    return o_estado(argumentos)


def o_actualizar(argumentos: list[str]) -> int:
    estado = sistema.admin("actualizar")
    if sistema.existe("flatpak") and (Path.home() / ".local/share/flatpak/app").is_dir():
        sistema.ejecutar(["flatpak", "update", "--user", "-y", "--noninteractive"], None)
    return estado


def o_limpiar(argumentos: list[str]) -> int:
    estado = sistema.admin("limpiar")
    miniaturas = Path.home() / ".cache/thumbnails"
    limite = time.time() - 30 * 86400
    liberado = 0
    if miniaturas.is_dir():
        for archivo in miniaturas.rglob("*"):
            try:
                if archivo.is_file() and archivo.stat().st_atime < limite:
                    liberado += archivo.stat().st_size
                    archivo.unlink()
            except OSError:
                pass
    if liberado:
        print(_("Miniaturas antiguas borradas: %s") % sistema.tamano_legible(liberado))
    return estado


def o_instalar(argumentos: list[str]) -> int:
    if not argumentos:
        return error(_("indica qué quieres instalar, por ejemplo: unai instalar vlc"))
    estado = sistema.admin("instalar", *argumentos)
    if estado not in (0, 126, 127, 130):
        print(tenue(_("¿No aparece? Búscala con «unai buscar %s» o en la tienda de aplicaciones (Discover).")
                    % argumentos[0]))
    return estado


def o_quitar(argumentos: list[str]) -> int:
    if not argumentos:
        return error(_("indica qué quieres desinstalar, por ejemplo: unai quitar vlc"))
    return sistema.admin("quitar", *argumentos)


def o_buscar(argumentos: list[str]) -> int:
    if not argumentos:
        return error(_("indica qué buscar, por ejemplo: unai buscar editor de vídeo"))
    texto = " ".join(argumentos)
    codigo, salida = sistema.ejecutar(["apt-cache", "search", "--", *argumentos], 60)
    lineas = salida.splitlines() if codigo == 0 else []
    print(negrita(_("Paquetes del sistema")) + tenue("  (unai instalar NOMBRE)"))
    if lineas:
        for linea in lineas[:25]:
            nombre, _sep, descripcion = linea.partition(" - ")
            print("  %s %s" % (azul(nombre.ljust(28)), descripcion))
        if len(lineas) > 25:
            print(tenue("  " + _("… y %d más. Afina la búsqueda para verlos.") % (len(lineas) - 25)))
    else:
        print(tenue("  " + _("Sin resultados. Si acabas de instalar el sistema, ejecuta antes «unai actualizar».")))
    if sistema.existe("flatpak"):
        codigo, salida = sistema.ejecutar(["flatpak", "search", "--columns=name,application,description", texto], 90)
        print("\n" + negrita(_("Tienda de aplicaciones (Flathub)")) + tenue("  (flatpak install ID)"))
        filas = [linea.split("\t") for linea in salida.splitlines() if "\t" in linea] if codigo == 0 else []
        if filas:
            for campos in filas[:15]:
                print("  %s %s  %s" % (azul(campos[0][:26].ljust(26)), campos[1], tenue(campos[2][:60] if len(campos) > 2 else "")))
        else:
            print(tenue("  " + _("Sin resultados (hace falta conexión a Internet).")))
    return 0


def o_tema(argumentos: list[str]) -> int:
    if not argumentos:
        print(_("Tema actual: %s") % (sistema.tema_actual() or _("personalizado")))
        print(tenue(_("Cámbialo con: unai tema oscuro | claro")))
        return 0
    nombre = {"dark": "oscuro", "light": "claro"}.get(argumentos[0].lower(), argumentos[0].lower())
    correcto, mensaje = sistema.aplicar_tema(nombre)
    return resultado(correcto, mensaje, _("Tema %s aplicado.") % nombre)


def o_acento(argumentos: list[str]) -> int:
    if not argumentos:
        print(_("Color de acento actual: %s") % sistema.acento_actual())
        for nombre, color in sistema.ACENTOS.items():
            rojo, verde, azul_ = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
            print("  %s %s %s" % (_pinta("██", "38;2;%d;%d;%d" % (rojo, verde, azul_)), nombre.ljust(10),
                                  tenue("%s  %s" % (color, sistema.NOMBRES_DE_ACENTO.get(nombre, "")))))
        print(tenue(_("Cámbialo con: unai acento NOMBRE  (o un color como #FF8800)")))
        return 0
    correcto, mensaje = sistema.aplicar_acento(argumentos[0])
    return resultado(correcto, mensaje, _("Color de acento aplicado."))


def o_disposicion(argumentos: list[str]) -> int:
    if not argumentos:
        actual = sistema.disposicion_actual()
        for identificador, nombre, descripcion, _plantilla in sistema.DISPOSICIONES:
            marca = azul("●") if identificador == actual else " "
            print(" %s %s %s" % (marca, identificador.ljust(10), tenue("%s — %s" % (nombre, descripcion))))
        print(tenue(_("Cámbiala con: unai disposicion NOMBRE  (sustituye los paneles actuales)")))
        return 0
    correcto, mensaje = sistema.aplicar_disposicion(argumentos[0].lower())
    return resultado(correcto, mensaje, _("Disposición aplicada."))


def o_fondo(argumentos: list[str]) -> int:
    if not argumentos:
        for fondo in sistema.fondos():
            print("  %s %s" % (azul(Path(fondo["ruta"]).name.ljust(22)), tenue(fondo["nombre"])))
        print(tenue(_("Cámbialo con: unai fondo NOMBRE  (o la ruta de una imagen)")))
        return 0
    correcto, mensaje = sistema.aplicar_fondo(" ".join(argumentos))
    return resultado(correcto, mensaje, _("Fondo de pantalla cambiado."))


def o_energia(argumentos: list[str]) -> int:
    disponibles = sistema.perfiles_energia()
    if not argumentos:
        if not disponibles:
            return error(_("este equipo no ofrece perfiles de energía."))
        actual = sistema.perfil_energia()
        for nombre in disponibles:
            print(" %s %s" % (azul("●") if nombre == actual else " ", nombre))
        print(tenue(_("Cámbialo con: unai energia ahorro | equilibrado | rendimiento")))
        return 0
    nombre = {"power-saver": "ahorro", "balanced": "equilibrado", "performance": "rendimiento",
              "maximo": "rendimiento"}.get(argumentos[0].lower(), argumentos[0].lower())
    if nombre in sistema.PERFILES_ENERGIA and nombre not in disponibles:
        return error(_("este equipo no admite el perfil «%s».") % nombre)
    correcto, mensaje = sistema.fijar_perfil_energia(nombre)
    return resultado(correcto, mensaje, _("Perfil de energía: %s.") % nombre)


def _interruptor(argumentos: list[str], tarea: str, estado, nombre: str) -> int:
    accion = {"on": "activar", "off": "desactivar", "enable": "activar", "disable": "desactivar",
              "status": "estado"}.get(argumentos[0].lower(), argumentos[0].lower()) if argumentos else "estado"
    if accion == "estado":
        print("%s: %s" % (nombre, punto(estado(), _("activo"), _("desactivado"), _("no instalado"))))
        return 0
    if accion not in ("activar", "desactivar"):
        return error(_("usa: activar, desactivar o estado."))
    return sistema.admin(tarea, accion)


def o_cortafuegos(argumentos: list[str]) -> int:
    return _interruptor(argumentos, "cortafuegos", sistema.cortafuegos_activo, _("Cortafuegos"))


def o_actualizaciones(argumentos: list[str]) -> int:
    return _interruptor(argumentos, "actualizaciones-auto", sistema.actualizaciones_automaticas,
                        _("Actualizaciones automáticas"))


def o_arranque(argumentos: list[str]) -> int:
    modo = argumentos[0].lower() if argumentos else ""
    modo = {"menú": "menu", "rápido": "rapido", "fast": "rapido", "quick": "rapido"}.get(modo, modo)
    if modo not in ("menu", "rapido"):
        print(_("Último arranque: %s") % (sistema.tiempo_de_arranque() or "—"))
        print(tenue(_("unai arranque menu     muestra el menú de arranque durante 5 segundos")))
        print(tenue(_("unai arranque rapido   arranca directamente (pulsa Esc o Mayús para ver el menú)")))
        return 0
    return sistema.admin("arranque", modo)


def o_windows(argumentos: list[str]) -> int:
    from . import windows
    if not argumentos or argumentos[0] in ("estado", "status"):
        version = sistema.version_wine()
        print("%s: %s" % (_("Compatibilidad con Windows"), version or _("no instalada")))
        print("%s: %s" % (_("Carpeta de Windows"),
                          str(sistema.carpeta_wine()) if sistema.wine_preparado() else _("se creará al abrir el primer programa")))
        print(tenue(_("unai windows PROGRAMA.exe   abre un programa o instalador de Windows")))
        print(tenue(_("unai windows configurar     ajustes de compatibilidad (winecfg)")))
        print(tenue(_("unai windows componentes    instala .NET, Visual C++, tipografías… (winetricks)")))
        return 0
    if argumentos[0] in ("configurar", "configure"):
        return windows.configurar()
    if argumentos[0] in ("componentes", "components"):
        return windows.componentes()
    if argumentos[0] in ("preparar", "prepare"):
        return 0 if windows.preparar(avisos=False) else 1
    return windows.abrir_programa(argumentos[0], argumentos[1:])


def o_centro(argumentos: list[str]) -> int:
    return 0 if sistema.abrir(["unaios-hub", *argumentos]) else error(_("no se ha podido abrir el Centro UnaiOS."))


def o_ajustes(argumentos: list[str]) -> int:
    return 0 if sistema.abrir(sistema.orden_de_ajustes(argumentos[0] if argumentos else "")) else 1


def o_version(argumentos: list[str]) -> int:
    print("unai %s — %s" % (__version__, sistema.nombre_del_sistema()))
    return 0


# (orden, función, argumentos, descripción)
ORDENES = [
    ("estado", o_estado, "", _("resumen del sistema: seguridad, memoria, disco y arranque")),
    ("info", o_info, "", _("ficha del equipo con el logotipo de UnaiOS")),
    ("actualizar", o_actualizar, "", _("actualiza el sistema y las aplicaciones")),
    ("limpiar", o_limpiar, "", _("libera espacio: paquetes sin uso, cachés y registros antiguos")),
    ("instalar", o_instalar, "APP…", _("instala aplicaciones")),
    ("quitar", o_quitar, "APP…", _("desinstala aplicaciones")),
    ("buscar", o_buscar, "TEXTO", _("busca aplicaciones en el sistema y en la tienda")),
    ("tema", o_tema, "[oscuro|claro]", _("cambia entre el aspecto oscuro y el claro")),
    ("acento", o_acento, "[COLOR]", _("color de acento: un nombre de la paleta o #RRGGBB")),
    ("disposicion", o_disposicion, "[NOMBRE]", _("escritorio al estilo UnaiOS, Windows, macOS, Ubuntu…")),
    ("fondo", o_fondo, "[IMAGEN]", _("fondo de pantalla")),
    ("energia", o_energia, "[PERFIL]", _("ahorro, equilibrado o rendimiento")),
    ("cortafuegos", o_cortafuegos, "[activar|desactivar]", _("protección frente a conexiones entrantes")),
    ("actualizaciones", o_actualizaciones, "[activar|desactivar]", _("actualizaciones automáticas de seguridad")),
    ("arranque", o_arranque, "[menu|rapido]", _("tiempo de arranque y menú de inicio")),
    ("windows", o_windows, "[PROGRAMA.exe]", _("abre programas de Windows y ajusta su compatibilidad")),
    ("centro", o_centro, "", _("abre el Centro UnaiOS")),
    ("ajustes", o_ajustes, "[MÓDULO]", _("abre Preferencias del sistema")),
    ("version", o_version, "", _("versión de UnaiOS")),
]

ALIAS = {
    "status": "estado", "update": "actualizar", "upgrade": "actualizar", "clean": "limpiar",
    "install": "instalar", "remove": "quitar", "uninstall": "quitar", "search": "buscar",
    "theme": "tema", "accent": "acento", "layout": "disposicion", "disposición": "disposicion",
    "wallpaper": "fondo", "power": "energia", "energía": "energia", "firewall": "cortafuegos",
    "updates": "actualizaciones", "boot": "arranque", "win": "windows", "wine": "windows",
    "hub": "centro", "settings": "ajustes", "versión": "version", "--version": "version", "-v": "version",
}


def o_ayuda(argumentos: list[str]) -> int:
    print(negrita(azul("unai")) + " — " + _("UnaiOS desde el terminal") + "\n")
    print(_("Uso: unai ORDEN [opciones]") + "\n")
    for nombre, _funcion, parametros, descripcion in ORDENES:
        print("  %s %s" % (azul(("%s %s" % (nombre, parametros)).ljust(36)), descripcion))
    print("\n" + tenue(_("Las órdenes también se entienden en inglés: update, install, theme, layout…")))
    return 0


def principal(argumentos: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if not argumentos:
        return o_estado([])
    orden = argumentos[0].lower()
    if orden in ("ayuda", "help", "-h", "--help"):
        return o_ayuda(argumentos[1:])
    orden = ALIAS.get(orden, orden)
    for nombre, funcion, _parametros, _descripcion in ORDENES:
        if nombre == orden:
            try:
                return funcion(argumentos[1:])
            except KeyboardInterrupt:
                print()
                return 130
    return error(_("no conozco la orden «%s». Escribe «unai ayuda».") % argumentos[0])
