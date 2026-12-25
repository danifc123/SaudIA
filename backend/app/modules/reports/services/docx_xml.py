"""Ajustes de XML do Word que o python-docx não expõe: bordas, fundo, margens e campos de página.

Cada função insere o elemento na posição que o esquema do Word exige, para o arquivo abrir sem
reparo no Word.
"""

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from app.modules.templates.schemas.structure import ALL_SIDES, Border

_PARAGRAPH_SIDES = ("top", "left", "bottom", "right")  # ordem exigida pelo esquema
_TABLE_EDGES = ("top", "left", "bottom", "right", "insideH", "insideV")
MAX_BORDER_SPACE_PT = 31


# region Parágrafo
def set_paragraph_box(
    paragraph: Paragraph,
    *,
    border: Border | None,
    background: str | None,
    padding_pt: float,
) -> None:
    """Aplica fundo, borda por lado e preenchimento ao parágrafo.

    Sem borda mas com fundo e preenchimento, usa uma borda da cor do fundo: o Word só estende o
    fundo até a área do preenchimento quando há borda.
    """
    if background and padding_pt and border is None:
        border = Border(color=background, width_pt=0.25)
    properties = paragraph._p.get_or_add_pPr()  # noqa: SLF001
    if border is not None:
        properties.append(_paragraph_borders(border, padding_pt))
    if background:
        properties.append(shading(background))


def set_paragraph_bottom_rule(paragraph: Paragraph, *, color: str, width_pt: float) -> None:
    """Desenha a linha divisória como borda inferior do parágrafo."""
    borders = OxmlElement("w:pBdr")
    borders.append(_border_element("bottom", color, width_pt, space_pt=1))
    paragraph._p.get_or_add_pPr().append(borders)  # noqa: SLF001


def _paragraph_borders(border: Border, padding_pt: float) -> BaseOxmlElement:
    """Cria `w:pBdr` com os lados pedidos, na ordem do esquema."""
    container = OxmlElement("w:pBdr")
    space = min(round(padding_pt), MAX_BORDER_SPACE_PT)
    for side in _PARAGRAPH_SIDES:
        if side in border.sides:
            container.append(_border_element(side, border.color, border.width_pt, space))
    return container


# endregion


# region Tabela e célula
def set_table_borders(table: Table, *, outer: Border | None, grid: Border | None) -> None:
    """Define as bordas da tabela: a grade (linhas internas e externas) e a borda externa."""
    if outer is None and grid is None:
        return
    container = OxmlElement("w:tblBorders")
    for edge in _TABLE_EDGES:
        border = _table_edge_border(edge, outer, grid)
        if border is not None:
            container.append(_border_element(edge, border.color, border.width_pt, space_pt=0))
    table._tbl.tblPr.insert_element_before(  # noqa: SLF001
        container, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption"
    )


def set_table_cell_margins(
    table: Table, *, top_pt: float, right_pt: float, bottom_pt: float, left_pt: float
) -> None:
    """Define o preenchimento padrão das células da tabela, em pontos."""
    container = OxmlElement("w:tblCellMar")
    for name, value in (
        ("top", top_pt),
        ("left", left_pt),
        ("bottom", bottom_pt),
        ("right", right_pt),
    ):
        margin = OxmlElement(f"w:{name}")
        margin.set(qn("w:w"), str(round(value * 20)))
        margin.set(qn("w:type"), "dxa")
        container.append(margin)
    table._tbl.tblPr.insert_element_before(container, "w:tblLook", "w:tblCaption")  # noqa: SLF001


def shade_cell(cell: _Cell, color: str) -> None:
    """Pinta o fundo da célula, substituindo o fundo anterior."""
    properties = cell._tc.get_or_add_tcPr()  # noqa: SLF001
    for existing in properties.findall(qn("w:shd")):
        properties.remove(existing)
    properties.insert_element_before(
        shading(color),
        "w:noWrap",
        "w:tcMar",
        "w:textDirection",
        "w:tcFitText",
        "w:vAlign",
        "w:hideMark",
    )


def repeat_row_as_header(table: Table, index: int) -> None:
    """Marca a linha para repetir no topo de cada página em que a tabela continua."""
    table.rows[index]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))  # noqa: SLF001


def _table_edge_border(edge: str, outer: Border | None, grid: Border | None) -> Border | None:
    """Escolhe a borda de uma aresta: a externa vale nas arestas de fora, a grade em todas."""
    if edge in ALL_SIDES and outer is not None and edge in outer.sides:
        return outer
    return grid


# endregion


# region Campos de página
def add_page_field(paragraph: Paragraph, instruction: str, run_element: BaseOxmlElement) -> None:
    """Põe a corrida dentro de um campo simples do Word (`PAGE` ou `NUMPAGES`) no parágrafo."""
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), instruction)
    field.append(run_element)
    paragraph._p.append(field)  # noqa: SLF001


# endregion


def shading(color: str) -> BaseOxmlElement:
    """Cria o elemento de fundo (`w:shd`) com a cor hexadecimal (com ou sem `#`)."""
    element = OxmlElement("w:shd")
    element.set(qn("w:val"), "clear")
    element.set(qn("w:color"), "auto")
    element.set(qn("w:fill"), color.lstrip("#").upper())
    return element


def _border_element(side: str, color: str, width_pt: float, space_pt: float) -> BaseOxmlElement:
    """Cria o elemento de borda de um lado (`w:sz` é em oitavos de ponto)."""
    element = OxmlElement(f"w:{side}")
    element.set(qn("w:val"), "single")
    element.set(qn("w:sz"), str(round(width_pt * 8)))
    element.set(qn("w:space"), str(round(space_pt)))
    element.set(qn("w:color"), color.lstrip("#").upper())
    return element
