"""Fontes livres do exportador de PDF: mapeamento de nomes, arquivos e registro no reportlab.

O PDF embute fontes de métrica equivalente às da Microsoft (Carlito no lugar de Calibri e
Liberation no lugar de Arial, Times New Roman e Courier New). O Word não usa este módulo: ele
grava o nome da fonte do modelo como está.
"""

import re
from pathlib import Path
from threading import Lock

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONTS_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"
DEFAULT_FAMILY = "Carlito"

_ALIASES = {
    "calibri": "Carlito",
    "carlito": "Carlito",
    "arial": "LiberationSans",
    "helvetica": "LiberationSans",
    "liberation sans": "LiberationSans",
    "times new roman": "LiberationSerif",
    "times": "LiberationSerif",
    "georgia": "LiberationSerif",
    "liberation serif": "LiberationSerif",
    "courier new": "LiberationMono",
    "courier": "LiberationMono",
    "liberation mono": "LiberationMono",
}
_registered: set[str] = set()
_lock = Lock()


# region Consultas
def resolve_family(name: str | None) -> str:
    """Retorna a família livre equivalente ao nome da fonte do modelo (padrão: Carlito)."""
    key = re.sub(r"\s+", " ", (name or "").strip().lower())
    return _ALIASES.get(key, DEFAULT_FAMILY)


def font_file(family: str, *, bold: bool, italic: bool) -> Path:
    """Retorna o caminho do arquivo `.ttf` da família na variante pedida."""
    return FONTS_DIR / f"{family}-{_variant(bold, italic)}.ttf"


def pdf_font_name(name: str | None, *, bold: bool = False, italic: bool = False) -> str:
    """Registra (uma vez) a família equivalente ao nome dado e retorna o nome da variante.

    O nome retornado é o que o reportlab usa em estilos de parágrafo e de tabela.
    """
    family = resolve_family(name)
    _register(family)
    return f"{family}-{_variant(bold, italic)}"


# endregion


# region Privados
def _register(family: str) -> None:
    """Registra no reportlab as quatro variantes da família, uma única vez por processo."""
    with _lock:
        if family in _registered:
            return
        names = {}
        for bold in (False, True):
            for italic in (False, True):
                name = f"{family}-{_variant(bold, italic)}"
                path = font_file(family, bold=bold, italic=italic)
                pdfmetrics.registerFont(TTFont(name, str(path)))
                names[(bold, italic)] = name
        pdfmetrics.registerFontFamily(
            family,
            normal=names[(False, False)],
            bold=names[(True, False)],
            italic=names[(False, True)],
            boldItalic=names[(True, True)],
        )
        _registered.add(family)


def _variant(bold: bool, italic: bool) -> str:
    """Retorna o sufixo do arquivo: Regular, Bold, Italic ou BoldItalic."""
    if bold and italic:
        return "BoldItalic"
    return "Bold" if bold else "Italic" if italic else "Regular"


# endregion
