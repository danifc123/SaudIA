"""Texto do laudo exportado: valores dos campos, troca dos marcadores {{campo}} e escape.

Funções puras, usadas pelos renderizadores de PDF e de Word. Os marcadores de página
({{pagina}} e {{total_paginas}}) são deixados no texto para cada formato resolver.
"""

import re
from collections.abc import Mapping
from xml.sax.saxutils import escape

from app.modules.templates.schemas.structure import (
    FIELD_REFERENCE,
    PAGE_MARKERS,
    TemplateStructure,
)

_LINE_BREAK = re.compile(r"\r\n|\r|\n")


def field_texts(structure: TemplateStructure, values: Mapping[str, str | None]) -> dict[str, str]:
    """Retorna o texto de cada campo: o valor do modelo (fixo) ou do laudo (variável).

    Campo variável sem valor fica como texto vazio. O valor do laudo nunca sobrepõe o fixo.
    """
    texts: dict[str, str] = {}
    for field in structure.fields:
        raw = field.value if field.kind == "fixed" else values.get(field.id)
        texts[field.id] = raw or ""
    return texts


def fill_text(text: str, texts: Mapping[str, str]) -> str:
    """Troca cada {{campo}} pelo texto do campo, em uma única passada.

    Um valor que contenha outro marcador não é expandido. Os marcadores de página ficam como estão.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        return match.group(0) if name in PAGE_MARKERS else texts.get(name, "")

    return FIELD_REFERENCE.sub(replace, text)


def fill_page_markers(text: str, *, page: int, total: int) -> str:
    """Troca {{pagina}} e {{total_paginas}} pelo número da página e pelo total de páginas."""
    numbers = {"pagina": str(page), "total_paginas": str(total)}

    def replace(match: re.Match[str]) -> str:
        return numbers.get(match.group(1), match.group(0))

    return FIELD_REFERENCE.sub(replace, text)


def split_page_markers(text: str) -> list[tuple[str, str]]:
    """Separa o texto em partes `("text", trecho)` e `("marker", "pagina"|"total_paginas")`.

    Usado pelo Word, que troca os marcadores por campos de número de página.
    """
    parts: list[tuple[str, str]] = []
    position = 0
    for match in FIELD_REFERENCE.finditer(text):
        if match.group(1) not in PAGE_MARKERS:
            continue
        if match.start() > position:
            parts.append(("text", text[position : match.start()]))
        parts.append(("marker", match.group(1)))
        position = match.end()
    if position < len(text) or not parts:
        parts.append(("text", text[position:]))
    return parts


def split_lines(text: str) -> list[str]:
    """Separa o texto nas quebras de linha (sempre devolve ao menos uma linha)."""
    return _LINE_BREAK.split(text)


def escape_markup(text: str) -> str:
    """Escapa `&`, `<` e `>`, para o texto entrar no mini-HTML do reportlab como texto literal."""
    return escape(text)
