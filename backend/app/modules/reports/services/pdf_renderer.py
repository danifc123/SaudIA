"""Renderizador de PDF do laudo: traduz a estrutura do modelo em páginas com o Platypus.

O PDF é o formato de fidelidade: página, margens, estilos, espaçamentos e fontes do modelo, com as
fontes livres embutidas. É uma função pura (sem banco nem rede): recebe a estrutura, os valores dos
campos e os bytes das imagens e devolve os bytes do PDF.
"""

import io
import logging
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, LETTER, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    HRFlowable,
    Image,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.reports.services.export_fonts import pdf_font_name
from app.modules.reports.services.export_layout import (
    DEFAULT_DIVIDER_PT,
    DEFAULT_FONT_SIZE_PT,
    DEFAULT_SPACE_AFTER_MM,
    HEADING_SIZES_PT,
    IMAGE_UNREADABLE_LOG,
    ROW_GUTTER_PT,
    split_width,
)
from app.modules.reports.services.export_text import (
    escape_markup,
    field_texts,
    fill_page_markers,
    fill_text,
    split_lines,
    split_page_markers,
)
from app.modules.reports.services.pdf_styles import (
    ALIGNMENTS,
    IMAGE_ALIGN,
    LEADING_FACTOR,
    ResolvedFont,
    border_commands,
    table_commands,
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


def render_pdf(
    structure: TemplateStructure,
    values: Mapping[str, str | None],
    images: Mapping[uuid.UUID, bytes],
) -> bytes:
    """Gera o PDF do laudo. Retorna os bytes do arquivo."""
    return _PdfRenderer(structure, field_texts(structure, values), images).build()


logger = logging.getLogger("saudia.reports")


class _PdfRenderer:
    """Monta um documento Platypus a partir da estrutura (uma instância por exportação)."""

    def __init__(
        self,
        structure: TemplateStructure,
        texts: Mapping[str, str],
        images: Mapping[uuid.UUID, bytes],
    ) -> None:
        self._structure = structure
        self._texts = texts
        self._images = images
        page = structure.page
        size = A4 if page.size == "A4" else LETTER
        self._page_size: tuple[float, float] = (
            landscape(size) if page.orientation == "landscape" else size
        )
        self._margins = page.margins_mm
        self._page_numbers: tuple[int, int] | None = None  # (página, total) no cabeçalho e rodapé

    # region Montagem
    def build(self) -> bytes:
        """Monta o documento e devolve os bytes do PDF.

        Se o cabeçalho ou o rodapé usa o total de páginas, monta duas vezes: a primeira só conta
        as páginas e a segunda já sabe o total.
        """
        data, pages = self._build(total=1)
        if self._uses_total_pages():
            data, _ = self._build(total=pages)
        return data

    def _build(self, *, total: int) -> tuple[bytes, int]:
        """Monta o documento com o total de páginas dado. Retorna os bytes e o número de páginas."""
        buffer = io.BytesIO()
        document = BaseDocTemplate(
            buffer,
            pagesize=self._page_size,
            leftMargin=self._margins.left * mm,
            rightMargin=self._margins.right * mm,
            topMargin=self._margins.top * mm,
            bottomMargin=self._margins.bottom * mm,
            title="Laudo",
            author="",
            subject="",
            creator="SaudIA",
            producer="SaudIA",
        )
        page = self._structure.page
        header_height = self._chrome_height(page.header, total)
        footer_height = self._chrome_height(page.footer, total)
        later_header = header_height if page.header_pages == "all" else 0.0

        def draw_first(canvas: Any, doc: Any) -> None:
            self._draw_chrome(
                canvas, doc.page, total, header=True, heights=(header_height, footer_height)
            )

        def draw_later(canvas: Any, doc: Any) -> None:
            show = page.header_pages == "all"
            self._draw_chrome(
                canvas, doc.page, total, header=show, heights=(header_height, footer_height)
            )

        document.addPageTemplates(
            [
                PageTemplate(
                    id="first",
                    frames=[self._body_frame(header_height, footer_height)],
                    onPage=draw_first,
                ),
                PageTemplate(
                    id="later",
                    frames=[self._body_frame(later_header, footer_height)],
                    onPage=draw_later,
                ),
            ]
        )
        body = self._flowables(self._structure.blocks, self._content_width())
        document.build([NextPageTemplate("later"), *(body or [Spacer(1, 1)])])
        return buffer.getvalue(), int(document.page)

    def _body_frame(self, header_height: float, footer_height: float) -> Frame:
        """Cria a área do corpo: o que sobra da página sem as margens, o cabeçalho e o rodapé."""
        bottom = self._margins.bottom * mm + footer_height
        top = self._page_size[1] - self._margins.top * mm - header_height
        return Frame(
            self._margins.left * mm,
            bottom,
            self._content_width(),
            top - bottom,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )

    def _content_width(self) -> float:
        """Largura útil da página, em pontos."""
        return float(self._page_size[0] - (self._margins.left + self._margins.right) * mm)

    # endregion

    # region Cabeçalho e rodapé
    def _uses_total_pages(self) -> bool:
        """Indica se o cabeçalho ou o rodapé mostra o total de páginas."""
        page = self._structure.page
        return any(
            marker == "total_paginas"
            for text in _texts([*page.header, *page.footer])
            for kind, marker in split_page_markers(text)
            if kind == "marker"
        )

    def _chrome_flowables(
        self, blocks: Sequence[AnyBlock], number: int, total: int
    ) -> list[Flowable]:
        """Converte os blocos do cabeçalho ou do rodapé, com os marcadores da página resolvidos."""
        self._page_numbers = (number, total)
        try:
            return self._flowables(blocks, self._content_width())
        finally:
            self._page_numbers = None

    def _chrome_height(self, blocks: Sequence[AnyBlock], total: int) -> float:
        """Mede a altura que o cabeçalho ou o rodapé ocupa (a mesma em todas as páginas)."""
        width = self._content_width()
        flowables = self._chrome_flowables(blocks, 1, total)
        return float(sum(flowable.wrap(width, 100000)[1] for flowable in flowables))

    def _draw_chrome(
        self, canvas: Any, number: int, total: int, *, header: bool, heights: tuple[float, float]
    ) -> None:
        """Desenha o cabeçalho (se pedido) e o rodapé da página no canvas."""
        page = self._structure.page
        header_height, footer_height = heights
        if header and page.header:
            top = self._page_size[1] - self._margins.top * mm
            self._draw_frame(
                canvas,
                self._chrome_flowables(page.header, number, total),
                top - header_height,
                header_height,
            )
        if page.footer:
            self._draw_frame(
                canvas,
                self._chrome_flowables(page.footer, number, total),
                self._margins.bottom * mm,
                footer_height,
            )

    def _draw_frame(
        self, canvas: Any, flowables: list[Flowable], bottom: float, height: float
    ) -> None:
        """Desenha os flowables numa área sem margem interna, da base `bottom` com `height`."""
        frame = Frame(
            self._margins.left * mm,
            bottom,
            self._content_width(),
            height + 1,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        frame.addFromList(flowables, canvas)

    # endregion

    # region Blocos
    def _flowables(self, blocks: Sequence[AnyBlock], width: float) -> list[Flowable]:
        """Converte os blocos em flowables, na ordem da estrutura."""
        result: list[Flowable] = []
        for block in blocks:
            result.extend(self._block(block, width))
        return result

    def _block(self, block: AnyBlock, width: float) -> list[Flowable]:
        """Converte um bloco em flowables com o espaçamento antes e depois."""
        core: Flowable
        if isinstance(block, HeadingBlock | TextBlock):
            core = self._paragraph(block)
        elif isinstance(block, DividerBlock):
            core = self._divider(block)
        elif isinstance(block, ImageBlock):
            core = self._image(block, width)
        elif isinstance(block, RowBlock):
            core = self._row(block, width)
        elif isinstance(block, TableBlock):
            return self._spaced(block, self._table(block, width))
        else:
            return []
        return self._spaced(block, [self._boxed(block, core, width)])

    def _divider(self, block: DividerBlock) -> Flowable:
        """Cria a linha divisória, com a cor e a espessura do modelo (padrão: preta, 0,5 pt)."""
        return HRFlowable(
            width="100%",
            thickness=block.thickness_pt or DEFAULT_DIVIDER_PT,
            color=HexColor(block.color or "#000000"),
            spaceBefore=0,
            spaceAfter=0,
        )

    def _boxed(self, block: AnyBlock, content: Flowable, width: float) -> Flowable:
        """Embrulha o conteúdo numa tabela de uma célula quando o bloco tem fundo, borda ou padding.

        O parágrafo do reportlab não aceita borda por lado; a tabela aceita.
        """
        if not (block.background or block.border or block.padding_mm):
            return content
        padding = (block.padding_mm or 0) * mm
        commands: list[tuple[Any, ...]] = [
            ("LEFTPADDING", (0, 0), (-1, -1), padding),
            ("RIGHTPADDING", (0, 0), (-1, -1), padding),
            ("TOPPADDING", (0, 0), (-1, -1), padding),
            ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
        ]
        if block.background:
            commands.append(("BACKGROUND", (0, 0), (-1, -1), HexColor(block.background)))
        if block.border:
            commands.extend(border_commands(block.border))
        return Table([[content]], colWidths=[width], style=TableStyle(commands))

    def _spaced(self, block: AnyBlock, content: list[Flowable]) -> list[Flowable]:
        """Cerca o conteúdo com o espaço antes e depois do bloco (padrão: 0 e 2 mm)."""
        before = block.space_before_mm or 0
        after = DEFAULT_SPACE_AFTER_MM if block.space_after_mm is None else block.space_after_mm
        result: list[Flowable] = []
        if before:
            result.append(Spacer(1, before * mm))
        result.extend(content)
        if after:
            result.append(Spacer(1, after * mm))
        return result

    def _image(self, block: ImageBlock, width: float) -> Flowable:
        """Cria a imagem do bloco no tamanho declarado (reduzida se passar da largura útil).

        Sem arquivo, sem cópia ou com bytes ilegíveis, reserva em branco o espaço do bloco.
        """
        scale = min(1.0, width / (block.width_mm * mm))
        size = (block.width_mm * mm * scale, block.height_mm * mm * scale)
        data = self._images.get(block.asset_id) if block.asset_id else None
        if data is not None:
            try:
                image = Image(io.BytesIO(data), width=size[0], height=size[1])
                image.hAlign = IMAGE_ALIGN[block.align]
                return image
            except OSError:  # bytes que o reportlab não lê: o bloco vira espaço em branco
                logger.warning(IMAGE_UNREADABLE_LOG, block.asset_id)
        spacer = Spacer(size[0], size[1])
        spacer.hAlign = IMAGE_ALIGN[block.align]
        return spacer

    def _row(self, block: RowBlock, width: float) -> Flowable:
        """Cria a linha de 2 ou 3 células lado a lado, com larguras proporcionais aos pesos."""
        widths = split_width(width, [cell.weight for cell in block.cells])
        last = len(block.cells) - 1
        contents = [
            self._flowables(cell.blocks, cell_width - (0 if i == last else ROW_GUTTER_PT))
            for i, (cell, cell_width) in enumerate(zip(block.cells, widths, strict=True))
        ]
        commands: list[tuple[Any, ...]] = [
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), ROW_GUTTER_PT),
            ("RIGHTPADDING", (last, 0), (last, 0), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]
        for index, cell in enumerate(block.cells):
            commands.append(("VALIGN", (index, 0), (index, 0), cell.valign.upper()))
        return Table([contents], colWidths=widths, style=TableStyle(commands), hAlign="LEFT")

    def _table(self, block: TableBlock, width: float) -> list[Flowable]:
        """Cria a tabela estilizada (cabeçalho repetido ao quebrar de página)."""
        count = len(block.columns)
        if count == 0:
            return []
        widths = split_width(width, block.column_weights or [1] * count)
        aligns = block.column_align or ["left"] * count
        body = self._font(block.font, ResolvedFont("", DEFAULT_FONT_SIZE_PT))
        head = self._font(block.header_font, ResolvedFont("", body.size, bold=True))
        data = [
            [
                self._cell(text, head, align)
                for text, align in zip(block.columns, aligns, strict=True)
            ]
        ]
        for row in block.rows:
            padded = (row + [""] * count)[:count]
            data.append(
                [self._cell(text, body, align) for text, align in zip(padded, aligns, strict=True)]
            )
        table = Table(
            data,
            colWidths=widths,
            style=TableStyle(table_commands(block, len(data))),
            repeatRows=1,
            hAlign="LEFT",
        )
        return [table]

    def _cell(self, text: str, font: "ResolvedFont", align: str) -> Paragraph:
        """Cria o parágrafo de uma célula de tabela, com os campos preenchidos."""
        markup = "<br/>".join(escape_markup(line) for line in split_lines(self._fill(text)))
        style = ParagraphStyle(
            "cell",
            fontName=font.pdf_name,
            fontSize=font.size,
            leading=font.size * LEADING_FACTOR,
            textColor=HexColor(font.color),
            alignment=ALIGNMENTS[align],
        )
        return Paragraph(markup, style)

    def _fill(self, text: str) -> str:
        """Preenche os campos e, no cabeçalho e no rodapé, o número da página e o total."""
        filled = fill_text(text, self._texts)
        if self._page_numbers is None:
            return filled
        number, total = self._page_numbers
        return fill_page_markers(filled, page=number, total=total)

    def _paragraph(self, block: HeadingBlock | TextBlock) -> Paragraph:
        """Cria o parágrafo do bloco, com o texto dos campos escapado como texto literal."""
        text = self._fill(block.text)
        markup = "<br/>".join(escape_markup(line) for line in split_lines(text))
        return Paragraph(markup, self._style(block))

    def _style(self, block: HeadingBlock | TextBlock) -> ParagraphStyle:
        """Monta o estilo de parágrafo: fonte nomeada do bloco (ou padrão do tipo) e alinhamento."""
        if isinstance(block, HeadingBlock):
            default = ResolvedFont("", HEADING_SIZES_PT[block.level], bold=True)
        else:
            default = ResolvedFont("", DEFAULT_FONT_SIZE_PT, bold=False)
        font = self._font(block.font, default)
        return ParagraphStyle(
            block.id,
            fontName=font.pdf_name,
            fontSize=font.size,
            leading=font.size * LEADING_FACTOR,
            textColor=HexColor(font.color),
            alignment=ALIGNMENTS[block.align],
        )

    def _font(self, font_id: str | None, default: "ResolvedFont") -> "ResolvedFont":
        """Resolve o estilo de fonte nomeado do modelo; sem ele, devolve o padrão informado."""
        named = self._structure.styles.fonts.get(font_id) if font_id else None
        if named is None:
            return ResolvedFont(
                pdf_font_name(None, bold=default.bold), default.size, bold=default.bold
            )
        return ResolvedFont(
            pdf_font_name(named.family, bold=named.bold, italic=named.italic),
            named.size_pt,
            bold=named.bold,
            color=named.color,
        )

    # endregion


def _texts(blocks: Sequence[AnyBlock]) -> list[str]:
    """Reúne os textos dos blocos (títulos, textos, células de tabela e de linha)."""
    texts: list[str] = []
    for block in blocks:
        if isinstance(block, TextBlock | HeadingBlock):
            texts.append(block.text)
        elif isinstance(block, TableBlock):
            texts.extend(block.columns)
            texts.extend(cell for row in block.rows for cell in row)
        elif isinstance(block, RowBlock):
            texts.extend(_texts([inner for cell in block.cells for inner in cell.blocks]))
    return texts
