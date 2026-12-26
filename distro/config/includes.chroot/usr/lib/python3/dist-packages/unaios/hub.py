"""Centro UnaiOS: aspecto, aplicaciones, Windows, rendimiento, seguridad y
sistema en un solo lugar.

La ventana es una interfaz sobre la orden «unai» y sobre Preferencias del
sistema: todo lo que se hace aquí se puede hacer también desde el terminal.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QEvent, QPointF, QProcess, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPalette, QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLayout, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QStackedWidget, QVBoxLayout, QWidget,
)

try:
    from PyQt6.QtNetwork import QLocalServer, QLocalSocket
except ImportError:  # sin este módulo solo se pierde el «una única ventana»
    QLocalServer = QLocalSocket = None

from . import __version__, sistema
from .i18n import _

LOGO = str(sistema.DATOS / "unaios/branding/logo.svg")
TEMAS_GLOBALES = str(sistema.DATOS / "plasma/look-and-feel")

# Aplicaciones populares: se abren en la tienda, que es donde se instalan.
POPULARES = [
    ("Google Chrome", _("Navegador"), "com.google.Chrome", "#4C8BF5"),
    ("Spotify", _("Música"), "com.spotify.Client", "#1DB954"),
    ("VLC", _("Vídeo"), "org.videolan.VLC", "#F48B00"),
    ("Steam", _("Juegos"), "com.valvesoftware.Steam", "#3A6EA5"),
    ("Discord", _("Chat"), "com.discordapp.Discord", "#5865F2"),
    ("Telegram", _("Mensajería"), "org.telegram.desktop", "#2AABEE"),
    ("Visual Studio Code", _("Programación"), "com.visualstudio.code", "#2F80ED"),
    ("OBS Studio", _("Grabación y directos"), "com.obsproject.Studio", "#6B7385"),
    ("GIMP", _("Retoque de fotos"), "org.gimp.GIMP", "#8C6D46"),
    ("Kdenlive", _("Edición de vídeo"), "org.kde.kdenlive", "#527EB2"),
    ("Thunderbird", _("Correo"), "org.mozilla.Thunderbird", "#2F6FDE"),
    ("Bottles", _("Más programas de Windows"), "com.usebottles.bottles", "#E0457B"),
]

ATAJOS = [
    ("Win", _("Abrir el menú de aplicaciones")),
    ("Win + E", _("Explorador de archivos")),
    ("Win + D", _("Mostrar el escritorio")),
    ("Win + L", _("Bloquear la pantalla")),
    ("Win + R", _("Buscar y ejecutar")),
    ("Win + I", _("Preferencias del sistema")),
    ("Win + V", _("Historial del portapapeles")),
    ("Win + .", _("Emojis")),
    ("Win + Shift + S", _("Recortar la pantalla")),
    ("Win + ←  →", _("Acoplar la ventana a un lado")),
    ("Ctrl + Shift + Esc", _("Monitor del sistema")),
    ("Alt + Tab", _("Cambiar de ventana")),
]


# ── Colores ──────────────────────────────────────────────────────────────────

def mezcla(a: QColor, b: QColor, parte: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * parte),
                  round(a.green() + (b.green() - a.green()) * parte),
                  round(a.blue() + (b.blue() - a.blue()) * parte))


def paleta_unaios(oscura: bool = True) -> QPalette:
    """Colores de UnaiOS para cuando el escritorio no los proporciona."""
    if oscura:
        ventana, base, texto, boton, acento, tenue = "#131A2E", "#0E1426", "#E6EAF5", "#1E2742", "#5B8CFF", "#8C94AB"
    else:
        ventana, base, texto, boton, acento, tenue = "#EFF2F8", "#FFFFFF", "#1B2333", "#FCFDFF", "#4F7DF5", "#6B7385"
    paleta = QPalette()
    rol = QPalette.ColorRole
    for clave, color in ((rol.Window, ventana), (rol.Base, base), (rol.AlternateBase, ventana), (rol.Text, texto),
                         (rol.WindowText, texto), (rol.Button, boton), (rol.ButtonText, texto),
                         (rol.Highlight, acento), (rol.HighlightedText, "#FFFFFF"), (rol.ToolTipBase, boton),
                         (rol.ToolTipText, texto), (rol.PlaceholderText, tenue), (rol.Link, acento)):
        paleta.setColor(clave, QColor(color))
    return paleta


class Colores:
    """Colores de la interfaz, derivados de la paleta del escritorio."""

    def __init__(self, paleta: QPalette):
        rol = QPalette.ColorRole
        self.fondo = paleta.color(rol.Window)
        self.texto = paleta.color(rol.WindowText)
        self.base = paleta.color(rol.Base)
        self.acento = paleta.color(rol.Highlight)
        self.sobre_acento = paleta.color(rol.HighlightedText)
        self.oscuro = self.fondo.lightness() < 128
        self.tarjeta = mezcla(self.fondo, self.texto, 0.045) if self.oscuro else mezcla(self.fondo, QColor("#FFFFFF"), 0.85)
        self.lateral = mezcla(self.fondo, QColor("#000000"), 0.22) if self.oscuro else mezcla(self.fondo, self.texto, 0.035)
        self.borde = mezcla(self.fondo, self.texto, 0.13)
        self.realce = mezcla(self.fondo, self.texto, 0.09)
        self.tenue = mezcla(self.fondo, self.texto, 0.60)
        self.acento_suave = mezcla(self.fondo, self.acento, 0.20)
        self.acento_vivo = mezcla(self.acento, QColor("#FFFFFF"), 0.14)
        self.positivo = QColor("#3DDC97" if self.oscuro else "#128A54")
        self.aviso = QColor("#FFB454" if self.oscuro else "#B86E00")

    def hoja(self) -> str:
        c = {nombre: valor.name() for nombre, valor in vars(self).items() if isinstance(valor, QColor)}
        return """
        QWidget#raiz, QDialog {{ background: {fondo}; }}
        QFrame#lateral {{ background: {lateral}; border: none; border-right: 1px solid {borde}; }}
        QLabel {{ color: {texto}; background: transparent; }}
        QLabel[clase="titulo"] {{ font-size: 21pt; font-weight: 600; }}
        QLabel[clase="seccion"] {{ font-size: 12pt; font-weight: 600; }}
        QLabel[clase="fuerte"] {{ font-weight: 600; }}
        QLabel[clase="tenue"] {{ color: {tenue}; }}
        QLabel[clase="marca"] {{ font-size: 12pt; font-weight: 600; }}
        QLabel[clase="tecla"] {{ font-family: "JetBrains Mono", monospace; font-size: 9pt; color: {texto};
            background: {realce}; border: 1px solid {borde}; border-radius: 6px; padding: 3px 8px; }}
        QLabel[clase="orden"] {{ font-family: "JetBrains Mono", monospace; font-size: 9.5pt;
            background: {base}; border: 1px solid {borde}; border-radius: 8px; padding: 8px 12px; }}
        QLabel#aviso {{ background: {acento_suave}; border-top: 1px solid {borde}; padding: 9px 28px; }}
        QPushButton {{ padding: 7px 16px; border-radius: 9px; border: 1px solid {borde};
            background: {realce}; color: {texto}; }}
        QPushButton:hover {{ border-color: {acento}; }}
        QPushButton:pressed {{ background: {borde}; }}
        QPushButton:disabled {{ color: {tenue}; border-color: {borde}; }}
        QPushButton:focus {{ border-color: {acento}; }}
        QPushButton[clase="primario"] {{ background: {acento}; color: {sobre_acento}; border: 1px solid {acento};
            font-weight: 600; }}
        QPushButton[clase="primario"]:hover {{ background: {acento_vivo}; }}
        QPushButton[clase="nav"] {{ text-align: left; padding: 9px 12px; border: none; border-radius: 10px;
            background: transparent; font-size: 10.5pt; }}
        QPushButton[clase="nav"]:hover {{ background: {realce}; }}
        QPushButton[clase="nav"]:checked {{ background: {acento_suave}; font-weight: 600; }}
        QPushButton[clase="enlace"] {{ text-align: left; padding: 9px 12px; background: {tarjeta}; }}
        QFrame[clase="tarjeta"] {{ background: {tarjeta}; border: 1px solid {borde}; border-radius: 14px; }}
        QFrame[clase="linea"] {{ background: {borde}; border: none; }}
        QFrame[clase="destacada"] {{ border: none; border-radius: 16px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8B6CFF, stop:0.55 #4F8BFF, stop:1 #22B8C5); }}
        QFrame[clase="destacada"] QLabel {{ color: #FFFFFF; }}
        QFrame[clase="destacada"] QPushButton {{ background: #FFFFFF; color: #1B2333; border: none; font-weight: 600; }}
        QFrame[clase="mosaico"] {{ background: {tarjeta}; border: 1px solid {borde}; border-radius: 12px; }}
        QFrame[clase="mosaico"]:hover {{ border-color: {acento}; }}
        QFrame[clase="mosaico"]:focus {{ border-color: {acento}; }}
        QFrame[clase="mosaico"][marcado="true"] {{ background: {acento_suave}; border: 2px solid {acento}; }}
        QScrollArea {{ background: transparent; border: none; }}
        QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QScrollArea > QWidget > QWidget > QWidget {{ background: transparent; }}
        QScrollBar:vertical {{ background: transparent; border: none; width: 14px; margin: 6px 3px 6px 3px; }}
        QScrollBar:horizontal {{ background: transparent; border: none; height: 14px; margin: 3px 6px 3px 6px; }}
        QScrollBar::handle {{ background: {borde}; border-radius: 4px; }}
        QScrollBar::handle:vertical {{ min-height: 40px; }}
        QScrollBar::handle:horizontal {{ min-width: 40px; }}
        QScrollBar::handle:hover, QScrollBar::handle:pressed {{ background: {tenue}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
        QProgressBar {{ border: none; border-radius: 4px; background: {borde}; min-height: 8px; max-height: 8px; }}
        QProgressBar::chunk {{ border-radius: 4px; background: {acento}; }}
        QPlainTextEdit {{ background: {base}; color: {texto}; border: 1px solid {borde}; border-radius: 10px;
            font-family: "JetBrains Mono", monospace; font-size: 9pt; padding: 6px; }}
        """.format(**c)


# ── Dibujo ───────────────────────────────────────────────────────────────────

def escala() -> float:
    aplicacion = QApplication.instance()
    return aplicacion.devicePixelRatio() if aplicacion else 1.0


def lienzo(ancho: int, alto: int) -> QPixmap:
    factor = escala()
    imagen = QPixmap(round(ancho * factor), round(alto * factor))
    imagen.setDevicePixelRatio(factor)
    imagen.fill(Qt.GlobalColor.transparent)
    return imagen


def recortar(origen: QPixmap, ancho: int, alto: int, radio: float = 8) -> QPixmap:
    """Ajusta una imagen al tamaño pedido, la recorta y redondea sus esquinas."""
    destino = lienzo(ancho, alto)
    pintor = QPainter(destino)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    camino = QPainterPath()
    camino.addRoundedRect(QRectF(0, 0, ancho, alto), radio, radio)
    pintor.setClipPath(camino)
    if origen.isNull():
        pintor.fillRect(QRectF(0, 0, ancho, alto), QColor("#1B2440"))
    else:
        proporcion = max(ancho / origen.width(), alto / origen.height())
        w, h = origen.width() * proporcion, origen.height() * proporcion
        pintor.drawPixmap(QRectF((ancho - w) / 2, (alto - h) / 2, w, h), origen, QRectF(origen.rect()))
    pintor.end()
    return destino


def logotipo(lado: int) -> QPixmap:
    icono = QIcon(LOGO) if Path(LOGO).is_file() else QIcon.fromTheme("unaios-logo")
    imagen = icono.pixmap(QSize(lado, lado))
    if imagen.isNull():
        imagen = lienzo(lado, lado)
        pintor = QPainter(imagen)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        degradado = QLinearGradient(0, 0, lado, lado)
        degradado.setColorAt(0, QColor("#8B6CFF"))
        degradado.setColorAt(1, QColor("#22D3C5"))
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(degradado)
        pintor.drawRoundedRect(QRectF(0, 0, lado, lado), lado * 0.25, lado * 0.25)
        pintor.end()
    return imagen


def inicial(texto: str, color: str, lado: int = 40) -> QPixmap:
    """Icono de reserva: la inicial de la aplicación sobre su color."""
    imagen = lienzo(lado, lado)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(Qt.PenStyle.NoPen)
    pintor.setBrush(QColor(color))
    pintor.drawRoundedRect(QRectF(0, 0, lado, lado), lado * 0.28, lado * 0.28)
    fuente = QFont(pintor.font())
    fuente.setPixelSize(round(lado * 0.48))
    fuente.setWeight(QFont.Weight.DemiBold)
    pintor.setFont(fuente)
    pintor.setPen(QColor("#FFFFFF"))
    pintor.drawText(QRectF(0, 0, lado, lado), Qt.AlignmentFlag.AlignCenter, texto[:1].upper())
    pintor.end()
    return imagen


def icono_de_enlace(nombres: str) -> QIcon:
    """Primer icono disponible en el tema de entre varios nombres separados por comas."""
    for nombre in nombres.split(","):
        if nombre and QIcon.hasThemeIcon(nombre):
            return QIcon.fromTheme(nombre)
    return QIcon.fromTheme(nombres.split(",")[0])


def icono_de_tema(nombres: str, lado: int, reserva: str = "", color: str = "#5B8CFF") -> QPixmap:
    """Icono del tema de iconos; si el tema no lo tiene, una inicial de color.

    «nombres» admite varias alternativas separadas por comas.
    """
    for nombre in nombres.split(","):
        if nombre and QIcon.hasThemeIcon(nombre):
            imagen = QIcon.fromTheme(nombre).pixmap(QSize(lado, lado))
            if not imagen.isNull():
                return imagen
    return inicial(reserva, color, lado) if reserva else QPixmap()


def esquema_disposicion(identificador: str, colores: Colores, ancho: int = 176, alto: int = 104) -> QPixmap:
    """Miniatura dibujada de cómo queda el escritorio con cada disposición."""
    imagen = lienzo(ancho, alto)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(Qt.PenStyle.NoPen)

    camino = QPainterPath()
    camino.addRoundedRect(QRectF(0, 0, ancho, alto), 8, 8)
    pintor.setClipPath(camino)
    fondo = QLinearGradient(0, 0, ancho, alto)
    if colores.oscuro:
        fondo.setColorAt(0, QColor("#2A2F6B"))
        fondo.setColorAt(1, QColor("#0D1B33"))
        barra, pieza = QColor(15, 21, 40, 235), QColor(230, 234, 245, 150)
    else:
        fondo.setColorAt(0, QColor("#C9D6FF"))
        fondo.setColorAt(1, QColor("#E6F4F3"))
        barra, pieza = QColor(255, 255, 255, 235), QColor(27, 35, 51, 130)
    pintor.fillRect(QRectF(0, 0, ancho, alto), fondo)
    acento = colores.acento

    def caja(x, y, w, h, radio, color):
        pintor.setBrush(color)
        pintor.drawRoundedRect(QRectF(x, y, w, h), radio, radio)

    def fila_de_iconos(x, y, cantidad, lado=7, hueco=4, primero=True):
        for indice in range(cantidad):
            caja(x + indice * (lado + hueco), y, lado, lado, 2, acento if (primero and indice == 0) else pieza)

    def bandeja(x, y):
        for indice in range(3):
            caja(x + indice * 6, y + 2, 3, 3, 1.5, pieza)

    if identificador == "unaios":
        caja(10, alto - 22, ancho - 20, 15, 6, barra)
        fila_de_iconos(ancho / 2 - 31, alto - 18, 6)
        bandeja(ancho - 34, alto - 18)
    elif identificador == "windows11":
        caja(0, alto - 16, ancho, 16, 0, barra)
        fila_de_iconos(ancho / 2 - 31, alto - 12, 6)
        bandeja(ancho - 24, alto - 12)
    elif identificador == "windows":
        caja(0, alto - 16, ancho, 16, 0, barra)
        caja(5, alto - 12, 8, 8, 2, acento)
        for indice in range(3):
            caja(19 + indice * 30, alto - 12, 26, 8, 2, pieza)
        bandeja(ancho - 24, alto - 12)
    elif identificador == "macos":
        caja(0, 0, ancho, 10, 0, barra)
        caja(5, 3, 5, 5, 1.5, acento)
        for indice in range(4):
            caja(15 + indice * 14, 4, 10, 3, 1.5, pieza)
        bandeja(ancho - 24, 2)
        caja(ancho / 2 - 44, alto - 22, 88, 16, 7, barra)
        fila_de_iconos(ancho / 2 - 37, alto - 18, 7, primero=False)
    elif identificador == "ubuntu":
        caja(0, 0, ancho, 10, 0, barra)
        caja(ancho / 2 - 10, 4, 20, 3, 1.5, pieza)
        bandeja(ancho - 24, 2)
        caja(0, 10, 18, alto - 10, 0, barra)
        for indice in range(5):
            caja(5, 16 + indice * 12, 8, 8, 2, pieza)
        caja(5, alto - 13, 8, 8, 2, acento)
    else:  # mínimo
        caja(ancho / 2 - 34, alto - 20, 68, 14, 7, QColor(barra.red(), barra.green(), barra.blue(), 150))
        fila_de_iconos(ancho / 2 - 27, alto - 17, 5)
    pintor.end()
    return imagen


# ── Piezas de la interfaz ────────────────────────────────────────────────────

def etiqueta(texto: str, clase: str = "", ajustar: bool = False) -> QLabel:
    pieza = QLabel(texto)
    if clase:
        pieza.setProperty("clase", clase)
    pieza.setWordWrap(ajustar)
    return pieza


def boton(texto: str, accion=None, primario: bool = False, icono: str = "") -> QPushButton:
    pieza = QPushButton(texto)
    pieza.setCursor(Qt.CursorShape.PointingHandCursor)
    if primario:
        pieza.setProperty("clase", "primario")
    if icono:
        pieza.setIcon(icono_de_enlace(icono))
    if accion:
        pieza.clicked.connect(lambda _pulsado=False: accion())
    return pieza


class RejillaFluida(QLayout):
    """Rejilla de columnas iguales que pasa a menos columnas cuando no caben.

    Con la ventana estrecha (acoplada a media pantalla, portátiles pequeños)
    tres piezas por fila no caben: en vez de cortarse por la derecha, bajan a
    dos columnas o a una. «ancho_minimo» es lo que necesita cada pieza cuando
    ella misma no lo dice (los mosaicos se dejan encoger).
    """

    def __init__(self, columnas: int = 3, espacio: int = 10, ancho_minimo: int = 0,
                 espacio_vertical: int | None = None):
        super().__init__()
        self._columnas = max(1, columnas)
        self._ancho_minimo = ancho_minimo
        self._espacio_h = espacio
        self._espacio_v = espacio if espacio_vertical is None else espacio_vertical
        self._piezas: list = []
        self.setContentsMargins(0, 0, 0, 0)

    # — lo que pide QLayout —
    def addItem(self, pieza) -> None:
        self._piezas.append(pieza)
        self.invalidate()

    def count(self) -> int:
        return len(self._piezas)

    def itemAt(self, indice: int):
        return self._piezas[indice] if 0 <= indice < len(self._piezas) else None

    def takeAt(self, indice: int):
        return self._piezas.pop(indice) if 0 <= indice < len(self._piezas) else None

    def expandingDirections(self):
        return Qt.Orientation.Horizontal

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, ancho: int) -> int:
        return self._repartir(QRect(0, 0, ancho, 0), colocar=False)

    def setGeometry(self, rectangulo: QRect) -> None:
        super().setGeometry(rectangulo)
        self._repartir(rectangulo, colocar=True)

    def sizeHint(self) -> QSize:
        margenes = self.contentsMargins()
        preferido = max([self._ancho_de_pieza()] + [pieza.sizeHint().width() for pieza in self._visibles()])
        ancho = (self._columnas * preferido + (self._columnas - 1) * self._espacio_h
                 + margenes.left() + margenes.right())
        return QSize(ancho, self.heightForWidth(ancho))

    def minimumSize(self) -> QSize:
        margenes = self.contentsMargins()
        alto = max([0] + [pieza.minimumSize().height() for pieza in self._visibles()])
        return QSize(self._ancho_de_pieza() + margenes.left() + margenes.right(),
                     alto + margenes.top() + margenes.bottom())

    # — reparto —
    def _visibles(self) -> list:
        return [pieza for pieza in self._piezas if not pieza.isEmpty()]

    def _ancho_de_pieza(self) -> int:
        return max([self._ancho_minimo] + [pieza.minimumSize().width() for pieza in self._visibles()])

    def columnas_para(self, ancho: int) -> int:
        """Cuántas columnas caben en ese ancho (sin contar los márgenes)."""
        pieza = max(1, self._ancho_de_pieza())
        return max(1, min(self._columnas, (ancho + self._espacio_h) // (pieza + self._espacio_h)))

    def _repartir(self, rectangulo: QRect, colocar: bool) -> int:
        """Coloca las piezas (o solo mide) y devuelve el alto que ocupan."""
        margenes = self.contentsMargins()
        piezas = self._visibles()
        if not piezas:
            return margenes.top() + margenes.bottom()
        ancho = max(1, rectangulo.width() - margenes.left() - margenes.right())
        columnas = self.columnas_para(ancho)
        paso = (ancho + self._espacio_h) / columnas
        x0 = rectangulo.x() + margenes.left()
        y = rectangulo.y() + margenes.top()
        for inicio in range(0, len(piezas), columnas):
            celdas = []
            alto = 0
            for columna, pieza in enumerate(piezas[inicio:inicio + columnas]):
                x = round(columna * paso)
                w = max(1, round((columna + 1) * paso) - self._espacio_h - x)
                celdas.append((pieza, x, w))
                propio = pieza.heightForWidth(w) if pieza.hasHeightForWidth() else pieza.sizeHint().height()
                alto = max(alto, propio, pieza.minimumSize().height())
            if colocar:
                for pieza, x, w in celdas:
                    pieza.setGeometry(QRect(x0 + x, y, w, alto))
            y += alto + self._espacio_v
        return y - self._espacio_v - rectangulo.y() + margenes.bottom()


class Tarjeta(QFrame):
    """Panel redondeado que agrupa ajustes relacionados."""

    def __init__(self, titulo: str = "", descripcion: str = "", clase: str = "tarjeta"):
        super().__init__()
        self.setProperty("clase", clase)
        self.caja = QVBoxLayout(self)
        self.caja.setContentsMargins(20, 18, 20, 18)
        self.caja.setSpacing(12)
        if titulo:
            self.caja.addWidget(etiqueta(titulo, "seccion"))
        if descripcion:
            self.caja.addWidget(etiqueta(descripcion, "tenue", ajustar=True))

    def anadir(self, pieza) -> None:
        if isinstance(pieza, QWidget):
            self.caja.addWidget(pieza)
        else:
            self.caja.addLayout(pieza)


class Mosaico(QFrame):
    """Opción que se elige pulsándola: imagen, título y una línea de texto."""

    pulsado = pyqtSignal()

    def __init__(self, titulo: str = "", descripcion: str = "", imagen: QPixmap | None = None,
                 horizontal: bool = False):
        super().__init__()
        self.setProperty("clase", "mosaico")
        self.setProperty("marcado", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(titulo)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(150)
        self.imagen = QLabel()
        self.imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if imagen is not None:
            self.imagen.setPixmap(imagen)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        self.titulo = etiqueta(titulo, "fuerte")
        textos.addWidget(self.titulo)
        self.descripcion = etiqueta(descripcion, "tenue", ajustar=True)
        self.descripcion.setVisible(bool(descripcion))
        textos.addWidget(self.descripcion)
        if horizontal:
            caja = QHBoxLayout(self)
            caja.setContentsMargins(14, 12, 14, 12)
            caja.setSpacing(12)
            caja.addWidget(self.imagen)
            caja.addLayout(textos, 1)
        else:
            caja = QVBoxLayout(self)
            caja.setContentsMargins(10, 10, 10, 12)
            caja.setSpacing(8)
            caja.addWidget(self.imagen)
            caja.addLayout(textos)
            caja.addStretch(1)

    def marcar(self, valor: bool) -> None:
        if bool(self.property("marcado")) == bool(valor):
            return
        self.setProperty("marcado", bool(valor))
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mouseReleaseEvent(self, evento) -> None:
        if evento.button() == Qt.MouseButton.LeftButton and self.rect().contains(evento.position().toPoint()):
            self.pulsado.emit()
        super().mouseReleaseEvent(evento)

    def keyPressEvent(self, evento) -> None:
        if evento.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.pulsado.emit()
        else:
            super().keyPressEvent(evento)


class Interruptor(QAbstractButton):
    """Interruptor de encendido y apagado."""

    def __init__(self, nombre: str = ""):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(46, 26)
        self.setAccessibleName(nombre)

    def sizeHint(self) -> QSize:
        return QSize(46, 26)

    def paintEvent(self, _evento) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        paleta = self.palette()
        rol = QPalette.ColorRole
        apagado = mezcla(paleta.color(rol.Window), paleta.color(rol.WindowText), 0.28)
        pintor.setOpacity(1.0 if self.isEnabled() else 0.45)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(paleta.color(rol.Highlight) if self.isChecked() else apagado)
        pintor.drawRoundedRect(QRectF(0, 0, 46, 26), 13, 13)
        pintor.setBrush(QColor("#FFFFFF"))
        pintor.drawEllipse(QPointF(33 if self.isChecked() else 13, 13), 9.5, 9.5)
        if self.hasFocus():
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(paleta.color(rol.WindowText))
            pintor.setOpacity(0.5)
            pintor.drawRoundedRect(QRectF(0.5, 0.5, 45, 25), 12.5, 12.5)
        pintor.end()


class Punto(QLabel):
    """Indicador de estado: un punto de color seguido de un texto."""

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setWordWrap(True)

    def fijar(self, estado: bool | None, texto: str, colores: Colores) -> None:
        if estado is None:
            color, simbolo = colores.tenue.name(), "○"
        elif estado:
            color, simbolo = colores.positivo.name(), "●"
        else:
            color, simbolo = colores.aviso.name(), "●"
        self.setText('<span style="color:%s">%s</span>&nbsp;&nbsp;%s' % (color, simbolo, texto))


def fila_de_ajuste(titulo: str, descripcion: str, control: QWidget) -> QHBoxLayout:
    fila = QHBoxLayout()
    fila.setSpacing(16)
    textos = QVBoxLayout()
    textos.setSpacing(2)
    textos.addWidget(etiqueta(titulo, "fuerte"))
    if descripcion:
        textos.addWidget(etiqueta(descripcion, "tenue", ajustar=True))
    fila.addLayout(textos, 1)
    fila.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
    return fila


def separador() -> QFrame:
    linea = QFrame()
    linea.setProperty("clase", "linea")
    linea.setFixedHeight(1)
    return linea


class DialogoTarea(QDialog):
    """Ejecuta una tarea larga (actualizar, limpiar…) mostrando lo que hace."""

    def __init__(self, padre: QWidget, titulo: str, orden: list[str]):
        super().__init__(padre)
        self.setWindowTitle(titulo)
        self.resize(720, 460)
        self.codigo: int | None = None
        caja = QVBoxLayout(self)
        caja.setContentsMargins(20, 18, 20, 18)
        caja.setSpacing(12)
        self.cabecera = etiqueta(titulo, "seccion")
        caja.addWidget(self.cabecera)
        self.salida = QPlainTextEdit()
        self.salida.setReadOnly(True)
        self.salida.setMaximumBlockCount(4000)
        caja.addWidget(self.salida, 1)
        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        self.barra.setTextVisible(False)
        caja.addWidget(self.barra)
        pie = QHBoxLayout()
        self.estado = etiqueta(_("En marcha… no apagues el equipo."), "tenue")
        pie.addWidget(self.estado, 1)
        self.cerrar = boton(_("Cerrar"), self.accept, primario=True)
        self.cerrar.setEnabled(False)
        pie.addWidget(self.cerrar)
        caja.addLayout(pie)

        self.proceso = QProcess(self)
        self.proceso.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proceso.readyReadStandardOutput.connect(self._leer)
        self.proceso.finished.connect(lambda codigo, _estado: self._terminar(codigo))
        self.proceso.errorOccurred.connect(self._fallo)
        self.proceso.start(orden[0], orden[1:])

    def _leer(self) -> None:
        texto = bytes(self.proceso.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.salida.moveCursor(self.salida.textCursor().MoveOperation.End)
        self.salida.insertPlainText(texto.replace("\r\n", "\n").replace("\r", "\n"))
        barra = self.salida.verticalScrollBar()
        barra.setValue(barra.maximum())

    def _fallo(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._terminar(127)

    def _terminar(self, codigo: int) -> None:
        if self.codigo is not None:
            return
        self.codigo = codigo
        self._leer()
        self.barra.setRange(0, 1)
        self.barra.setValue(1)
        if codigo == 0:
            self.estado.setText(_("Terminado correctamente."))
        elif codigo in (126, 127):
            self.estado.setText(_("No se ha concedido el permiso de administrador: no se ha cambiado nada."))
        else:
            self.estado.setText(_("Ha terminado con errores (código %d). Revisa los mensajes.") % codigo)
        self.cerrar.setEnabled(True)
        self.cerrar.setFocus()

    def reject(self) -> None:
        if self.codigo is None:
            return  # no se cierra a medias: interrumpir una actualización es peligroso
        super().reject()


# ── Páginas ──────────────────────────────────────────────────────────────────

class Pagina(QScrollArea):
    """Base de las páginas: título, subtítulo y contenido desplazable."""

    icono = ""
    nombre = ""

    def __init__(self, centro: "Centro", titulo: str, subtitulo: str = ""):
        super().__init__()
        self.centro = centro
        self.preparada = False
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        interior = QWidget()
        interior.setMaximumWidth(1080)
        self.caja = QVBoxLayout(interior)
        self.caja.setContentsMargins(32, 28, 32, 28)
        self.caja.setSpacing(16)
        self.titulo = etiqueta(titulo, "titulo")
        self.caja.addWidget(self.titulo)
        if subtitulo:
            self.subtitulo = etiqueta(subtitulo, "tenue", ajustar=True)
            self.caja.addWidget(self.subtitulo)
            self.caja.addSpacing(4)
        marco = QWidget()
        centrado = QHBoxLayout(marco)
        centrado.setContentsMargins(0, 0, 0, 0)
        centrado.setSpacing(0)
        centrado.addStretch(1)
        centrado.addWidget(interior, 1000)
        centrado.addStretch(1)
        self.setWidget(marco)

    @property
    def colores(self) -> Colores:
        return self.centro.colores

    def anadir(self, pieza) -> None:
        if isinstance(pieza, QWidget):
            self.caja.addWidget(pieza)
        else:
            self.caja.addLayout(pieza)

    def terminar(self) -> None:
        self.caja.addStretch(1)

    def al_mostrar(self) -> None:
        """Se llama cada vez que la página pasa a verse."""
        self.refrescar()

    def refrescar(self) -> None:
        pass

    def al_cambiar_colores(self) -> None:
        pass

    def rejilla_de_enlaces(self, enlaces: list[tuple[str, str, object]], columnas: int = 3) -> RejillaFluida:
        """Botones que abren un módulo de Preferencias del sistema o un programa."""
        rejilla = RejillaFluida(columnas, 10)
        for texto, icono, destino in enlaces:
            pieza = QPushButton("  " + texto)
            pieza.setProperty("clase", "enlace")
            pieza.setCursor(Qt.CursorShape.PointingHandCursor)
            pieza.setIcon(icono_de_enlace(icono))
            pieza.setIconSize(QSize(20, 20))
            pieza.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if callable(destino):
                pieza.clicked.connect(lambda _p=False, accion=destino: accion())
            elif isinstance(destino, list):
                pieza.clicked.connect(lambda _p=False, orden=destino: self.centro.abrir(orden))
            else:
                pieza.clicked.connect(lambda _p=False, modulo=destino: self.centro.abrir(sistema.orden_de_ajustes(modulo)))
            rejilla.addWidget(pieza)
        return rejilla


class PaginaInicio(Pagina):
    icono, nombre = "go-home", _("Inicio")

    def __init__(self, centro: "Centro"):
        usuario = sistema.nombre_de_usuario()
        saludo = (_("Hola, %s") % usuario) if usuario and usuario.lower() not in ("live", "unaios") else _("Te damos la bienvenida")
        super().__init__(centro, saludo, _("Esto es %s. Todo lo importante está a un clic.") % sistema.nombre_del_sistema())

        if sistema.es_sesion_en_vivo():
            destacada = Tarjeta(clase="destacada")
            destacada.caja.setContentsMargins(24, 22, 24, 22)
            fila = QHBoxLayout()
            fila.setSpacing(18)
            textos = QVBoxLayout()
            textos.setSpacing(4)
            textos.addWidget(etiqueta(_("Estás probando UnaiOS sin tocar tu disco"), "seccion"))
            textos.addWidget(etiqueta(_("Explóralo con calma. Cuando quieras quedártelo, instálalo: tarda unos minutos "
                                        "y puede convivir con Windows."), ajustar=True))
            fila.addLayout(textos, 1)
            fila.addWidget(boton(_("Instalar UnaiOS"), lambda: centro.abrir(["unaios-instalar"])), 0,
                           Qt.AlignmentFlag.AlignVCenter)
            destacada.anadir(fila)
            self.anadir(destacada)

        # Estado de un vistazo
        self.puntos: dict[str, Punto] = {}
        estado = Tarjeta(_("De un vistazo"))
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(24)
        rejilla.setVerticalSpacing(8)
        for indice, clave in enumerate(("cortafuegos", "actualizaciones", "disco", "memoria")):
            self.puntos[clave] = Punto()
            rejilla.addWidget(self.puntos[clave], indice // 2, indice % 2)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        estado.anadir(rejilla)
        self.anadir(estado)

        self.anadir(etiqueta(_("Empieza por aquí"), "seccion"))
        accesos = QGridLayout()
        accesos.setSpacing(12)
        opciones = [
            (_("Dale tu estilo"), _("Tema claro u oscuro, colores, fondo y disposición del escritorio"),
             "preferences-desktop-theme,preferences-desktop-color", "#8B6CFF", lambda: centro.ir_a(PaginaApariencia)),
            (_("Instala tus aplicaciones"), _("Miles de aplicaciones gratuitas en la tienda"),
             "plasmadiscover,system-software-install", "#22B8C5", lambda: centro.ir_a(PaginaAplicaciones)),
            (_("Usa programas de Windows"), _("Abre tus .exe con un doble clic"),
             "unaios-windows,wine", "#4F8BFF", lambda: centro.ir_a(PaginaWindows)),
            (_("Actualiza el sistema"), _("Ponlo al día con un solo botón"),
             "system-software-update,update-none", "#3DDC97", centro.actualizar),
            (_("Acelera y ahorra"), _("Modo de energía, memoria y tiempo de arranque"),
             "speedometer,preferences-system-performance,utilities-system-monitor", "#FFB454", lambda: centro.ir_a(PaginaRendimiento)),
            (_("Todas las preferencias"), _("Pantallas, sonido, red, teclado y mucho más"),
             "preferences-system,systemsettings", "#8C94AB", lambda: centro.abrir(sistema.orden_de_ajustes())),
        ]
        for indice, (titulo, descripcion, icono, color, accion) in enumerate(opciones):
            mosaico = Mosaico(titulo, descripcion, icono_de_tema(icono, 36, titulo, color), horizontal=True)
            mosaico.pulsado.connect(accion)
            accesos.addWidget(mosaico, indice // 2, indice % 2)
        accesos.setColumnStretch(0, 1)
        accesos.setColumnStretch(1, 1)
        self.anadir(accesos)
        self.terminar()

    def refrescar(self) -> None:
        c = self.colores
        cortafuegos = sistema.cortafuegos_activo()
        self.puntos["cortafuegos"].fijar(cortafuegos, _("Cortafuegos activo") if cortafuegos else
                                         _("Cortafuegos desactivado"), c)
        automaticas = sistema.actualizaciones_automaticas()
        self.puntos["actualizaciones"].fijar(automaticas, _("Actualizaciones de seguridad automáticas") if automaticas
                                             else _("Actualizaciones automáticas desactivadas"), c)
        total, libre = sistema.disco_raiz()
        self.puntos["disco"].fijar(libre > total * 0.1 if total else None,
                                   _("Disco: %s libres de %s") % (sistema.tamano_legible(libre), sistema.tamano_legible(total)), c)
        memoria = sistema.memoria()
        self.puntos["memoria"].fijar(memoria["disponible"] > memoria["total"] * 0.1 if memoria["total"] else None,
                                     _("Memoria: %s libres de %s") % (sistema.tamano_legible(memoria["disponible"]),
                                                                      sistema.tamano_legible(memoria["total"])), c)


class PaginaApariencia(Pagina):
    icono, nombre = "preferences-desktop-theme", _("Apariencia")

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Apariencia"), _("Haz tuyo el escritorio. Cada cambio se aplica al momento."))

        # Tema
        tema = Tarjeta(_("Tema"))
        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.temas: dict[str, Mosaico] = {}
        for clave, titulo, descripcion in (("oscuro", _("Oscuro"), _("Descansa la vista y luce en pantallas OLED")),
                                           ("claro", _("Claro"), _("Luminoso y nítido para trabajar de día"))):
            vista = QPixmap(str(Path(TEMAS_GLOBALES) / sistema.TEMAS[clave] / "contents/previews/preview.png"))
            mosaico = Mosaico(titulo, descripcion, recortar(vista, 256, 144))
            mosaico.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
            mosaico.setFixedWidth(280)
            mosaico.pulsado.connect(lambda nombre=clave: centro.ejecutar_unai(["tema", nombre], _("Tema aplicado")))
            self.temas[clave] = mosaico
            fila.addWidget(mosaico)
        fila.addStretch(1)
        tema.anadir(fila)
        self.anadir(tema)

        # Color de acento
        acento = Tarjeta(_("Color de acento"), _("El color de los botones, los enlaces y lo que seleccionas."))
        colores_fila = QHBoxLayout()
        colores_fila.setSpacing(10)
        self.acentos: dict[str, QPushButton] = {}
        for nombre, color in sistema.ACENTOS.items():
            muestra = QPushButton()
            muestra.setFixedSize(34, 34)
            muestra.setCursor(Qt.CursorShape.PointingHandCursor)
            muestra.setToolTip(sistema.NOMBRES_DE_ACENTO.get(nombre, nombre))
            muestra.setAccessibleName(sistema.NOMBRES_DE_ACENTO.get(nombre, nombre))
            muestra.clicked.connect(lambda _p=False, valor=color: centro.ejecutar_unai(["acento", valor], _("Color de acento aplicado")))
            self.acentos[color] = muestra
            colores_fila.addWidget(muestra)
        colores_fila.addStretch(1)
        colores_fila.addWidget(boton(_("Más colores…"), lambda: centro.abrir(sistema.orden_de_ajustes("kcm_colors"))))
        acento.anadir(colores_fila)
        self.anadir(acento)

        # Disposición
        disposicion = Tarjeta(_("Disposición del escritorio"),
                              _("¿Vienes de Windows, de macOS o de otro Linux? Coloca las barras como te resulte familiar. "
                                "Al cambiarla se sustituyen los paneles actuales."))
        rejilla = RejillaFluida(3, 12, ancho_minimo=196)
        self.disposiciones: dict[str, Mosaico] = {}
        for identificador, nombre, descripcion, _plantilla in sistema.DISPOSICIONES:
            mosaico = Mosaico(nombre, descripcion, esquema_disposicion(identificador, self.colores))
            mosaico.pulsado.connect(lambda clave=identificador: self.cambiar_disposicion(clave))
            self.disposiciones[identificador] = mosaico
            rejilla.addWidget(mosaico)
        disposicion.anadir(rejilla)
        self.anadir(disposicion)

        # Fondo
        fondo = Tarjeta(_("Fondo de pantalla"))
        fondos_rejilla = RejillaFluida(4, 12, ancho_minimo=172)
        propios = [f for f in sistema.fondos() if f["propio"]] or sistema.fondos()[:4]
        for datos in propios[:8]:
            mosaico = Mosaico(datos["nombre"], "", recortar(QPixmap(datos["miniatura"]), 152, 86))
            mosaico.pulsado.connect(lambda ruta=datos["ruta"]: centro.ejecutar_unai(["fondo", ruta], _("Fondo de pantalla cambiado")))
            fondos_rejilla.addWidget(mosaico)
        fondo.anadir(fondos_rejilla)
        botones = QHBoxLayout()
        botones.addWidget(boton(_("Elegir una imagen…"), self.elegir_imagen))
        botones.addWidget(boton(_("Más fondos y presentaciones…"), lambda: centro.abrir(sistema.orden_de_ajustes("kcm_wallpaper"))))
        botones.addStretch(1)
        fondo.anadir(botones)
        self.anadir(fondo)

        # Todo lo demás
        avanzada = Tarjeta(_("Personalización completa"), _("Cada detalle del escritorio se puede cambiar."))
        avanzada.anadir(self.rejilla_de_enlaces([
            (_("Temas globales"), "preferences-desktop-theme-global", "kcm_lookandfeel"),
            (_("Iconos"), "preferences-desktop-icons", "kcm_icons"),
            (_("Cursores"), "preferences-desktop-cursors", "kcm_cursortheme"),
            (_("Tipografías"), "preferences-desktop-font", "kcm_fonts"),
            (_("Estilo de las aplicaciones"), "preferences-desktop-theme-applications", "kcm_style"),
            (_("Estilo de Plasma"), "preferences-desktop-plasma-theme", "kcm_desktoptheme"),
            (_("Bordes de las ventanas"), "preferences-desktop-theme-windowdecorations", "kcm_kwindecoration"),
            (_("Efectos y animaciones"), "preferences-desktop-effects", "kcm_kwin_effects"),
            (_("Pantalla de carga"), "preferences-system-splash,preferences-splash", "kcm_splashscreen"),
            (_("Pantalla de acceso"), "preferences-system-login", "kcm_sddm"),
            (_("Animación de arranque"), "preferences-system-splash", "kcm_plymouth"),
            (_("Sonidos del sistema"), "preferences-desktop-sound", "kcm_soundtheme"),
            (_("Luz nocturna"), "preferences-desktop-display-nightcolor,redshift,weather-clear-night", "kcm_nightlight"),
            (_("Escritorios virtuales"), "preferences-desktop-virtual", "kcm_kwin_virtualdesktops"),
            (_("Atajos de teclado"), "preferences-desktop-keyboard-shortcut,preferences-desktop-keyboard-shortcuts,preferences-desktop-keyboard", "kcm_keys"),
        ]))
        self.anadir(avanzada)
        self.terminar()

    def refrescar(self) -> None:
        actual = sistema.tema_actual()
        for clave, mosaico in self.temas.items():
            mosaico.marcar(clave == actual)
        disposicion = sistema.disposicion_actual()
        for clave, mosaico in self.disposiciones.items():
            mosaico.marcar(clave == disposicion)
        self.al_cambiar_colores()

    def al_cambiar_colores(self) -> None:
        c = self.colores
        # El color elegido es el anotado en la configuración: el de la paleta
        # ya viene mezclado por Plasma con el esquema claro u oscuro.
        actual = sistema.acento_actual().upper()
        for color, muestra in self.acentos.items():
            borde = c.texto.name() if color.upper() == actual else "transparent"
            muestra.setStyleSheet("QPushButton { background: %s; border: 3px solid %s; border-radius: 17px; padding: 0; }"
                                  "QPushButton:hover { border-color: %s; }" % (color, borde, c.texto.name()))
        for identificador, mosaico in self.disposiciones.items():
            mosaico.imagen.setPixmap(esquema_disposicion(identificador, c))

    def cambiar_disposicion(self, identificador: str) -> None:
        if identificador == sistema.disposicion_actual():
            return
        nombre = next(d[1] for d in sistema.DISPOSICIONES if d[0] == identificador)
        pregunta = QMessageBox(self)
        pregunta.setWindowTitle(_("Disposición del escritorio"))
        pregunta.setIcon(QMessageBox.Icon.Question)
        pregunta.setText(_("¿Cambiar a la disposición «%s»?") % nombre)
        pregunta.setInformativeText(_("Los paneles actuales se sustituyen por los de la nueva disposición. "
                                      "Los elementos que hayas añadido a mano a los paneles se pierden."))
        aceptar = pregunta.addButton(_("Cambiar"), QMessageBox.ButtonRole.AcceptRole)
        pregunta.addButton(_("Cancelar"), QMessageBox.ButtonRole.RejectRole)
        pregunta.exec()
        if pregunta.clickedButton() is aceptar:
            self.centro.ejecutar_unai(["disposicion", identificador], _("Disposición aplicada"))

    def elegir_imagen(self) -> None:
        carpeta = str(Path.home() / "Imágenes") if (Path.home() / "Imágenes").is_dir() else str(Path.home())
        ruta, _filtro = QFileDialog.getOpenFileName(self, _("Elegir una imagen"), carpeta,
                                                    _("Imágenes") + " (*.jpg *.jpeg *.png *.webp *.avif *.jxl *.bmp)")
        if ruta:
            self.centro.ejecutar_unai(["fondo", ruta], _("Fondo de pantalla cambiado"))


class PaginaAplicaciones(Pagina):
    icono, nombre = "plasmadiscover", _("Aplicaciones")

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Aplicaciones"), _("Instala lo que necesites desde un único lugar, sin buscar "
                                                      "instaladores por Internet."))
        tienda = Tarjeta()
        fila = QHBoxLayout()
        fila.setSpacing(16)
        icono = QLabel()
        icono.setPixmap(icono_de_tema("plasmadiscover,system-software-install", 48, _("Tienda de aplicaciones"), "#22B8C5"))
        fila.addWidget(icono)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(etiqueta(_("Tienda de aplicaciones"), "seccion"))
        textos.addWidget(etiqueta(_("Aplicaciones del sistema y de Flathub, con sus actualizaciones. "
                                    "Busca, pulsa «Instalar» y listo."), "tenue", ajustar=True))
        fila.addLayout(textos, 1)
        fila.addWidget(boton(_("Abrir la tienda"), lambda: centro.abrir(["plasma-discover"]), primario=True), 0,
                       Qt.AlignmentFlag.AlignVCenter)
        tienda.anadir(fila)
        self.anadir(tienda)

        self.anadir(etiqueta(_("Populares"), "seccion"))
        rejilla = RejillaFluida(3, 12, ancho_minimo=216)
        for nombre, categoria, identificador, color in POPULARES:
            mosaico = Mosaico(nombre, categoria, inicial(nombre, color), horizontal=True)
            mosaico.setToolTip(_("Ver «%s» en la tienda") % nombre)
            mosaico.pulsado.connect(lambda clave=identificador: centro.abrir(["plasma-discover", "appstream://" + clave]))
            rejilla.addWidget(mosaico)
        self.anadir(rejilla)

        terminal = Tarjeta(_("También desde el terminal"))
        terminal.anadir(etiqueta("unai buscar editor de vídeo\nunai instalar vlc\nunai actualizar", "orden"))
        self.anadir(terminal)

        mas = Tarjeta(_("Gestión"))
        mas.anadir(self.rejilla_de_enlaces([
            (_("Aplicaciones predeterminadas"), "preferences-desktop-default-applications", "kcm_componentchooser"),
            (_("Asociaciones de archivos"), "preferences-desktop-filetype-association", "kcm_filetypes"),
            (_("Aplicaciones al inicio"), "preferences-system-startup,session-properties,system-run", "kcm_autostart"),
        ]))
        self.anadir(mas)
        self.terminar()


class PaginaWindows(Pagina):
    icono, nombre = "unaios-windows", "Windows"

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Programas de Windows"),
                         _("UnaiOS abre programas e instaladores de Windows sin máquinas virtuales. "
                           "La mayoría funciona; unos pocos (sobre todo con protección antitrampas) no."))
        principal = Tarjeta(clase="destacada")
        principal.caja.setContentsMargins(24, 22, 24, 22)
        fila = QHBoxLayout()
        fila.setSpacing(18)
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(etiqueta(_("Abre un .exe o un .msi"), "seccion"))
        textos.addWidget(etiqueta(_("También puedes hacer doble clic sobre él en el explorador de archivos."), ajustar=True))
        self.estado = etiqueta("", ajustar=True)
        textos.addWidget(self.estado)
        fila.addLayout(textos, 1)
        fila.addWidget(boton(_("Abrir un programa…"), self.elegir_programa), 0, Qt.AlignmentFlag.AlignVCenter)
        principal.anadir(fila)
        self.anadir(principal)

        herramientas = Tarjeta(_("Compatibilidad"))
        herramientas.anadir(self.rejilla_de_enlaces([
            (_("Ajustes de compatibilidad"), "configure", ["unai", "windows", "configurar"]),
            (_("Componentes (.NET, Visual C++…)"), "package-x-generic", ["unai", "windows", "componentes"]),
            (_("Abrir la unidad C:"), "drive-harddisk", self.abrir_unidad),
            (_("Juegos de Windows con Steam"), "applications-games", ["plasma-discover", "appstream://com.valvesoftware.Steam"]),
            (_("Más compatibilidad con Bottles"), "applications-other", ["plasma-discover", "appstream://com.usebottles.bottles"]),
            (_("Escritorio al estilo Windows"), "preferences-desktop-theme", lambda: centro.ir_a(PaginaApariencia)),
        ]))
        self.anadir(herramientas)

        atajos = Tarjeta(_("Los atajos que ya conoces"), _("La tecla Windows funciona igual que siempre."))
        # Dos bloques que se ponen uno bajo el otro cuando la ventana es estrecha.
        bloques = RejillaFluida(2, 24, espacio_vertical=8)
        self._teclas: list[QLabel] = []
        self._rejillas_de_atajos: list[QGridLayout] = []
        mitad = (len(ATAJOS) + 1) // 2
        for inicio in (0, mitad):
            bloque = QWidget()
            rejilla = QGridLayout(bloque)
            rejilla.setContentsMargins(0, 0, 0, 0)
            rejilla.setHorizontalSpacing(12)
            rejilla.setVerticalSpacing(8)
            for fila_atajo, (teclas, descripcion) in enumerate(ATAJOS[inicio:inicio + mitad]):
                tecla = etiqueta(teclas, "tecla")
                self._teclas.append(tecla)
                rejilla.addWidget(tecla, fila_atajo, 0, Qt.AlignmentFlag.AlignLeft)
                rejilla.addWidget(etiqueta(descripcion), fila_atajo, 1)
            rejilla.setColumnStretch(1, 1)
            self._rejillas_de_atajos.append(rejilla)
            bloques.addWidget(bloque)
        atajos.anadir(bloques)
        self.anadir(atajos)

        archivos = Tarjeta(_("Tus discos y documentos"))
        archivos.anadir(etiqueta(_("• Los discos y memorias USB de Windows (NTFS, exFAT, FAT32) se abren directamente.\n"
                                   "• Los documentos de Word, Excel y PowerPoint se abren y guardan con LibreOffice.\n"
                                   "• Las carpetas compartidas de la red de Windows aparecen en el explorador, en «Red».\n"
                                   "• Si conservas Windows en el equipo, el menú de arranque te deja elegir sistema."),
                                 ajustar=True))
        self.anadir(archivos)
        self.terminar()

    def al_cambiar_colores(self) -> None:
        # Las teclas de los dos bloques ocupan lo mismo: así las descripciones
        # quedan alineadas también cuando un bloque va debajo del otro.
        ancho = max((tecla.sizeHint().width() for tecla in self._teclas), default=0)
        for rejilla in self._rejillas_de_atajos:
            rejilla.setColumnMinimumWidth(0, ancho)

    def refrescar(self) -> None:
        self.estado.setText(_("Comprobando…"))
        self.centro.consultar(["wine", "--version"], self._con_version)

    def _con_version(self, codigo: int, salida: str) -> None:
        if codigo != 0 or not salida:
            self.estado.setText(_("Wine no está instalado."))
            return
        version = salida.splitlines()[-1].replace("wine-", "Wine ").strip()
        preparado = _("carpeta de Windows lista") if sistema.wine_preparado() else _("se prepara solo la primera vez")
        self.estado.setText("%s · %s" % (version, preparado))

    def elegir_programa(self) -> None:
        descargas = Path.home() / "Descargas"
        ruta, _filtro = QFileDialog.getOpenFileName(self, _("Abrir un programa de Windows"),
                                                    str(descargas if descargas.is_dir() else Path.home()),
                                                    _("Programas de Windows") + " (*.exe *.msi *.bat *.cmd *.lnk *.EXE *.MSI)")
        if ruta:
            self.centro.abrir(["unaios-winrun", ruta])

    def abrir_unidad(self) -> None:
        if sistema.wine_preparado():
            self.centro.abrir(["xdg-open", str(sistema.carpeta_wine() / "drive_c")])
        else:
            self.centro.avisar(_("La unidad C: se crea al abrir el primer programa de Windows."))


class PaginaRendimiento(Pagina):
    icono, nombre = "speedometer", _("Rendimiento")

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Rendimiento"), _("UnaiOS viene afinado de serie: memoria comprimida, arranque en "
                                                     "paralelo y servicios bajo demanda. Aquí decides el resto."))
        energia = Tarjeta(_("Modo de energía"))
        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.perfiles: dict[str, Mosaico] = {}
        for clave, titulo, descripcion, icono in (
                ("ahorro", _("Ahorro"), _("Más batería y menos ruido"), "battery-profile-powersave,power-profile-power-saver-symbolic"),
                ("equilibrado", _("Equilibrado"), _("Lo mejor para el día a día"), "battery-profile-balanced,power-profile-balanced-symbolic,speedometer"),
                ("rendimiento", _("Rendimiento"), _("Toda la potencia para jugar o renderizar"), "battery-profile-performance,power-profile-performance-symbolic")):
            mosaico = Mosaico(titulo, descripcion, icono_de_tema(icono, 32), horizontal=True)
            mosaico.imagen.setVisible(not mosaico.imagen.pixmap().isNull())
            mosaico.pulsado.connect(lambda nombre=clave: centro.ejecutar_unai(["energia", nombre], _("Modo de energía cambiado")))
            self.perfiles[clave] = mosaico
            fila.addWidget(mosaico, 1)
        energia.anadir(fila)
        self.sin_perfiles = etiqueta(_("Este equipo no ofrece modos de energía."), "tenue")
        self.sin_perfiles.hide()
        energia.anadir(self.sin_perfiles)
        self.anadir(energia)

        memoria = Tarjeta(_("Memoria"))
        self.memoria_texto = etiqueta("")
        self.memoria_barra = QProgressBar()
        self.memoria_barra.setTextVisible(False)
        self.zram_texto = etiqueta("", "tenue", ajustar=True)
        memoria.anadir(self.memoria_texto)
        memoria.anadir(self.memoria_barra)
        memoria.anadir(self.zram_texto)
        self.anadir(memoria)

        disco = Tarjeta(_("Disco del sistema"))
        self.disco_texto = etiqueta("")
        self.disco_barra = QProgressBar()
        self.disco_barra.setTextVisible(False)
        disco.anadir(self.disco_texto)
        disco.anadir(self.disco_barra)
        botones = QHBoxLayout()
        botones.addWidget(boton(_("Liberar espacio"), centro.limpiar, primario=True))
        botones.addWidget(boton(_("Ver qué ocupa más"), lambda: centro.abrir(["filelight"])))
        botones.addStretch(1)
        disco.anadir(botones)
        self.anadir(disco)

        arranque = Tarjeta(_("Arranque"))
        self.arranque_texto = etiqueta("", ajustar=True)
        arranque.anadir(self.arranque_texto)
        self.menu_arranque = Interruptor(_("Mostrar el menú de arranque"))
        self.menu_arranque.clicked.connect(self.cambiar_menu_arranque)
        arranque.anadir(fila_de_ajuste(_("Mostrar el menú de arranque"),
                                       _("Desactivado, el equipo arranca directamente (mantén pulsada Mayús o Esc para verlo). "
                                         "Si hay otro sistema instalado, el menú aparece siempre."), self.menu_arranque))
        botones = QHBoxLayout()
        botones.addWidget(boton(_("Qué tarda más en arrancar"), lambda: centro.abrir(
            ["konsole", "--hold", "-e", "sh", "-c", "systemd-analyze && echo && systemd-analyze blame | head -n 25"])))
        botones.addStretch(1)
        arranque.anadir(botones)
        self.anadir(arranque)

        mas = Tarjeta(_("Más ajustes"))
        mas.anadir(self.rejilla_de_enlaces([
            (_("Monitor del sistema"), "utilities-system-monitor", ["plasma-systemmonitor"]),
            (_("Aplicaciones al inicio"), "preferences-system-startup,session-properties,system-run", "kcm_autostart"),
            (_("Efectos y animaciones"), "preferences-desktop-effects", "kcm_kwin_effects"),
            (_("Energía y suspensión"), "preferences-system-power-management", "kcm_powerdevilprofilesconfig"),
            (_("Búsqueda de archivos"), "preferences-desktop-search", "kcm_baloofile"),
            (_("Servicios en segundo plano"), "preferences-system-session-services", "kcm_kded"),
        ]))
        self.anadir(mas)
        self.terminar()

    def refrescar(self) -> None:
        disponibles = sistema.perfiles_energia()
        actual = sistema.perfil_energia()
        for clave, mosaico in self.perfiles.items():
            mosaico.setVisible(bool(disponibles))
            mosaico.setEnabled(clave in disponibles)
            mosaico.marcar(clave == actual)
        self.sin_perfiles.setVisible(not disponibles)

        memoria = sistema.memoria()
        usada = memoria["total"] - memoria["disponible"]
        self.memoria_texto.setText(_("En uso: %s de %s") % (sistema.tamano_legible(usada), sistema.tamano_legible(memoria["total"])))
        self.memoria_barra.setRange(0, 1000)
        self.memoria_barra.setValue(round(1000 * usada / memoria["total"]) if memoria["total"] else 0)
        comprimida = sistema.zram()
        if comprimida and comprimida["datos"]:
            self.zram_texto.setText(_("Memoria comprimida: %s guardados ocupando solo %s. Así caben más aplicaciones abiertas "
                                      "sin usar el disco.") % (sistema.tamano_legible(comprimida["datos"]),
                                                               sistema.tamano_legible(comprimida["ocupado"])))
        elif comprimida:
            self.zram_texto.setText(_("Memoria comprimida preparada (%s): entra en acción cuando la memoria se llena.")
                                    % sistema.tamano_legible(comprimida["tamano"]))
        else:
            self.zram_texto.setText("")
        self.zram_texto.setVisible(bool(self.zram_texto.text()))

        total, libre = sistema.disco_raiz()
        self.disco_texto.setText(_("Libres: %s de %s") % (sistema.tamano_legible(libre), sistema.tamano_legible(total)))
        self.disco_barra.setRange(0, 1000)
        self.disco_barra.setValue(round(1000 * (total - libre) / total) if total else 0)

        self.menu_arranque.setChecked(Path("/etc/default/grub.d/60-unaios-usuario.cfg").is_file())
        self.menu_arranque.setEnabled(not sistema.es_sesion_en_vivo())
        self.arranque_texto.setText(_("Midiendo el último arranque…"))
        self.centro.consultar(["systemd-analyze", "time"], self._con_arranque)

    def _con_arranque(self, codigo: int, salida: str) -> None:
        tiempo = sistema.tiempo_de_arranque(salida) if codigo == 0 else ""
        if tiempo:
            self.arranque_texto.setText(_("El último arranque tardó %s (desde el encendido hasta el escritorio).") % tiempo)
        else:
            self.arranque_texto.setText(_("El tiempo de arranque estará disponible cuando termine de iniciarse el sistema."))

    def cambiar_menu_arranque(self) -> None:
        self.centro.tarea_admin(["arranque", "menu" if self.menu_arranque.isChecked() else "rapido"],
                                _("Menú de arranque actualizado"), self.refrescar)


class PaginaSeguridad(Pagina):
    icono, nombre = "security-high", _("Seguridad")

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Seguridad"), _("Protección activa desde el primer arranque, sin antivirus que "
                                                   "ralenticen el equipo."))
        proteccion = Tarjeta(_("Protección"))
        self.cortafuegos = Interruptor(_("Cortafuegos"))
        self.cortafuegos.clicked.connect(lambda: centro.tarea_admin(
            ["cortafuegos", "activar" if self.cortafuegos.isChecked() else "desactivar"],
            _("Cortafuegos actualizado"), self.refrescar))
        proteccion.anadir(fila_de_ajuste(_("Cortafuegos"), _("Bloquea las conexiones entrantes que no has pedido. "
                                                             "Navegar, jugar y descargar funcionan con normalidad."),
                                         self.cortafuegos))
        proteccion.anadir(separador())
        self.automaticas = Interruptor(_("Actualizaciones de seguridad automáticas"))
        self.automaticas.clicked.connect(lambda: centro.tarea_admin(
            ["actualizaciones-auto", "activar" if self.automaticas.isChecked() else "desactivar"],
            _("Actualizaciones automáticas actualizadas"), self.refrescar))
        proteccion.anadir(fila_de_ajuste(_("Actualizaciones de seguridad automáticas"),
                                         _("Los parches de seguridad se instalan solos, en segundo plano y sin reiniciar "
                                           "por sorpresa."), self.automaticas))
        self.anadir(proteccion)

        estado = Tarjeta(_("Estado del equipo"))
        self.puntos = {clave: Punto() for clave in ("apparmor", "arranque", "cifrado", "root")}
        for punto in self.puntos.values():
            estado.anadir(punto)
        self.anadir(estado)

        mas = Tarjeta(_("Más protección"))
        mas.anadir(self.rejilla_de_enlaces([
            (_("Reglas del cortafuegos"), "firewall-config", "kcm_firewall"),
            (_("Copias de seguridad"), "timeshift", ["timeshift-launcher"]),
            (_("Bloqueo de pantalla"), "preferences-desktop-user-password", "kcm_screenlocker"),
            (_("Usuarios y contraseñas"), "preferences-system-users", "kcm_users"),
            (_("Permisos de las aplicaciones"), "preferences-desktop-user", "kcm_flatpak"),
            (_("Cartera de contraseñas"), "kwalletmanager", ["kwalletmanager5"]),
        ]))
        self.anadir(mas)

        consejo = Tarjeta(_("Carpetas cifradas"))
        consejo.anadir(etiqueta(_("Para guardar documentos delicados, crea una «bóveda» cifrada desde el icono del candado "
                                  "en la bandeja del sistema. Para cifrar el disco entero, elige esa opción al instalar."),
                                "tenue", ajustar=True))
        self.anadir(consejo)
        self.terminar()

    def refrescar(self) -> None:
        c = self.colores
        activo = sistema.cortafuegos_activo()
        self.cortafuegos.setChecked(bool(activo))
        self.cortafuegos.setEnabled(activo is not None)
        self.automaticas.setChecked(sistema.actualizaciones_automaticas())
        apparmor = sistema.apparmor_activo()
        self.puntos["apparmor"].fijar(apparmor, _("Aislamiento de aplicaciones (AppArmor) activo") if apparmor
                                      else _("Aislamiento de aplicaciones (AppArmor) desactivado"), c)
        seguro = sistema.arranque_seguro()
        self.puntos["arranque"].fijar(seguro, {True: _("Arranque seguro (Secure Boot) activo"),
                                               False: _("Arranque seguro (Secure Boot) desactivado: puedes activarlo en la BIOS/UEFI"),
                                               None: _("Este equipo arranca en modo BIOS, sin arranque seguro")}[seguro], c)
        cifrado = sistema.disco_cifrado()
        self.puntos["cifrado"].fijar(cifrado, _("Disco cifrado") if cifrado else
                                     _("Disco sin cifrar: recomendable en portátiles (se elige al instalar)"), c)
        self.puntos["root"].fijar(True, _("Cuenta «root» bloqueada: las tareas de administración piden tu contraseña"), c)


class PaginaSistema(Pagina):
    icono, nombre = "computer", _("Sistema")

    def __init__(self, centro: "Centro"):
        super().__init__(centro, _("Sistema"), "")
        ficha = Tarjeta()
        cabecera = QHBoxLayout()
        cabecera.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(logotipo(56))
        cabecera.addWidget(logo)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(etiqueta(sistema.nombre_del_sistema(), "seccion"))
        textos.addWidget(etiqueta(_("Basado en Debian · Centro UnaiOS %s") % __version__, "tenue"))
        cabecera.addLayout(textos, 1)
        cabecera.addWidget(boton(_("Actualizar ahora"), centro.actualizar, primario=True), 0, Qt.AlignmentFlag.AlignVCenter)
        ficha.anadir(cabecera)
        ficha.anadir(separador())
        self.datos = QGridLayout()
        self.datos.setHorizontalSpacing(20)
        self.datos.setVerticalSpacing(7)
        self.valores: dict[str, QLabel] = {}
        for indice, (clave, nombre) in enumerate((("nucleo", _("Núcleo")), ("escritorio", _("Escritorio")),
                                                  ("procesador", _("Procesador")), ("graficos", _("Gráficos")),
                                                  ("memoria", _("Memoria")), ("disco", _("Disco del sistema")))):
            self.datos.addWidget(etiqueta(nombre, "tenue"), indice, 0)
            valor = etiqueta("…", ajustar=True)
            valor.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.valores[clave] = valor
            self.datos.addWidget(valor, indice, 1)
        self.datos.setColumnStretch(1, 1)
        ficha.anadir(self.datos)
        botones = QHBoxLayout()
        botones.addWidget(boton(_("Toda la información"), lambda: centro.abrir(["kinfocenter"])))
        botones.addWidget(boton(_("Controladores y firmware"), lambda: centro.abrir(["plasma-discover", "--mode", "update"])))
        botones.addStretch(1)
        ficha.anadir(botones)
        self.anadir(ficha)

        equipo = Tarjeta(_("Equipo"))
        equipo.anadir(self.rejilla_de_enlaces([
            (_("Pantallas"), "preferences-desktop-display", "kcm_kscreen"),
            (_("Sonido"), "preferences-desktop-sound", "kcm_pulseaudio"),
            (_("Redes y wifi"), "preferences-system-network", "kcm_networkmanagement"),
            (_("Bluetooth"), "preferences-system-bluetooth", "kcm_bluetooth"),
            (_("Impresoras"), "preferences-devices-printer", "kcm_printer_manager"),
            (_("Teclado"), "preferences-desktop-keyboard", "kcm_keyboard"),
            (_("Ratón"), "preferences-desktop-mouse", "kcm_mouse"),
            (_("Panel táctil"), "preferences-desktop-touchpad", "kcm_touchpad"),
            (_("Discos y particiones"), "partitionmanager", ["partitionmanager"]),
        ]))
        self.anadir(equipo)

        general = Tarjeta(_("General"))
        general.anadir(self.rejilla_de_enlaces([
            (_("Idioma y región"), "preferences-desktop-locale", "kcm_regionandlang"),
            (_("Fecha y hora"), "preferences-system-time", "kcm_clock"),
            (_("Usuarios"), "preferences-system-users", "kcm_users"),
            (_("Notificaciones"), "preferences-desktop-notification", "kcm_notifications"),
            (_("Accesibilidad"), "preferences-desktop-accessibility", "kcm_access"),
            (_("Todas las preferencias"), "preferences-system", lambda: centro.abrir(sistema.orden_de_ajustes())),
        ]))
        self.anadir(general)
        self.terminar()

    def refrescar(self) -> None:
        memoria = sistema.memoria()
        total, libre = sistema.disco_raiz()
        self.valores["nucleo"].setText("Linux " + sistema.nucleo())
        self.valores["escritorio"].setText("KDE Plasma · " + sistema.tipo_de_sesion())
        self.valores["procesador"].setText(sistema.procesador())
        self.valores["memoria"].setText(sistema.tamano_legible(memoria["total"]))
        self.valores["disco"].setText(_("%s libres de %s") % (sistema.tamano_legible(libre), sistema.tamano_legible(total)))
        self.centro.consultar(["plasmashell", "--version"], self._con_plasma)
        self.centro.consultar(["lspci", "-mm"], self._con_graficos)

    def _con_plasma(self, codigo: int, salida: str) -> None:
        if codigo == 0 and salida:
            version = salida.split()[-1]
            self.valores["escritorio"].setText("KDE Plasma %s · %s" % (version, sistema.tipo_de_sesion()))

    def _con_graficos(self, _codigo: int, _salida: str) -> None:
        tarjetas = sistema.graficos()
        self.valores["graficos"].setText("\n".join(tarjetas) if tarjetas else "—")


PAGINAS = [PaginaInicio, PaginaApariencia, PaginaAplicaciones, PaginaWindows, PaginaRendimiento,
           PaginaSeguridad, PaginaSistema]


# ── Ventana ──────────────────────────────────────────────────────────────────

class Centro(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("raiz")
        self.setWindowTitle(_("Centro UnaiOS"))
        self.setWindowIcon(QIcon.fromTheme("unaios-hub", QIcon(LOGO)))
        self.resize(1100, 720)
        self.setMinimumSize(940, 600)
        self.colores = Colores(QApplication.palette())
        self._procesos: list[QProcess] = []
        self._ocupado = False
        self._saliendo = False
        self._tarea_abierta = False

        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # Barra lateral
        lateral = QFrame()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(232)
        columna = QVBoxLayout(lateral)
        columna.setContentsMargins(14, 20, 14, 16)
        columna.setSpacing(4)
        marca = QHBoxLayout()
        marca.setSpacing(10)
        marca.setContentsMargins(6, 0, 0, 14)
        logo = QLabel()
        logo.setPixmap(logotipo(32))
        marca.addWidget(logo)
        marca.addWidget(etiqueta(_("Centro UnaiOS"), "marca"), 1)
        columna.addLayout(marca)

        self.pila = QStackedWidget()
        self.navegacion = QButtonGroup(self)
        self.navegacion.setExclusive(True)
        self.paginas: list[Pagina] = []
        for indice, clase in enumerate(PAGINAS):
            pagina = clase(self)
            self.paginas.append(pagina)
            self.pila.addWidget(pagina)
            entrada = QPushButton("  " + clase.nombre)
            entrada.setProperty("clase", "nav")
            entrada.setCheckable(True)
            entrada.setCursor(Qt.CursorShape.PointingHandCursor)
            entrada.setIcon(QIcon.fromTheme(clase.icono))
            entrada.setIconSize(QSize(22, 22))
            self.navegacion.addButton(entrada, indice)
            columna.addWidget(entrada)
        columna.addStretch(1)
        pie = etiqueta(sistema.nombre_del_sistema(), "tenue")
        pie.setContentsMargins(8, 0, 0, 0)
        columna.addWidget(pie)
        raiz.addWidget(lateral)

        derecha = QVBoxLayout()
        derecha.setContentsMargins(0, 0, 0, 0)
        derecha.setSpacing(0)
        derecha.addWidget(self.pila, 1)
        self.aviso = QLabel()
        self.aviso.setObjectName("aviso")
        self.aviso.setWordWrap(True)
        self.aviso.hide()
        derecha.addWidget(self.aviso)
        raiz.addLayout(derecha, 1)

        self._oculta_aviso = QTimer(self)
        self._oculta_aviso.setSingleShot(True)
        self._oculta_aviso.timeout.connect(self.aviso.hide)
        self._recolorea = QTimer(self)
        self._recolorea.setSingleShot(True)
        self._recolorea.setInterval(150)
        self._recolorea.timeout.connect(self.aplicar_colores)
        self._limite_de_salida = QTimer(self)
        self._limite_de_salida.setSingleShot(True)
        self._limite_de_salida.setInterval(120000)
        self._limite_de_salida.timeout.connect(self._salir)

        self.navegacion.idClicked.connect(self.mostrar)
        self.aplicar_colores()
        self.mostrar(0)

    # — navegación —
    def mostrar(self, indice: int) -> None:
        indice = max(0, min(indice, len(self.paginas) - 1))
        self.navegacion.button(indice).setChecked(True)
        self.pila.setCurrentIndex(indice)
        self.paginas[indice].al_mostrar()

    def ir_a(self, clase) -> None:
        self.mostrar(PAGINAS.index(clase))

    # — colores —
    def aplicar_colores(self) -> None:
        self.colores = Colores(QApplication.palette())
        QApplication.instance().setStyleSheet(self.colores.hoja())
        for pagina in self.paginas:
            pagina.al_cambiar_colores()
        self.paginas[self.pila.currentIndex()].refrescar()

    def changeEvent(self, evento) -> None:
        if evento.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            if Colores(QApplication.palette()).hoja() != QApplication.instance().styleSheet():
                self._recolorea.start()
        super().changeEvent(evento)

    # — cierre —
    def closeEvent(self, evento) -> None:
        """Si se cierra con un cambio a medias, se deja terminar (ya sin ventana).

        Cortar «unai tema claro» por la mitad dejaría el escritorio a medio
        cambiar; la ventana se oculta y el programa sale cuando acaba."""
        if self._procesos and not self._saliendo:
            self._saliendo = True
            self._limite_de_salida.start()
            self.hide()
            evento.ignore()
            return
        super().closeEvent(evento)

    def reabrir(self) -> None:
        """Vuelve a mostrar la ventana (también si estaba esperando para salir)."""
        self._saliendo = False
        self._limite_de_salida.stop()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _salir(self) -> None:
        self.detener_consultas()
        QApplication.instance().quit()

    def detener_consultas(self) -> None:
        """Abandona las consultas que queden: ya nadie espera su respuesta."""
        for proceso in self._procesos:
            try:
                proceso.finished.disconnect()
                proceso.errorOccurred.disconnect()
                if proceso.state() != QProcess.ProcessState.NotRunning:
                    proceso.kill()
                    proceso.waitForFinished(1000)
            except (RuntimeError, TypeError):
                pass
        self._procesos.clear()

    # — avisos —
    def avisar(self, texto: str, permanente: bool = False) -> None:
        self.aviso.setText(texto)
        self.aviso.show()
        if permanente:
            self._oculta_aviso.stop()
        else:
            self._oculta_aviso.start(5000)

    # — procesos —
    def abrir(self, orden: list[str]) -> None:
        """Lanza un programa y sigue; avisa si no está instalado."""
        if not sistema.existe(orden[0]):
            self.avisar(_("No está instalado: %s") % orden[0])
            return
        if not sistema.abrir(orden):
            self.avisar(_("No se ha podido abrir: %s") % orden[0])

    def consultar(self, orden: list[str], al_terminar) -> None:
        """Ejecuta una orden corta sin bloquear la ventana y entrega (código, salida)."""
        proceso = QProcess(self)
        proceso.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._procesos.append(proceso)
        entregado = [False]

        def entregar(codigo: int) -> None:
            if entregado[0]:
                return
            entregado[0] = True
            try:
                salida = bytes(proceso.readAllStandardOutput()).decode("utf-8", errors="replace").strip()
            except RuntimeError:  # la ventana ya no existe
                return
            if proceso in self._procesos:
                self._procesos.remove(proceso)
            proceso.deleteLater()
            al_terminar(codigo, salida)
            if self._saliendo and not self._procesos:
                QTimer.singleShot(0, lambda: self._salir() if self._saliendo and not self._procesos else None)

        proceso.finished.connect(lambda codigo, _estado: entregar(codigo))
        proceso.errorOccurred.connect(lambda error: entregar(127) if error == QProcess.ProcessError.FailedToStart else None)
        proceso.start(orden[0], orden[1:])

    def ejecutar_unai(self, argumentos: list[str], hecho: str) -> None:
        """Aplica un cambio con la orden «unai» y refresca la página."""
        if self._ocupado:
            return
        self._ocupado = True
        self.avisar(_("Aplicando…"), permanente=True)

        def al_terminar(codigo: int, salida: str) -> None:
            self._ocupado = False
            if codigo == 0:
                self.avisar("✓  " + hecho)
            else:
                ultima = salida.splitlines()[-1] if salida else ""
                self.avisar(_("No se ha podido aplicar. %s") % ultima)
            self._recolorea.start()

        self.consultar(["unai", *argumentos], al_terminar)

    def tarea_admin(self, argumentos: list[str], hecho: str, despues=None) -> None:
        """Cambio rápido que necesita permiso de administrador."""
        self.avisar(_("Esperando el permiso de administrador…"), permanente=True)

        def al_terminar(codigo: int, salida: str) -> None:
            if codigo == 0:
                self.avisar("✓  " + hecho)
            elif codigo in (126, 127):
                self.avisar(_("Sin permiso de administrador no se ha cambiado nada."))
            else:
                ultima = salida.splitlines()[-1] if salida else ""
                self.avisar(_("No se ha podido aplicar. %s") % ultima)
            if despues:
                despues()

        self.consultar(sistema.orden_admin(*argumentos), al_terminar)

    def _dialogo(self, titulo: str, tarea: str) -> None:
        if self._tarea_abierta:
            return  # ya hay una en marcha (p. ej., se pulsa el aviso de versión nueva dos veces)
        self._tarea_abierta = True
        try:
            DialogoTarea(self, titulo, sistema.orden_admin(tarea)).exec()
        finally:
            self._tarea_abierta = False
        self.paginas[self.pila.currentIndex()].refrescar()

    def actualizar(self) -> None:
        if sistema.es_sesion_en_vivo():
            self.avisar(_("Las actualizaciones se instalan una vez instalado UnaiOS en el equipo."))
            return
        self._dialogo(_("Actualizar el sistema"), "actualizar")

    def limpiar(self) -> None:
        self._dialogo(_("Liberar espacio"), "limpiar")

    # — capturas (documentación y pruebas) —
    def capturar(self, base: str) -> None:
        aplicacion = QApplication.instance()
        for indice, pagina in enumerate(self.paginas):
            self.mostrar(indice)
            for _vuelta in range(12):
                aplicacion.processEvents()
                QTimer.singleShot(0, lambda: None)
            self.grab().save("%s-%d.png" % (base, indice + 1))


# ── Arranque ─────────────────────────────────────────────────────────────────

def _una_sola_ventana(aplicacion: QApplication, ventana_al_recibir, pagina: int | None = None,
                      actualizar: bool = False) -> bool:
    """Devuelve False si ya hay un Centro abierto (y le pide que se muestre).

    «pagina» es la página pedida con --pagina y «actualizar», la opción
    --actualizar: se le pasan al Centro abierto para que haga lo mismo que si
    se hubiera abierto de cero."""
    if QLocalServer is None:
        return True
    nombre = "unaios-hub-%d" % os.getuid()
    enchufe = QLocalSocket()
    enchufe.connectToServer(nombre)
    if enchufe.waitForConnected(300):
        if actualizar:
            enchufe.write(b"actualizar\n")
        else:
            enchufe.write(b"mostrar\n" if pagina is None else b"pagina %d\n" % pagina)
        enchufe.waitForBytesWritten(300)
        enchufe.disconnectFromServer()
        return False
    QLocalServer.removeServer(nombre)
    servidor = QLocalServer(aplicacion)

    def al_recibir() -> None:
        while servidor.hasPendingConnections():
            conexion = servidor.nextPendingConnection()
            if conexion.bytesAvailable() == 0:
                conexion.waitForReadyRead(200)
            orden = bytes(conexion.readAll()).decode("ascii", "replace").split()
            conexion.deleteLater()
            if orden == ["actualizar"]:
                ventana_al_recibir(None, True)
                continue
            pedida = None
            if len(orden) == 2 and orden[0] == "pagina":
                try:
                    pedida = int(orden[1])
                except ValueError:
                    pedida = None
            ventana_al_recibir(pedida)

    servidor.newConnection.connect(al_recibir)
    servidor.listen(nombre)
    aplicacion._servidor_unico = servidor
    return True


def principal(argumentos: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if "--help" in argumentos or "-h" in argumentos:
        print(_("Uso: unaios-hub [--pagina N] [--actualizar] [--bienvenida] [--una-vez]"))
        return 0

    marca = sistema.CARPETA_ESTADO / "bienvenida-vista"
    en_vivo = sistema.es_sesion_en_vivo()
    if "--una-vez" in argumentos and not en_vivo:
        # Bienvenida del primer inicio de sesión: se muestra una sola vez.
        if marca.exists():
            return 0
        try:
            marca.parent.mkdir(parents=True, exist_ok=True)
            marca.write_text("1\n", encoding="utf-8")
        except OSError:
            pass

    aplicacion = QApplication([sys.argv[0]])
    aplicacion.setApplicationName("unaios-hub")
    aplicacion.setApplicationDisplayName(_("Centro UnaiOS"))
    aplicacion.setDesktopFileName("unaios-hub")

    captura = argumentos[argumentos.index("--captura") + 1] if "--captura" in argumentos[:-1] else ""
    con_tema_propio = os.environ.get("XDG_CURRENT_DESKTOP", "").upper() != "KDE" or bool(captura)
    if "--paleta" in argumentos[:-1]:
        aplicacion.setStyle("Fusion")
        aplicacion.setPalette(paleta_unaios(argumentos[argumentos.index("--paleta") + 1] != "clara"))
    elif con_tema_propio:
        aplicacion.setStyle("Fusion")
        aplicacion.setPalette(paleta_unaios(True))
    if con_tema_propio:
        fuente = QFont("Inter")
        fuente.setPointSize(10)
        aplicacion.setFont(fuente)

    ventanas: list[Centro] = []

    pagina: int | None = None
    if "--pagina" in argumentos[:-1]:
        try:
            pagina = int(argumentos[argumentos.index("--pagina") + 1]) - 1
        except ValueError:
            pagina = None

    # --actualizar: abre el Centro en la página del sistema y empieza a
    # actualizar (lo usa el aviso de versión nueva, unaios/novedades.py).
    actualizar = "--actualizar" in argumentos

    def mostrar_existente(indice: int | None = None, actualizando: bool = False) -> None:
        if ventanas:
            if actualizando:
                ventanas[0].ir_a(PaginaSistema)
            elif indice is not None:
                ventanas[0].mostrar(indice)
            ventanas[0].reabrir()
            if actualizando:
                QTimer.singleShot(0, ventanas[0].actualizar)

    if not captura and not _una_sola_ventana(aplicacion, mostrar_existente, pagina, actualizar):
        return 0

    centro = Centro()
    ventanas.append(centro)
    if actualizar:
        centro.ir_a(PaginaSistema)
    elif pagina is not None:
        centro.mostrar(pagina)

    if captura:
        centro.show()
        centro.capturar(captura)
        return 0

    centro.show()
    if actualizar:
        QTimer.singleShot(300, centro.actualizar)
    codigo = aplicacion.exec()
    centro.detener_consultas()
    return codigo
