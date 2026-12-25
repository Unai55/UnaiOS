#!/usr/bin/env python3
"""Corrige y completa las traducciones del instalador gráfico (Calamares).

    python3 tools/instalador-idiomas.py FUENTES DESTINO
    python3 tools/instalador-idiomas.py --revisar FUENTES LL [LL...]

FUENTES  carpeta «lang» de las fuentes de Calamares (archivos calamares_LL.ts)
DESTINO  raíz del sistema: se escribe usr/share/calamares/lang/calamares_LL.qm
         y, para los nombres de los teclados, usr/share/calamares/lang/kb_LL.qm

Con «--revisar» no escribe nada: enumera, para los idiomas indicados, las
traducciones cuyos marcadores (%1, %2...) no coinciden con los del original,
que es como se encuentran las erratas que merecen una corrección.

Calamares lleva sus traducciones dentro del ejecutable, pero antes mira en
/usr/share/calamares/lang: lo que haya ahí tiene preferencia. UnaiOS aprovecha
eso para dos cosas, descritas en distro/traducciones/instalador/reglas.json:

  · «correcciones»: erratas concretas de una traducción (por ejemplo el botón
    «%Regresar», que debía llevar «&» y no «%»); si el texto tiene formas de
    plural, la traducción es una lista con una forma por elemento;
  · «completar»: idiomas a medio traducir, en los que cada texto que falta se
    toma del idioma más cercano en lugar de quedarse en inglés (al español
    de México le falta más de la mitad; se completa con el español general).

Solo se generan los idiomas que aparecen en las reglas; el resto siguen
saliendo del ejecutable, intactos. Necesita «lrelease» (paquete
qt6-l10n-tools). Las traducciones de Calamares son GPL-3.0-or-later.

Además, la pantalla del teclado enseña los nombres de modelos y distribuciones
tal como vienen en la lista de X.org, en inglés («Spanish», «Generic 105-key
PC»), porque Calamares no trae su traducción. Se genera (kb_LL.qm) con las
traducciones del propio X.org (paquete xkb-data, licencia MIT) para todos los
idiomas del instalador que X.org traduce; los de «teclados», que no tienen
traducción propia, la toman del idioma que se indique. El paquete xkb-data
debe ser de la misma versión que lleva la imagen: si no, los nombres que
hayan cambiado entre una y otra se quedan en inglés.
"""

from __future__ import annotations

import copy
import gettext
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGLAS = RAIZ / "distro/traducciones/instalador/reglas.json"
LRELEASE = ("/usr/lib/qt6/bin/lrelease", "lrelease-qt6", "lrelease")


# Lista de teclados de X.org y sus traducciones (paquete xkb-data).
XKB_LISTA = Path("/usr/share/X11/xkb/rules/base.lst")
XKB_CATALOGOS = Path("/usr/share/locale")
# Las secciones de la lista y cómo saca Calamares de cada una el nombre visible
# (las mismas expresiones que usa él: así los textos coinciden letra a letra).
XKB_SECCIONES = {
    "! model": ("kb_models", re.compile(r"^\s+(\S+)\s+(\w.*)$", re.ASCII)),
    "! layout": ("kb_layouts", re.compile(r"^\s+(\S+)\s+(\w.*)$", re.ASCII)),
    "! variant": ("kb_variants", re.compile(r"^\s+\S+\s+(\S+): (\w.*)$", re.ASCII)),
    "! option": ("kb_groups", re.compile(r"^\s+grp:(\S+)\s+(\w.*)$", re.ASCII)),
}

# Marcadores de Qt: %1, %2... y su variante con formato local, %L1.
MARCADOR = re.compile(r"%L?\d+")


class Fallo(Exception):
    pass


def buscar_lrelease() -> str:
    for candidato in LRELEASE:
        ruta = candidato if Path(candidato).is_file() else shutil.which(candidato)
        if ruta:
            return str(ruta)
    raise Fallo("no encuentro «lrelease» (paquete qt6-l10n-tools)")


def clave(contexto: str, mensaje: ET.Element) -> tuple[str, str, str]:
    return contexto, mensaje.findtext("source") or "", mensaje.findtext("comment") or ""


def terminada(traduccion: ET.Element | None) -> bool:
    """Una traducción cuenta si no está marcada como pendiente y tiene texto."""
    if traduccion is None or traduccion.get("type") in ("unfinished", "obsolete", "vanished"):
        return False
    formas = traduccion.findall("numerusform")
    if formas:
        return all((forma.text or "").strip() for forma in formas)
    return bool((traduccion.text or "").strip())


class Idioma:
    def __init__(self, carpeta: Path, codigo: str):
        self.codigo = codigo
        self.ruta = carpeta / ("calamares_%s.ts" % codigo)
        if not self.ruta.is_file():
            raise Fallo("no está %s en las fuentes de Calamares" % self.ruta.name)
        self.arbol = ET.parse(self.ruta)
        self.mensajes: dict[tuple[str, str, str], ET.Element] = {}
        for contexto in self.arbol.getroot().iter("context"):
            nombre = contexto.findtext("name") or ""
            for mensaje in contexto.iter("message"):
                self.mensajes[clave(nombre, mensaje)] = mensaje

    def pendientes(self) -> int:
        return sum(1 for mensaje in self.mensajes.values() if not terminada(mensaje.find("translation")))

    def corregir(self, origen: str, traduccion: str | list[str]) -> int:
        """Pone «traduccion» en todos los mensajes cuyo texto original es «origen».

        Una lista son las formas de plural, en el orden del idioma.
        """
        cambiados = 0
        for (_contexto, texto, _comentario), mensaje in self.mensajes.items():
            if texto != origen:
                continue
            con_plural = mensaje.get("numerus") == "yes"
            if con_plural != isinstance(traduccion, list):
                raise Fallo("%s: «%s» %s formas de plural; revisa reglas.json"
                            % (self.codigo, origen, "tiene" if con_plural else "no tiene"))
            elemento = mensaje.find("translation")
            if elemento is None:
                elemento = ET.SubElement(mensaje, "translation")
            for forma in elemento.findall("numerusform"):
                elemento.remove(forma)
            elemento.attrib.pop("type", None)
            if isinstance(traduccion, list):
                elemento.text = None
                for forma in traduccion:
                    ET.SubElement(elemento, "numerusform").text = forma
            else:
                elemento.text = traduccion
            cambiados += 1
        return cambiados

    def marcadores_dudosos(self) -> list[tuple[str, str, str]]:
        """Traducciones terminadas cuyos %1, %2... no son los del original."""
        dudosos = []
        for (contexto, origen, _comentario), mensaje in self.mensajes.items():
            traduccion = mensaje.find("translation")
            if not terminada(traduccion):
                continue
            formas = [forma.text or "" for forma in traduccion.findall("numerusform")] or [traduccion.text or ""]
            esperados = set(MARCADOR.findall(origen))
            for forma in formas:
                if set(MARCADOR.findall(forma)) != esperados:
                    dudosos.append((contexto, origen, forma))
        return dudosos

    def completar_con(self, otro: "Idioma") -> int:
        """Rellena lo que falta con las traducciones terminadas de otro idioma."""
        rellenados = 0
        for identidad, mensaje in self.mensajes.items():
            propia = mensaje.find("translation")
            if terminada(propia):
                continue
            ajeno = otro.mensajes.get(identidad)
            prestada = ajeno.find("translation") if ajeno is not None else None
            if not terminada(prestada):
                continue
            nueva = copy.deepcopy(prestada)
            nueva.tail = propia.tail if propia is not None else nueva.tail
            if propia is not None:
                posicion = list(mensaje).index(propia)
                mensaje.remove(propia)
                mensaje.insert(posicion, nueva)
            else:
                mensaje.append(nueva)
            rellenados += 1
        return rellenados

    def escribir(self, ruta: Path) -> None:
        cuerpo = ET.tostring(self.arbol.getroot(), encoding="unicode")
        ruta.write_text('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE TS>\n' + cuerpo + "\n",
                        encoding="utf-8", newline="\n")


def comprobar(archivo: Path, idioma: Idioma, correcciones: list[dict]) -> None:
    """Si PyQt6 está disponible, verifica que el .qm devuelve lo corregido."""
    try:
        from PyQt6.QtCore import QTranslator
    except ImportError:
        return
    traductor = QTranslator()
    if not traductor.load(str(archivo)):
        raise Fallo("%s no se puede cargar" % archivo.name)
    for correccion in correcciones:
        for (contexto, texto, comentario) in idioma.mensajes:
            if texto != correccion["origen"]:
                continue
            esperado = correccion["traduccion"]
            if isinstance(esperado, list):
                # Con formas de plural se mira la del singular y la última.
                pares = [(1, esperado[0]), (5, esperado[-1])]
            else:
                pares = [(-1, esperado)]
            for cantidad, forma in pares:
                obtenido = traductor.translate(contexto.encode("utf-8"), texto.encode("utf-8"),
                                               comentario.encode("utf-8") if comentario else None, cantidad)
                if obtenido != forma:
                    raise Fallo("%s: «%s» sale como «%s»" % (archivo.name, texto, obtenido))


def nombres_de_teclado(lista: Path) -> dict[str, list[str]]:
    """Nombres visibles de la lista de teclados de X.org, por contexto de Calamares."""
    nombres: dict[str, list[str]] = {contexto: [] for contexto, _patron in XKB_SECCIONES.values()}
    seccion = None
    for linea in lista.read_text(encoding="utf-8").splitlines():
        if linea.startswith("!"):
            seccion = XKB_SECCIONES.get(linea.strip())
            continue
        if seccion is None:
            continue
        contexto, patron = seccion
        encontrado = patron.match(linea)
        if encontrado and encontrado.group(2) not in nombres[contexto]:
            nombres[contexto].append(encontrado.group(2))
    return nombres


def plan_de_teclados(fuentes: Path, prestados: dict[str, str]) -> dict[str, str]:
    """{idioma del instalador: catálogo de X.org del que salen sus nombres de teclado}."""
    disponibles = {ruta.parent.parent.name
                   for ruta in XKB_CATALOGOS.glob("*/LC_MESSAGES/xkeyboard-config.mo")}
    plan: dict[str, str] = {}
    for ruta in sorted(fuentes.glob("calamares_*.ts")):
        codigo = ruta.stem[len("calamares_"):]
        base = codigo.split("_")[0]
        if codigo in disponibles:
            plan[codigo] = codigo
        elif prestados.get(codigo) in disponibles:
            plan[codigo] = prestados[codigo]
        elif base in disponibles:
            plan[codigo] = base
    # Qt ya recurre a kb_es.qm cuando no existe kb_es_MX.qm: sobran las variantes
    # regionales que solo repetirían el archivo de su idioma.
    return {codigo: catalogo for codigo, catalogo in plan.items()
            if not ("_" in codigo and catalogo == codigo.split("_")[0] and catalogo in plan)}


def generar_teclados(fuentes: Path, prestados: dict[str, str], salida: Path, lrelease: str) -> list[str]:
    """Escribe kb_LL.qm para los idiomas que tengan traducción de X.org."""
    if not XKB_LISTA.is_file():
        raise Fallo("no está %s (paquete xkb-data)" % XKB_LISTA)
    nombres = nombres_de_teclado(XKB_LISTA)
    if not nombres["kb_layouts"] or not nombres["kb_models"]:
        raise Fallo("no entiendo el formato de %s" % XKB_LISTA)
    generados = []
    for codigo, catalogo in plan_de_teclados(fuentes, prestados).items():
        with (XKB_CATALOGOS / catalogo / "LC_MESSAGES/xkeyboard-config.mo").open("rb") as archivo:
            traducciones = gettext.GNUTranslations(archivo)
        raiz = ET.Element("TS", version="2.1", language=codigo)
        traducidos = 0
        for contexto, originales in nombres.items():
            nodo = ET.SubElement(raiz, "context")
            ET.SubElement(nodo, "name").text = contexto
            for original in originales:
                traducido = traducciones.gettext(original)
                if not traducido or traducido == original:
                    continue
                mensaje = ET.SubElement(nodo, "message")
                ET.SubElement(mensaje, "source").text = original
                ET.SubElement(mensaje, "translation").text = traducido
                traducidos += 1
        # Un catálogo casi vacío no merece un archivo: se queda en inglés.
        if traducidos < 50:
            continue
        intermedio = salida / ("kb_%s.ts" % codigo)
        archivo_qm = salida / ("kb_%s.qm" % codigo)
        intermedio.write_text('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE TS>\n'
                              + ET.tostring(raiz, encoding="unicode") + "\n",
                              encoding="utf-8", newline="\n")
        try:
            hecho = subprocess.run([lrelease, "-silent", str(intermedio), "-qm", str(archivo_qm)],
                                   capture_output=True, text=True, check=False)
        finally:
            intermedio.unlink(missing_ok=True)
        if hecho.returncode != 0 or not archivo_qm.is_file() or archivo_qm.stat().st_size < 1024:
            raise Fallo("lrelease ha fallado con kb_%s: %s" % (codigo, (hecho.stderr or hecho.stdout).strip()))
        comprobar_teclados(archivo_qm, nombres, traducciones)
        generados.append(codigo)
    return generados


def comprobar_teclados(archivo: Path, nombres: dict[str, list[str]], traducciones) -> None:
    """Si PyQt6 está disponible, verifica que el .qm devuelve las traducciones
    tal como las pedirá Calamares (contexto y texto, sin nada más)."""
    try:
        from PyQt6.QtCore import QTranslator
    except ImportError:
        return
    traductor = QTranslator()
    if not traductor.load(str(archivo)):
        raise Fallo("%s no se puede cargar" % archivo.name)
    for contexto, originales in nombres.items():
        for original in originales:
            esperado = traducciones.gettext(original)
            if not esperado or esperado == original:
                continue
            # En bytes UTF-8, que es como lo pide Calamares (PyQt solo admite ASCII en un str).
            if traductor.translate(contexto.encode("utf-8"), original.encode("utf-8")) != esperado:
                raise Fallo("%s: «%s» no sale traducido" % (archivo.name, original))


def revisar(fuentes: Path, codigos: list[str]) -> int:
    try:
        for codigo in codigos:
            dudosos = Idioma(fuentes, codigo).marcadores_dudosos()
            print("%s: %d con marcadores distintos del original" % (codigo, len(dudosos)))
            for contexto, origen, forma in dudosos:
                print("  [%s]\n    original:   %s\n    traducción: %s" % (contexto, origen, forma))
    except (Fallo, OSError, ET.ParseError) as error:
        print("instalador-idiomas: %s" % error, file=sys.stderr)
        return 1
    return 0


def principal(argumentos: list[str]) -> int:
    if len(argumentos) >= 3 and argumentos[0] == "--revisar":
        return revisar(Path(argumentos[1]), argumentos[2:])
    if len(argumentos) != 2 or argumentos[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argumentos[:1] in (["-h"], ["--help"]) else 2
    fuentes, destino = Path(argumentos[0]), Path(argumentos[1])
    try:
        reglas = json.loads(REGLAS.read_text(encoding="utf-8"))
        correcciones: dict[str, list[dict]] = reglas.get("correcciones", {})
        completar: dict[str, str] = reglas.get("completar", {})
        lrelease = buscar_lrelease()

        codigos = sorted(set(correcciones) | set(completar) | set(completar.values()))
        idiomas = {codigo: Idioma(fuentes, codigo) for codigo in codigos}

        # Primero las erratas (también las del idioma del que otros toman prestado).
        for codigo, lista in correcciones.items():
            for correccion in lista:
                if idiomas[codigo].corregir(correccion["origen"], correccion["traduccion"]) == 0:
                    raise Fallo("%s: no existe el texto «%s»; revisa reglas.json"
                                % (codigo, correccion["origen"]))
        resumen = []
        for codigo, donante in completar.items():
            antes = idiomas[codigo].pendientes()
            rellenados = idiomas[codigo].completar_con(idiomas[donante])
            resumen.append("%s: %d de %d pendientes tomados de «%s»" % (codigo, rellenados, antes, donante))

        salida = destino / "usr/share/calamares/lang"
        salida.mkdir(parents=True, exist_ok=True)
        generados = sorted(set(correcciones) | set(completar))
        for codigo in generados:
            intermedio = salida / ("calamares_%s.ts" % codigo)
            archivo = salida / ("calamares_%s.qm" % codigo)
            idiomas[codigo].escribir(intermedio)
            try:
                hecho = subprocess.run([lrelease, "-silent", str(intermedio), "-qm", str(archivo)],
                                       capture_output=True, text=True, check=False)
            finally:
                intermedio.unlink(missing_ok=True)
            if hecho.returncode != 0 or not archivo.is_file() or archivo.stat().st_size < 1024:
                raise Fallo("lrelease ha fallado con %s: %s" % (codigo, (hecho.stderr or hecho.stdout).strip()))
            comprobar(archivo, idiomas[codigo], correcciones.get(codigo, []))
        for antiguo in salida.glob("kb_*.qm"):
            antiguo.unlink()
        teclados = generar_teclados(fuentes, dict(reglas.get("teclados", {})), salida, lrelease)
        # La versión de Calamares a la que corresponden: el sistema las descarta si no coincide.
        (salida / "VERSION").write_text(str(reglas["calamares"]) + "\n", encoding="utf-8", newline="\n")
    except (Fallo, OSError, KeyError, ValueError, ET.ParseError) as error:
        print("instalador-idiomas: %s" % error, file=sys.stderr)
        return 1
    print("Instalador: %s." % ", ".join(generados))
    for linea in resumen:
        print("  " + linea)
    print("Nombres de teclado: %d idiomas (%s)." % (len(teclados), ", ".join(teclados)))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
