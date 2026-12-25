#!/usr/bin/env python3
"""Compila los catálogos de traducción propios de UnaiOS.

    python3 tools/catalogos.py DESTINO       escribe los .mo bajo DESTINO (la raíz del sistema)
    python3 tools/catalogos.py --comprobar   revisa los .po sin escribir nada

Los textos del menú de arranque (distro/traducciones/arranque/LL.po) se
instalan como usr/share/locale/LL@unaios/LC_MESSAGES/grub.mo. «gettext» los
consulta antes que el catálogo de GRUB porque /etc/default/grub.d/50-unaios.cfg
pone «LL@unaios» al frente de LANGUAGE; lo que aquí no esté traducido sigue
saliendo del catálogo de GRUB.

Solo usa la biblioteca estándar: no hace falta tener «msgfmt» instalado.
"""

from __future__ import annotations

import gettext
import io
import re
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARRANQUE = RAIZ / "distro/traducciones/arranque"
REFERENCIA = "es"

_ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"'}


class ErrorDeCatalogo(Exception):
    pass


def _cadena(texto: str, donde: str) -> str:
    """Contenido de una cadena entre comillas de un .po, con sus escapes resueltos."""
    texto = texto.strip()
    if len(texto) < 2 or texto[0] != '"' or texto[-1] != '"':
        raise ErrorDeCatalogo("%s: se esperaba una cadena entre comillas" % donde)
    salida, indice, cuerpo = [], 0, texto[1:-1]
    while indice < len(cuerpo):
        caracter = cuerpo[indice]
        if caracter == "\\":
            indice += 1
            if indice >= len(cuerpo) or cuerpo[indice] not in _ESCAPES:
                raise ErrorDeCatalogo("%s: escape no admitido" % donde)
            caracter = _ESCAPES[cuerpo[indice]]
        elif caracter == '"':
            raise ErrorDeCatalogo("%s: comillas sin escapar" % donde)
        salida.append(caracter)
        indice += 1
    return "".join(salida)


def leer_po(ruta: Path) -> dict[str, str]:
    """Pares original → traducción de un .po sencillo (sin plurales ni contextos)."""
    entradas: dict[str, str] = {}
    original: str | None = None
    traducido: str | None = None
    destino = ""

    def cerrar() -> None:
        nonlocal original, traducido
        if original is not None and traducido is not None:
            if original in entradas:
                raise ErrorDeCatalogo("%s: texto repetido: %r" % (ruta.name, original))
            entradas[original] = traducido
        original = traducido = None

    for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        donde = "%s:%d" % (ruta.name, numero)
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        if linea.startswith("msgid "):
            cerrar()
            original, destino = _cadena(linea[6:], donde), "original"
        elif linea.startswith("msgstr "):
            if original is None:
                raise ErrorDeCatalogo("%s: «msgstr» sin «msgid»" % donde)
            traducido, destino = _cadena(linea[7:], donde), "traducido"
        elif linea.startswith('"'):
            if destino == "original" and original is not None:
                original += _cadena(linea, donde)
            elif destino == "traducido" and traducido is not None:
                traducido += _cadena(linea, donde)
            else:
                raise ErrorDeCatalogo("%s: cadena suelta" % donde)
        else:
            raise ErrorDeCatalogo("%s: línea no reconocida" % donde)
    cerrar()
    if "" not in entradas or "charset=UTF-8" not in entradas[""]:
        raise ErrorDeCatalogo("%s: falta la cabecera con «charset=UTF-8»" % ruta.name)
    return entradas


def comprobar(nombre: str, entradas: dict[str, str], referencia: dict[str, str]) -> list[str]:
    """Problemas de un catálogo: huecos de formato distintos, textos que faltan o sobran."""
    problemas = []
    for original, traducido in entradas.items():
        if not original:
            continue
        if not traducido:
            problemas.append("%s: sin traducir: %r" % (nombre, original))
        elif re.findall(r"%[a-z]", original) != re.findall(r"%[a-z]", traducido):
            problemas.append("%s: los huecos (%%s, %%d) no coinciden en %r" % (nombre, original))
        elif original.count("\\n") != traducido.count("\\n") or "\n" in traducido:
            problemas.append("%s: los saltos de línea no coinciden en %r" % (nombre, original))
        elif any(caracter in traducido for caracter in '|&"'):
            problemas.append("%s: %r no puede llevar los caracteres | & \"" % (nombre, original))
    for falta in sorted(set(referencia) - set(entradas)):
        problemas.append("%s: falta %r" % (nombre, falta))
    for sobra in sorted(set(entradas) - set(referencia)):
        problemas.append("%s: sobra %r" % (nombre, sobra))
    return problemas


def compilar(entradas: dict[str, str]) -> bytes:
    """Catálogo binario (.mo) de GNU gettext."""
    pares = sorted((original.encode("utf-8"), traducido.encode("utf-8")) for original, traducido in entradas.items())
    cantidad = len(pares)
    tabla_originales = 7 * 4
    tabla_traducidos = tabla_originales + 8 * cantidad
    posicion = tabla_traducidos + 8 * cantidad
    indice_originales, indice_traducidos, datos = [], [], b""
    for original, _traducido in pares:
        indice_originales.append((len(original), posicion + len(datos)))
        datos += original + b"\0"
    for _original, traducido in pares:
        indice_traducidos.append((len(traducido), posicion + len(datos)))
        datos += traducido + b"\0"
    salida = struct.pack("<Iiiiiii", 0x950412DE, 0, cantidad, tabla_originales, tabla_traducidos, 0, 0)
    for largo, lugar in indice_originales + indice_traducidos:
        salida += struct.pack("<ii", largo, lugar)
    binario = salida + datos
    # Se vuelve a leer con la biblioteca estándar: lo escrito es lo que se quería escribir.
    leido = gettext.GNUTranslations(io.BytesIO(binario))
    for original, traducido in entradas.items():
        if original and leido.gettext(original) != traducido:
            raise ErrorDeCatalogo("el catálogo compilado no devuelve %r" % original)
    return binario


def principal(argumentos: list[str]) -> int:
    if len(argumentos) != 1 or argumentos[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argumentos else 2
    try:
        catalogos = {ruta.stem: leer_po(ruta) for ruta in sorted(ARRANQUE.glob("*.po"))}
    except ErrorDeCatalogo as error:
        print("catalogos: %s" % error, file=sys.stderr)
        return 1
    if REFERENCIA not in catalogos:
        print("catalogos: falta %s.po en %s" % (REFERENCIA, ARRANQUE), file=sys.stderr)
        return 1
    problemas = []
    for nombre, entradas in catalogos.items():
        problemas += comprobar(nombre, entradas, catalogos[REFERENCIA])
    if problemas:
        print("\n".join(problemas), file=sys.stderr)
        return 1
    if argumentos[0] == "--comprobar":
        print("%d catálogos, %d textos cada uno: correctos." % (len(catalogos), len(catalogos[REFERENCIA]) - 1))
        return 0
    destino = Path(argumentos[0])
    try:
        for nombre, entradas in catalogos.items():
            archivo = destino / "usr/share/locale" / (nombre + "@unaios") / "LC_MESSAGES/grub.mo"
            archivo.parent.mkdir(parents=True, exist_ok=True)
            archivo.write_bytes(compilar(entradas))
    except ErrorDeCatalogo as error:
        print("catalogos: %s" % error, file=sys.stderr)
        return 1
    print("Menú de arranque: %s." % ", ".join(catalogos))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
