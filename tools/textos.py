#!/usr/bin/env python3
"""Comprueba las traducciones de las herramientas de UnaiOS.

Recorre el código en busca de textos marcados con _("…") y los compara con
el diccionario de «en.py»:

    python3 tools/textos.py            lista los que faltan y los que sobran
    python3 tools/textos.py --lista    escribe todos los textos, uno por línea

Devuelve 1 si falta alguna traducción.
"""

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SISTEMA = RAIZ / "distro/config/includes.chroot"
FUENTES = sorted((SISTEMA / "usr/lib/python3/dist-packages/unaios").glob("*.py")) + [
    SISTEMA / "usr/lib/unaios/unaios-admin",
]


def textos_de(ruta: Path) -> list[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    encontrados = []
    for nodo in ast.walk(arbol):
        if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "_"
                and nodo.args and isinstance(nodo.args[0], ast.Constant) and isinstance(nodo.args[0].value, str)):
            encontrados.append((nodo.lineno, nodo.args[0].value))
    return [texto for _linea, texto in sorted(encontrados)]


def main() -> int:
    todos: list[str] = []
    for fuente in FUENTES:
        if fuente.name == "en.py":
            continue
        for texto in textos_de(fuente):
            if texto not in todos:
                todos.append(texto)

    if "--lista" in sys.argv:
        for texto in todos:
            print(repr(texto))
        return 0

    espacio: dict = {}
    en = SISTEMA / "usr/lib/python3/dist-packages/unaios/en.py"
    if en.is_file():
        exec(compile(en.read_text(encoding="utf-8"), str(en), "exec"), espacio)
    traducciones = espacio.get("EN", {})

    faltan = [texto for texto in todos if texto not in traducciones]
    sobran = [texto for texto in traducciones if texto not in todos]
    desajustes = [texto for texto in todos
                  if texto in traducciones and texto.count("%") != traducciones[texto].count("%")]
    for titulo, grupo in (("FALTAN", faltan), ("SOBRAN", sobran), ("MARCADORES % DISTINTOS", desajustes)):
        if grupo:
            print("%s (%d):" % (titulo, len(grupo)))
            for texto in grupo:
                print("   " + repr(texto))
    print("%d textos, %d traducidos." % (len(todos), len(todos) - len(faltan)))
    return 1 if faltan or desajustes else 0


if __name__ == "__main__":
    sys.exit(main())
