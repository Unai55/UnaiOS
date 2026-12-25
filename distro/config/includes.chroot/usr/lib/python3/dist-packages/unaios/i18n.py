"""Textos de la interfaz.

El código está escrito en español; quien usa el sistema en otro idioma ve la
traducción al inglés de «en.py». Catalán, gallego, euskera y otras lenguas de
entornos hispanohablantes reciben los textos en español.
"""

from __future__ import annotations

import os

_HISPANAS = {"es", "ca", "gl", "eu", "ast", "an", "oc"}


def idioma() -> str:
    """Código de idioma de la sesión («es», «en», «fr»…)."""
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        valor = os.environ.get(variable, "")
        if valor and valor not in ("C", "POSIX"):
            return valor.split(":")[0].split(".")[0].split("@")[0].split("_")[0].lower()
    return "es"


_EN_ESPANOL = idioma() in _HISPANAS
_TRADUCCIONES: dict[str, str] | None = None


def _(texto: str) -> str:
    """Devuelve el texto en el idioma de la sesión."""
    global _TRADUCCIONES
    if _EN_ESPANOL:
        return texto
    if _TRADUCCIONES is None:
        try:
            from .en import EN
            _TRADUCCIONES = EN
        except ImportError:
            _TRADUCCIONES = {}
    return _TRADUCCIONES.get(texto, texto)
