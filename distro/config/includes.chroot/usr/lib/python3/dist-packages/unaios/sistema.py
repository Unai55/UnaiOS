"""Operaciones del sistema que comparten el Centro UnaiOS y la orden «unai».

Todo lo que hay aquí se ejecuta con los permisos del usuario. Lo que necesita
ser administrador pasa por «unaios-admin», que pide permiso con polkit.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import threading
from pathlib import Path

from .i18n import _

AYUDANTE = "/usr/lib/unaios/unaios-admin"
# Carpeta de datos compartidos. Solo cambia al probar las herramientas sin
# instalarlas (UNAIOS_DATOS=…/usr/share); únicamente se leen imágenes de ella.
DATOS = Path(os.environ.get("UNAIOS_DATOS") or "/usr/share")
CARPETA_ESTADO = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "unaios"

TEMAS = {
    "oscuro": "org.unaios.desktop",
    "claro": "org.unaios.light.desktop",
}

ACENTOS = {
    "azul": "#5B8CFF",
    "violeta": "#8B6CFF",
    "turquesa": "#22D3C5",
    "verde": "#3DDC97",
    "ambar": "#FFB454",
    "naranja": "#FF8A4C",
    "rosa": "#FF5C9A",
    "rojo": "#FF5C7A",
    "grafito": "#8C94AB",
}
ACENTO_PREDETERMINADO = "#5B8CFF"
NOMBRES_DE_ACENTO = {
    "azul": _("Azul"), "violeta": _("Violeta"), "turquesa": _("Turquesa"), "verde": _("Verde"),
    "ambar": _("Ámbar"), "naranja": _("Naranja"), "rosa": _("Rosa"), "rojo": _("Rojo"), "grafito": _("Grafito"),
}
_OTROS_NOMBRES_DE_ACENTO = {
    "blue": "azul", "violet": "violeta", "purple": "violeta", "morado": "violeta", "teal": "turquesa",
    "turquoise": "turquesa", "green": "verde", "amber": "ambar", "ámbar": "ambar", "orange": "naranja",
    "pink": "rosa", "red": "rojo", "graphite": "grafito", "grey": "grafito", "gray": "grafito", "gris": "grafito",
}

# (identificador, nombre, descripción, plantilla de Plasma)
DISPOSICIONES = [
    ("unaios", "UnaiOS", _("Barra flotante con el menú y las aplicaciones centrados"),
     "org.unaios.desktop.panelUnaios"),
    ("windows11", "Windows 11", _("Barra de tareas inferior con los iconos centrados"),
     "org.unaios.desktop.panelWindows11"),
    ("windows", _("Windows clásico"), _("Menú a la izquierda y ventanas con su nombre"),
     "org.unaios.desktop.panelWindows"),
    ("macos", "macOS", _("Barra superior con menú global y dock centrado"),
     "org.unaios.desktop.panelMac"),
    ("ubuntu", "Ubuntu / GNOME", _("Barra superior y dock vertical a la izquierda"),
     "org.unaios.desktop.panelUbuntu"),
    ("minimo", _("Mínimo"), _("Un dock pequeño que se esconde solo"),
     "org.unaios.desktop.panelMinimo"),
]

PERFILES_ENERGIA = {
    "ahorro": "power-saver",
    "equilibrado": "balanced",
    "rendimiento": "performance",
}


# ── Utilidades ───────────────────────────────────────────────────────────────

def _completar_entorno() -> None:
    """Deja el entorno como lo tiene una sesión de Plasma.

    Plasma guarda los valores del tema global en ~/.config/kdedefaults y antepone
    esa carpeta a XDG_CONFIG_DIRS al iniciar la sesión. Fuera de ella (otra
    consola, «sudo -u», una tarea programada) faltaría, y sus herramientas
    tomarían por actual un esquema de colores que no lo es.
    """
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    carpeta = os.path.join(base, "kdedefaults")
    rutas = [ruta for ruta in os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":") if ruta]
    if carpeta not in rutas:
        os.environ["XDG_CONFIG_DIRS"] = ":".join([carpeta] + rutas)


_completar_entorno()


def ejecutar(orden: list[str], espera: float | None = 30) -> tuple[int, str]:
    """Ejecuta una orden y devuelve (código de salida, salida de texto)."""
    try:
        resultado = subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors="replace", timeout=espera, check=False)
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError as error:
        return 126, str(error)
    return resultado.returncode, resultado.stdout.strip()


def existe(programa: str) -> bool:
    return shutil.which(programa) is not None


def leer(ruta: str) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def es_sesion_en_vivo() -> bool:
    return "boot=live" in leer("/proc/cmdline").split()


def os_release() -> dict[str, str]:
    datos: dict[str, str] = {}
    for linea in leer("/etc/os-release").splitlines():
        if "=" in linea and not linea.startswith("#"):
            clave, valor = linea.split("=", 1)
            datos[clave] = valor.strip().strip('"')
    return datos


def nombre_del_sistema() -> str:
    return os_release().get("PRETTY_NAME", "UnaiOS")


def nombre_de_usuario() -> str:
    """Nombre para saludar: el nombre completo si existe, si no el de la cuenta."""
    try:
        import pwd
        datos = pwd.getpwuid(os.getuid())
        completo = datos.pw_gecos.split(",")[0].strip()
        return completo or datos.pw_name
    except (ImportError, KeyError):
        return os.environ.get("USER", "")


def leer_estado() -> dict:
    try:
        return json.loads((CARPETA_ESTADO / "estado.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_estado(**cambios) -> None:
    estado = leer_estado()
    estado.update(cambios)
    try:
        CARPETA_ESTADO.mkdir(parents=True, exist_ok=True)
        (CARPETA_ESTADO / "estado.json").write_text(json.dumps(estado, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def abrir(orden: list[str]) -> bool:
    """Lanza un programa sin esperar a que termine."""
    try:
        proceso = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    # Alguien tiene que recoger el proceso cuando termine; si no, queda como
    # «zombi» mientras siga abierto quien lo lanzó (el Centro UnaiOS).
    threading.Thread(target=proceso.wait, daemon=True).start()
    return True


def orden_de_ajustes(modulo: str = "") -> list[str]:
    """Orden que abre Preferencias del sistema, en un módulo concreto si se indica."""
    if modulo and existe("systemsettings"):
        return ["systemsettings", modulo]
    if modulo and existe("kcmshell6"):
        return ["kcmshell6", modulo]
    return ["systemsettings"]


# ── Aspecto ──────────────────────────────────────────────────────────────────

def _kread(archivo: str, grupo: str, clave: str) -> str:
    codigo, salida = ejecutar(["kreadconfig6", "--file", archivo, "--group", grupo, "--key", clave], 10)
    return salida if codigo == 0 else ""


def tema_actual() -> str | None:
    """«oscuro», «claro» o None si se usa otro tema global."""
    paquete = _kread("kdeglobals", "KDE", "LookAndFeelPackage")
    for nombre, identificador in TEMAS.items():
        if paquete == identificador:
            return nombre
    return None


def aplicar_tema(nombre: str) -> tuple[bool, str]:
    identificador = TEMAS.get(nombre)
    if identificador is None:
        return False, _("Tema desconocido: %s") % nombre
    codigo, salida = ejecutar(["plasma-apply-lookandfeel", "--apply", identificador], 60)
    return codigo == 0, salida


def normalizar_color(color: str) -> str | None:
    """Acepta un nombre de la paleta o un color #RRGGBB; devuelve #RRGGBB."""
    color = color.strip().lower()
    color = _OTROS_NOMBRES_DE_ACENTO.get(color, color)
    if color in ACENTOS:
        return ACENTOS[color]
    if re.fullmatch(r"#?[0-9a-f]{6}", color):
        return "#" + color.lstrip("#").upper()
    return None


def acento_actual() -> str:
    valor = _kread("kdeglobals", "General", "AccentColor")
    partes = [parte for parte in valor.split(",") if parte.strip().isdigit()]
    if len(partes) >= 3:
        return "#%02X%02X%02X" % tuple(min(255, int(parte)) for parte in partes[:3])
    return ACENTO_PREDETERMINADO


def aplicar_acento(color: str) -> tuple[bool, str]:
    hexadecimal = normalizar_color(color)
    if hexadecimal is None:
        return False, _("Color no válido: %s") % color
    # Plasma tiñe con el acento el esquema de colores en uso, pero solo lo
    # recuerda si además queda anotado en kdeglobals: así se conserva al pasar
    # del tema claro al oscuro (o a cualquier otro esquema de colores).
    clave = ["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "AccentColor"]
    if hexadecimal.upper() == ACENTO_PREDETERMINADO.upper():
        # El azul de UnaiOS es el del propio esquema de colores: se retira el
        # acento y el esquema recupera sus colores originales, sin teñir
        # («transparent» es la forma de pedírselo a Plasma).
        ejecutar([*clave, "--delete"], 10)
        codigo, salida = ejecutar(["plasma-apply-colorscheme", "--accent-color", "transparent"], 30)
    else:
        componentes = ",".join(str(int(hexadecimal[i:i + 2], 16)) for i in (1, 3, 5))
        ejecutar([*clave, componentes], 10)
        ejecutar(["kwriteconfig6", "--file", "kdeglobals", "--group", "General",
                  "--key", "accentColorFromWallpaper", "--type", "bool", "false"], 10)
        codigo, salida = ejecutar(["plasma-apply-colorscheme", "--accent-color", hexadecimal], 30)
    if codigo == 0:
        # Esa orden avisa del cambio antes de terminar de guardar los colores,
        # y el panel se queda con los anteriores: con el aviso repetido, ya
        # guardados, se pone al día.
        ejecutar(["busctl", "--user", "emit", "/KGlobalSettings", "org.kde.KGlobalSettings",
                  "notifyChange", "ii", "0", "0"], 10)
    return codigo == 0, salida


def disposicion_actual() -> str | None:
    return leer_estado().get("disposicion", "unaios")


def aplicar_disposicion(identificador: str) -> tuple[bool, str]:
    """Sustituye los paneles del escritorio por los de la disposición elegida."""
    plantilla = next((d[3] for d in DISPOSICIONES if d[0] == identificador), None)
    if plantilla is None:
        return False, _("Disposición desconocida: %s") % identificador
    guion = (
        "var ids = [];"
        "for (var i = 0; i < panelIds.length; ++i) { ids.push(panelIds[i]); }"
        "for (var j = 0; j < ids.length; ++j) { var p = panelById(ids[j]); if (p) { p.remove(); } }"
        'loadTemplate("%s");' % plantilla
    )
    codigo, salida = ejecutar(["busctl", "--user", "call", "org.kde.plasmashell", "/PlasmaShell",
                               "org.kde.PlasmaShell", "evaluateScript", "s", guion], 30)
    if codigo == 0:
        guardar_estado(disposicion=identificador)
        return True, ""
    return False, salida or _("No se pudo hablar con el escritorio. ¿Está abierta la sesión de Plasma?")


def fondos() -> list[dict[str, str]]:
    """Fondos de pantalla instalados: los de UnaiOS primero."""
    encontrados = []
    for base in (DATOS / "wallpapers", Path.home() / ".local/share/wallpapers"):
        if not base.is_dir():
            continue
        for carpeta in sorted(base.iterdir()):
            if not (carpeta / "metadata.json").is_file():
                continue
            try:
                datos = json.loads((carpeta / "metadata.json").read_text(encoding="utf-8"))
                nombre = datos.get("KPlugin", {}).get("Name", carpeta.name)
            except (OSError, ValueError):
                nombre = carpeta.name
            miniatura = ""
            for candidata in ("contents/screenshot.jpg", "contents/screenshot.png", "contents/screenshot.webp"):
                if (carpeta / candidata).is_file():
                    miniatura = str(carpeta / candidata)
                    break
            encontrados.append({"nombre": nombre, "ruta": str(carpeta), "miniatura": miniatura,
                                "propio": carpeta.name.startswith("UnaiOS")})
    encontrados.sort(key=lambda fondo: (not fondo["propio"], fondo["nombre"].lower()))
    return encontrados


def aplicar_fondo(ruta: str) -> tuple[bool, str]:
    candidata = Path(ruta).expanduser()
    if not candidata.exists():
        # También se acepta el nombre de un fondo instalado («UnaiOS-Bosque»).
        for fondo in fondos():
            if ruta.lower() in (Path(fondo["ruta"]).name.lower(), fondo["nombre"].lower()):
                candidata = Path(fondo["ruta"])
                break
        else:
            return False, _("No existe el fondo: %s") % ruta
    codigo, salida = ejecutar(["plasma-apply-wallpaperimage", str(candidata.resolve())], 30)
    return codigo == 0, salida


# ── Energía y rendimiento ────────────────────────────────────────────────────

def perfiles_energia() -> list[str]:
    """Perfiles que admite este equipo, con nuestros nombres."""
    codigo, salida = ejecutar(["powerprofilesctl", "list"], 10)
    if codigo != 0:
        return []
    presentes = set(re.findall(r"^\*?\s*(performance|balanced|power-saver):", salida, re.MULTILINE))
    return [nombre for nombre, interno in PERFILES_ENERGIA.items() if interno in presentes]


def perfil_energia() -> str | None:
    codigo, salida = ejecutar(["powerprofilesctl", "get"], 10)
    if codigo != 0:
        return None
    return next((nombre for nombre, interno in PERFILES_ENERGIA.items() if interno == salida.strip()), None)


def fijar_perfil_energia(nombre: str) -> tuple[bool, str]:
    interno = PERFILES_ENERGIA.get(nombre)
    if interno is None:
        return False, _("Perfil desconocido: %s") % nombre
    codigo, salida = ejecutar(["powerprofilesctl", "set", interno], 10)
    return codigo == 0, salida


def memoria() -> dict[str, int]:
    """Memoria en bytes: total, disponible, intercambio total y libre."""
    datos = {}
    for linea in leer("/proc/meminfo").splitlines():
        partes = linea.split()
        if len(partes) >= 2 and partes[1].isdigit():
            datos[partes[0].rstrip(":")] = int(partes[1]) * 1024
    return {
        "total": datos.get("MemTotal", 0),
        "disponible": datos.get("MemAvailable", 0),
        "intercambio": datos.get("SwapTotal", 0),
        "intercambio_libre": datos.get("SwapFree", 0),
    }


def zram() -> dict[str, int] | None:
    """Memoria comprimida: tamaño, datos guardados y lo que ocupan de verdad."""
    estadisticas = leer("/sys/block/zram0/mm_stat").split()
    tamano = leer("/sys/block/zram0/disksize").strip()
    if len(estadisticas) < 3 or not tamano.isdigit() or int(tamano) == 0:
        return None
    datos, ocupado = int(estadisticas[0]), int(estadisticas[2])
    if datos < 1024 * 1024:
        # Unos pocos KB son la cabecera del área de intercambio, no datos reales.
        datos = ocupado = 0
    return {"tamano": int(tamano), "datos": datos, "ocupado": ocupado}


def disco_raiz() -> tuple[int, int]:
    """(total, libre) del disco del sistema, en bytes."""
    try:
        uso = shutil.disk_usage("/")
        return uso.total, uso.free
    except OSError:
        return 0, 0


def tiempo_de_arranque(salida: str | None = None) -> str:
    """Lo que tardó el último arranque, listo para mostrar («8,4 s», «1 min 5 s»).

    Lo mide systemd; si ya se tiene la salida de «systemd-analyze time» se
    puede pasar para no ejecutarlo otra vez. Devuelve «» si aún no se sabe.
    """
    if salida is None:
        codigo, salida = ejecutar(["systemd-analyze", "time"], 15)
        if codigo != 0:
            return ""
    # «Startup finished in 2.1s (kernel) + 6.3s (userspace) = 8.4s» o «… = 1min 2.345s»
    encontrado = re.search(r"=\s*([0-9a-z. ]+?)\s*$", salida.splitlines()[0] if salida else "")
    if not encontrado:
        return ""
    segundos = 0.0
    for cantidad, unidad in re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*(h|min|ms|s)", encontrado.group(1)):
        segundos += float(cantidad) * {"h": 3600, "min": 60, "s": 1, "ms": 0.001}[unidad]
    if segundos <= 0:
        return ""
    if segundos < 60:
        return "%s s" % numero(segundos, 1)
    return "%d min %d s" % (segundos // 60, round(segundos % 60))


def procesador() -> str:
    for linea in leer("/proc/cpuinfo").splitlines():
        if linea.startswith("model name"):
            modelo = re.sub(r"\s+", " ", linea.split(":", 1)[1]).strip()
            return "%s (%d %s)" % (modelo, os.cpu_count() or 1, _("hilos"))
    return platform.processor() or platform.machine()


def graficos() -> list[str]:
    codigo, salida = ejecutar(["lspci", "-mm"], 10)
    tarjetas = []
    if codigo == 0:
        for linea in salida.splitlines():
            try:
                campos = shlex.split(linea)
            except ValueError:
                continue
            if len(campos) >= 4 and campos[1] in ("VGA compatible controller", "3D controller", "Display controller"):
                fabricante = re.sub(r"\s*(Corporation|Technologies Inc|, Inc\.|Inc\.|Co\., Ltd\.)", "", campos[2])
                tarjetas.append(("%s %s" % (fabricante, campos[3])).strip())
    return tarjetas


def nucleo() -> str:
    return platform.release()


def tipo_de_sesion() -> str:
    tipo = os.environ.get("XDG_SESSION_TYPE", "")
    return {"wayland": "Wayland", "x11": "X11"}.get(tipo, tipo or "—")


_SEPARADOR_DECIMAL: str | None = None


def numero(valor: float, decimales: int = 1) -> str:
    """Un número con la coma o el punto decimal que use la región de la sesión."""
    global _SEPARADOR_DECIMAL
    if _SEPARADOR_DECIMAL is None:
        codigo, salida = ejecutar(["locale", "decimal_point"], 5)
        salida = salida.strip()
        _SEPARADOR_DECIMAL = salida if codigo == 0 and salida in (",", ".") else "."
    return ("%.*f" % (decimales, valor)).replace(".", _SEPARADOR_DECIMAL)


def tamano_legible(octetos: float) -> str:
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if abs(octetos) < 1024 or unidad == "TB":
            return "%s %s" % (numero(octetos, 0 if unidad in ("B", "KB", "MB") else 1), unidad)
        octetos /= 1024
    return ""


# ── Seguridad ────────────────────────────────────────────────────────────────

def cortafuegos_activo() -> bool | None:
    """True/False según la configuración de ufw; None si no está instalado."""
    texto = leer("/etc/ufw/ufw.conf")
    if not texto:
        return None
    encontrado = re.search(r"^ENABLED=(\w+)", texto, re.MULTILINE)
    return bool(encontrado and encontrado.group(1).lower() == "yes")


def actualizaciones_automaticas() -> bool:
    texto = leer("/etc/apt/apt.conf.d/20auto-upgrades")
    encontrado = re.search(r'APT::Periodic::Unattended-Upgrade\s+"(\d+)"', texto)
    return bool(encontrado and encontrado.group(1) != "0")


def arranque_seguro() -> bool | None:
    """Estado de Secure Boot; None si el equipo no arranca por UEFI."""
    if not Path("/sys/firmware/efi").is_dir():
        return None
    try:
        for variable in Path("/sys/firmware/efi/efivars").glob("SecureBoot-*"):
            contenido = variable.read_bytes()
            return len(contenido) >= 5 and contenido[4] == 1
    except OSError:
        pass
    return False


def disco_cifrado() -> bool:
    codigo, salida = ejecutar(["lsblk", "-rno", "TYPE"], 10)
    return codigo == 0 and "crypt" in salida.split()


def apparmor_activo() -> bool:
    return leer("/sys/module/apparmor/parameters/enabled").strip().upper().startswith("Y")


# ── Programas de Windows ─────────────────────────────────────────────────────

def carpeta_wine() -> Path:
    return Path(os.environ.get("WINEPREFIX", str(Path.home() / ".wine")))


def version_wine() -> str:
    codigo, salida = ejecutar(["wine", "--version"], 15)
    if codigo != 0 or not salida:
        return ""
    return salida.splitlines()[-1].replace("wine-", "Wine ").strip()


def wine_preparado() -> bool:
    return (carpeta_wine() / "system.reg").is_file()


# ── Administración (con permiso) ─────────────────────────────────────────────

def orden_admin(*argumentos: str) -> list[str]:
    """Orden completa para ejecutar el ayudante de administración."""
    if os.geteuid() == 0:
        return [AYUDANTE, *argumentos]
    return ["pkexec", AYUDANTE, *argumentos]


def admin(*argumentos: str) -> int:
    """Ejecuta una tarea de administración mostrando su salida en el terminal."""
    try:
        return subprocess.call(orden_admin(*argumentos))
    except FileNotFoundError:
        return 127
    except KeyboardInterrupt:
        return 130
