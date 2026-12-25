"""Renderizador de Word do laudo: traduz a estrutura do modelo em um `.docx` editável.

O Word usa os recursos nativos dele (parágrafos, tabelas, cabeçalho e rodapé do documento), então a
profissional pode editar o texto. O nome da fonte do modelo é gravado como está: o `.docx` guarda o
nome, não o arquivo. É uma função pura (sem banco nem rede).
"""

import io
import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from docx import Document
from docx.blkcntnr import BlockItemContainer
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.image.exceptions import (
    InvalidImageStreamError,
    UnexpectedEndOfFileError,
    UnrecognizedImageError,
)
from docx.shared import Mm, Pt, RGBColor
from docx.table import Table, _Cell
from docx.text.font import Font
from docx.text.paragraph import Paragraph

from app.modules.reports.services import docx_xml
from app.modules.reports.services.export_layout import (
    CELL_PADDING_X_PT,
    CELL_PADDING_Y_PT,
    DEFAULT_DIVIDER_PT,
    DEFAULT_FONT_SIZE_PT,
    DEFAULT_SPACE_AFTER_MM,
    HEADING_SIZES_PT,
    IMAGE_UNREADABLE_LOG,
    ROW_GUTTER_PT,
    split_width,
)
from app.modules.reports.services.export_text import (
    field_texts,
    fill_text,
    split_lines,
    split_page_markers,
)
from app.modules.templates.schemas.structure import (
    AnyBlock,
    DividerBlock,
    HeadingBlock,
    ImageBlock,
    RowBlock,
    TableBlock,
    TemplateStructure,
    TextBlock,
)

logger = logging.getLogger("saudia.reports")

DEFAULT_FONT = "Calibri"
_UNREADABLE_IMAGE = (
    OSError,
    ValueError,
    InvalidImageStreamError,
    UnexpectedEndOfFileError,
    UnrecognizedImageError,
)
PAGE_SIZES_MM = {"A4": (210.0, 297.0), "Letter": (215.9, 279.4)}
ALIGNMENTS = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}
VERTICAL = {
    "top": WD_ALIGN_VERTICAL.TOP,
    "middle": WD_ALIGN_VERTICAL.CENTER,
    "bottom": WD_ALIGN_VERTICAL.BOTTOM,
}
FIELDS = {"pagina": "PAGE", "total_paginas": "NUMPAGES"}


@dataclass(frozen=True)
class _Font:
    """Fonte resolvida do bloco: nome como no modelo, tamanho, estilo e cor."""

    name: str
    size: float
    bold: bool | None = None
    italic: bool | None = None
    color: str | None = None


def render_docx(
    structure: TemplateStructure,
    values: Mapping[str, str | None],
    images: Mapping[uuid.UUID, bytes],
) -> bytes:
    """Gera o Word do laudo. Retorna os bytes do arquivo `.docx`."""
    return _DocxRenderer(structure, field_texts(structure, values), images).build()


class _DocxRenderer:
    """Monta um documento do python-docx a partir da estrutura (uma instância por exportação)."""

    def __init__(
        self,
        structure: TemplateStructure,
        texts: Mapping[str, str],
        images: Mapping[uuid.UUID, bytes],
    ) -> None:
        self._structure = structure
        self._texts = texts
        self._images = images
        self._document = Document()
        margins = structure.page.margins_mm
        width, _ = PAGE_SIZES_MM[structure.page.size]
        if structure.page.orientation == "landscape":
            width = PAGE_SIZES_MM[structure.page.size][1]
        self._content_mm = width - margins.left - margins.right

    # region Montagem
    def build(self) -> bytes:
        """Monta o documento e devolve os bytes do `.docx`."""
        self._set_metadata()
        self._set_default_style()
        self._set_page()
        self._write_blocks(self._document._body, self._structure.blocks, self._content_mm)  # noqa: SLF001
        self._write_page_chrome()
        buffer = io.BytesIO()
        self._document.save(buffer)
        return buffer.getvalue()

    def _set_metadata(self) -> None:
        """Limpa os metadados do modelo padrão do python-docx (autor e programa)."""
        properties = self._document.core_properties
        properties.author = ""
        properties.last_modified_by = ""
        properties.comments = ""
        properties.title = "Laudo"

    def _set_default_style(self) -> None:
        """Define o estilo Normal (Calibri 11, sem espaçamento próprio) para o texto sem fonte."""
        style = self._document.styles["Normal"]
        style.font.name = DEFAULT_FONT
        style.font.size = Pt(DEFAULT_FONT_SIZE_PT)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.line_spacing = 1.0

    def _set_page(self) -> None:
        """Aplica o tamanho, a orientação e as margens do modelo à seção do documento."""
        page = self._structure.page
        width, height = PAGE_SIZES_MM[page.size]
        section = self._document.sections[0]
        if page.orientation == "landscape":
            width, height = height, width
            section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = Mm(width), Mm(height)
        section.left_margin = Mm(page.margins_mm.left)
        section.right_margin = Mm(page.margins_mm.right)
        section.top_margin = Mm(page.margins_mm.top)
        section.bottom_margin = Mm(page.margins_mm.bottom)

    # endregion

    # region Cabeçalho e rodapé
    def _write_page_chrome(self) -> None:
        """Escreve o cabeçalho e o rodapé na seção do documento (e na 1ª página, se pedido)."""
        page = self._structure.page
        section = self._document.sections[0]
        first_only = page.header_pages == "first" and bool(page.header)
        section.different_first_page_header_footer = first_only
        if page.header:
            header = section.first_page_header if first_only else section.header
            self._write_chrome(header, page.header)
        if page.footer:
            self._write_chrome(section.footer, page.footer)
            if first_only:
                self._write_chrome(section.first_page_footer, page.footer)

    def _write_chrome(self, container: BlockItemContainer, blocks: Sequence[AnyBlock]) -> None:
        """Escreve os blocos num cabeçalho ou rodapé, que sempre termina em um parágrafo."""
        self._write_blocks(container, blocks, self._content_mm)
        _drop_initial_paragraph(container)
        if _ends_with_table(container):
            container.add_paragraph()

    # endregion

    # region Blocos
    def _write_blocks(
        self, container: BlockItemContainer, blocks: Sequence[AnyBlock], width_mm: float
    ) -> None:
        """Escreve os blocos no contêiner (corpo, célula, cabeçalho ou rodapé), em ordem."""
        for block in blocks:
            if isinstance(block, HeadingBlock | TextBlock):
                self._write_text(container, block)
            elif isinstance(block, DividerBlock):
                self._write_divider(container, block)
            elif isinstance(block, ImageBlock):
                self._write_image(container, block, width_mm)
            elif isinstance(block, TableBlock):
                self._write_table(container, block, width_mm)
            elif isinstance(block, RowBlock):
                self._write_row(container, block, width_mm)

    def _write_text(self, container: BlockItemContainer, block: HeadingBlock | TextBlock) -> None:
        """Escreve um título ou parágrafo com a fonte, o alinhamento, o espaçamento e o quadro."""
        paragraph = container.add_paragraph()
        _apply_box(paragraph, block)
        _apply_spacing(paragraph, block)
        paragraph.alignment = ALIGNMENTS[block.align]
        self._write_runs(paragraph, block.text, self._text_font(block))

    def _write_divider(self, container: BlockItemContainer, block: DividerBlock) -> None:
        """Escreve a linha divisória: um parágrafo mínimo com borda inferior."""
        paragraph = container.add_paragraph()
        docx_xml.set_paragraph_bottom_rule(
            paragraph,
            color=block.color or "#000000",
            width_pt=block.thickness_pt or DEFAULT_DIVIDER_PT,
        )
        _apply_spacing(paragraph, block)
        paragraph.paragraph_format.line_spacing = Pt(2)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY

    def _write_image(
        self, container: BlockItemContainer, block: ImageBlock, width_mm: float
    ) -> None:
        """Escreve a imagem no tamanho do bloco; sem arquivo, reserva o espaço em branco."""
        scale = min(1.0, width_mm / block.width_mm)
        size = (Mm(block.width_mm * scale), Mm(block.height_mm * scale))
        paragraph = container.add_paragraph()
        _apply_spacing(paragraph, block)
        paragraph.alignment = ALIGNMENTS[block.align]
        data = self._images.get(block.asset_id) if block.asset_id else None
        if data is not None:
            try:
                paragraph.add_run().add_picture(io.BytesIO(data), width=size[0], height=size[1])
                return
            except _UNREADABLE_IMAGE:  # bytes que o Word não lê: o bloco vira espaço em branco
                logger.warning(IMAGE_UNREADABLE_LOG, block.asset_id)
        paragraph.paragraph_format.line_spacing = size[1]
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY

    def _write_table(
        self, container: BlockItemContainer, block: TableBlock, width_mm: float
    ) -> None:
        """Escreve a tabela do Word: cabeçalho repetido, listras, grade, larguras e alinhamentos."""
        count = len(block.columns)
        if count == 0:
            return
        table = container.add_table(1 + len(block.rows), count, Mm(width_mm))
        _set_widths(table, split_width(width_mm, block.column_weights or [1] * count))
        padding = None if block.padding_mm is None else block.padding_mm * 72 / 25.4
        pad_x = CELL_PADDING_X_PT if padding is None else padding
        pad_y = CELL_PADDING_Y_PT if padding is None else padding
        docx_xml.set_table_cell_margins(
            table, top_pt=pad_y, right_pt=pad_x, bottom_pt=pad_y, left_pt=pad_x
        )
        docx_xml.set_table_borders(table, outer=block.border, grid=block.grid)
        aligns = block.column_align or ["left"] * count
        body = self._font_of(block.font, _Font(DEFAULT_FONT, DEFAULT_FONT_SIZE_PT))
        head = self._font_of(block.header_font, _Font(DEFAULT_FONT, body.size, bold=True))
        for index, text in enumerate(block.columns):
            self._write_cell(table.cell(0, index), text, head, aligns[index])
        for row_index, row in enumerate(block.rows, start=1):
            padded = (row + [""] * count)[:count]
            for index, text in enumerate(padded):
                self._write_cell(table.cell(row_index, index), text, body, aligns[index])
        _paint_table(table, block)
        docx_xml.repeat_row_as_header(table, 0)
        _space_around(container, block)

    def _write_row(self, container: BlockItemContainer, block: RowBlock, width_mm: float) -> None:
        """Escreve a linha de células lado a lado como uma tabela do Word sem grade."""
        count = len(block.cells)
        table = container.add_table(1, count, Mm(width_mm))
        widths = split_width(width_mm, [cell.weight for cell in block.cells])
        _set_widths(table, widths)
        docx_xml.set_table_cell_margins(
            table, top_pt=0, right_pt=ROW_GUTTER_PT, bottom_pt=0, left_pt=0
        )
        for cell, model, cell_width in zip(table.rows[0].cells, block.cells, widths, strict=True):
            cell.vertical_alignment = VERTICAL[model.valign]
            self._write_blocks(cell, model.blocks, cell_width)
            _drop_initial_paragraph(cell)
        _space_around(container, block)

    def _write_cell(self, cell: _Cell, text: str, font: _Font, align: str) -> None:
        """Escreve o texto de uma célula de tabela no primeiro parágrafo dela."""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = ALIGNMENTS[align]
        self._write_runs(paragraph, text, font)

    # endregion

    # region Texto
    def _write_runs(self, paragraph: Paragraph, text: str, font: _Font) -> None:
        """Escreve o texto (com campos preenchidos) em corridas; marcadores viram campos do Word."""
        lines = split_lines(fill_text(text, self._texts))
        for index, line in enumerate(lines):
            for kind, value in split_page_markers(line):
                run = paragraph.add_run()
                if kind == "text":
                    run.add_text(value)
                    _apply_font(run.font, font)
                else:
                    run.add_text("1")
                    _apply_font(run.font, font)
                    docx_xml.add_page_field(paragraph, FIELDS[value], run._r)  # noqa: SLF001
            if index < len(lines) - 1:
                paragraph.add_run().add_break()

    def _text_font(self, block: HeadingBlock | TextBlock) -> _Font:
        """Resolve a fonte do bloco: a nomeada no modelo ou o padrão do tipo do bloco."""
        if isinstance(block, HeadingBlock):
            default = _Font(DEFAULT_FONT, HEADING_SIZES_PT[block.level], bold=True)
        else:
            default = _Font(DEFAULT_FONT, DEFAULT_FONT_SIZE_PT)
        return self._font_of(block.font, default)

    def _font_of(self, font_id: str | None, default: _Font) -> _Font:
        """Resolve o estilo de fonte nomeado do modelo; sem ele, devolve o padrão."""
        named = self._structure.styles.fonts.get(font_id) if font_id else None
        if named is None:
            return default
        return _Font(
            named.family, named.size_pt, named.bold or None, named.italic or None, named.color
        )

    # endregion


# region Funções auxiliares
def _apply_font(target: Font, font: _Font) -> None:
    """Aplica nome, tamanho, estilo e cor à fonte de uma corrida."""
    target.name = font.name
    target.size = Pt(font.size)
    target.bold = font.bold
    target.italic = font.italic
    if font.color:
        target.color.rgb = RGBColor.from_string(font.color.lstrip("#").upper())


def _apply_box(paragraph: Paragraph, block: AnyBlock) -> None:
    """Aplica fundo, borda e preenchimento do bloco ao parágrafo (o recuo mantém o texto dentro)."""
    padding_mm = block.padding_mm or 0
    if block.background or block.border or padding_mm:
        docx_xml.set_paragraph_box(
            paragraph,
            border=block.border,
            background=block.background,
            padding_pt=padding_mm * 72 / 25.4,
        )
    if padding_mm:
        paragraph.paragraph_format.left_indent = Mm(padding_mm)
        paragraph.paragraph_format.right_indent = Mm(padding_mm)


def _apply_spacing(paragraph: Paragraph, block: AnyBlock) -> None:
    """Aplica o espaço antes e depois do bloco (padrão: 0 e 2 mm)."""
    after = DEFAULT_SPACE_AFTER_MM if block.space_after_mm is None else block.space_after_mm
    paragraph.paragraph_format.space_before = Mm(block.space_before_mm or 0)
    paragraph.paragraph_format.space_after = Mm(after)


def _space_around(container: BlockItemContainer, block: AnyBlock) -> None:
    """Acrescenta o espaço do bloco depois de uma tabela (a tabela do Word não tem espaçamento)."""
    after = DEFAULT_SPACE_AFTER_MM if block.space_after_mm is None else block.space_after_mm
    spacer = container.add_paragraph()
    spacer.paragraph_format.space_before = Mm(0)
    spacer.paragraph_format.space_after = Mm(0)
    spacer.paragraph_format.line_spacing = Mm(after + (block.space_before_mm or 0))
    spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def _set_widths(table: Table, widths_mm: Sequence[float]) -> None:
    """Fixa a largura de cada coluna (na grade e em cada célula), sem ajuste automático."""
    table.autofit = False
    for column, width in zip(table.columns, widths_mm, strict=True):
        column.width = Mm(width)
        for cell in column.cells:
            cell.width = Mm(width)


def _paint_table(table: Table, block: TableBlock) -> None:
    """Pinta o fundo do bloco, as listras e o cabeçalho (cada camada cobre a anterior)."""
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            if block.background:
                docx_xml.shade_cell(cell, block.background)
            if block.stripe_fill and row_index >= 2 and row_index % 2 == 0:
                docx_xml.shade_cell(cell, block.stripe_fill)
            if block.header_fill and row_index == 0:
                docx_xml.shade_cell(cell, block.header_fill)


def _drop_initial_paragraph(container: BlockItemContainer) -> None:
    """Remove o parágrafo vazio que o Word cria no início de uma célula, cabeçalho ou rodapé."""
    content = container._element.xpath("./w:p | ./w:tbl")  # noqa: SLF001
    if (
        len(content) > 1
        and content[0].tag.endswith("}p")
        and not content[0].xpath(".//w:t | .//w:drawing")
    ):
        container._element.remove(content[0])  # noqa: SLF001


def _ends_with_table(container: BlockItemContainer) -> bool:
    """Indica se o último bloco do contêiner é uma tabela (o Word exige um parágrafo no fim)."""
    content = container._element.xpath("./w:p | ./w:tbl")  # noqa: SLF001
    return bool(content) and content[-1].tag.endswith("}tbl")


# endregion
