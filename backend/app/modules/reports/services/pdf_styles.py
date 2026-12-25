"""Estilos do renderizador de PDF: constantes, fonte resolvida e comandos de estilo de tabela.

Funções puras que traduzem as propriedades visuais do modelo (cor, borda, largura) para os
comandos do reportlab.
"""

from dataclasses import dataclass
from typing import Any

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.units import mm

from app.modules.reports.services.export_layout import CELL_PADDING_X_PT, CELL_PADDING_Y_PT
from app.modules.templates.schemas.structure import Border, TableBlock

LEADING_FACTOR = 1.25
ALIGNMENTS = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}


IMAGE_ALIGN = {"left": "LEFT", "center": "CENTER", "right": "RIGHT", "justify": "LEFT"}
BORDER_COMMANDS = {
    "top": "LINEABOVE",
    "right": "LINEAFTER",
    "bottom": "LINEBELOW",
    "left": "LINEBEFORE",
}


def border_commands(border: Border) -> list[tuple[Any, ...]]:
    """Converte a borda do modelo em comandos de linha de tabela, um por lado."""
    return [
        (BORDER_COMMANDS[side], (0, 0), (-1, -1), border.width_pt, HexColor(border.color))
        for side in border.sides
    ]


def table_commands(block: TableBlock, rows: int) -> list[tuple[Any, ...]]:
    """Monta o estilo da tabela: preenchimento, fundo, cabeçalho, listras, grade e borda externa."""
    padding = None if block.padding_mm is None else block.padding_mm * mm
    horizontal = CELL_PADDING_X_PT if padding is None else padding
    vertical = CELL_PADDING_Y_PT if padding is None else padding
    commands: list[tuple[Any, ...]] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), horizontal),
        ("RIGHTPADDING", (0, 0), (-1, -1), horizontal),
        ("TOPPADDING", (0, 0), (-1, -1), vertical),
        ("BOTTOMPADDING", (0, 0), (-1, -1), vertical),
    ]
    if block.background:
        commands.append(("BACKGROUND", (0, 0), (-1, -1), HexColor(block.background)))
    if block.stripe_fill:
        commands.extend(
            ("BACKGROUND", (0, row), (-1, row), HexColor(block.stripe_fill))
            for row in range(2, rows, 2)
        )
    if block.header_fill:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), HexColor(block.header_fill)))
    if block.grid:
        commands.append(("GRID", (0, 0), (-1, -1), block.grid.width_pt, HexColor(block.grid.color)))
    if block.border:
        commands.extend(outer_border_commands(block.border))
    return commands


def outer_border_commands(border: Border) -> list[tuple[Any, ...]]:
    """Converte a borda do bloco nas linhas externas da tabela (uma por lado)."""
    edges = {
        "top": ("LINEABOVE", (0, 0), (-1, 0)),
        "right": ("LINEAFTER", (-1, 0), (-1, -1)),
        "bottom": ("LINEBELOW", (0, -1), (-1, -1)),
        "left": ("LINEBEFORE", (0, 0), (0, -1)),
    }
    return [
        (name, start, stop, border.width_pt, HexColor(border.color))
        for name, start, stop in (edges[side] for side in border.sides)
    ]


@dataclass(frozen=True)
class ResolvedFont:
    """Fonte resolvida para o reportlab: nome do registro, tamanho em pt, negrito e cor."""

    pdf_name: str
    size: float
    bold: bool = False
    color: str = "#000000"
