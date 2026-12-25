"""Estrutura versionada do modelo de laudo: página, estilos, blocos e campos fixos/variáveis.

É o formato único usado pela extração por IA, pela revisão e, depois, pela geração do laudo.
"""

import re
import uuid
from collections.abc import Iterator, Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# region Limites
MAX_BLOCKS = 200
MAX_FIELDS = 100
MAX_TEXT_LENGTH = 5000
MAX_TABLE_ROWS = 100
MAX_TABLE_COLUMNS = 12
MAX_ROW_CELLS = 3
MAX_CELL_BLOCKS = 10
# endregion

# Marcadores de página: valem só no cabeçalho e no rodapé; nenhum campo pode usar esses ids
PAGE_MARKERS = frozenset({"pagina", "total_paginas"})
FIELD_REFERENCE = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")
HEX_COLOR = r"^#[0-9A-Fa-f]{6}$"
Color = Annotated[str, Field(pattern=HEX_COLOR)]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,49}$")]
Text = Annotated[str, Field(max_length=MAX_TEXT_LENGTH)]


class _Strict(BaseModel):
    """Base: campos desconhecidos são recusados, para a IA não inventar chaves."""

    model_config = ConfigDict(extra="forbid")


# region Página e estilos
class Margins(_Strict):
    """Margens da página em milímetros."""

    top: float = Field(default=20, ge=0, le=100)
    right: float = Field(default=20, ge=0, le=100)
    bottom: float = Field(default=20, ge=0, le=100)
    left: float = Field(default=20, ge=0, le=100)


class Font(_Strict):
    """Estilo de fonte nomeado."""

    family: str = Field(min_length=1, max_length=60)
    size_pt: float = Field(default=11, ge=6, le=72)
    bold: bool = False
    italic: bool = False
    color: str = Field(default="#000000", pattern=HEX_COLOR)


class Styles(_Strict):
    """Fontes e cores nomeadas, referenciadas pelos blocos."""

    fonts: dict[Identifier, Font] = Field(default_factory=dict)
    colors: dict[Identifier, Color] = Field(default_factory=dict)


# endregion


# region Blocos
Side = Literal["top", "right", "bottom", "left"]
Align = Literal["left", "center", "right", "justify"]
ALL_SIDES: tuple[Side, ...] = ("top", "right", "bottom", "left")


class Border(_Strict):
    """Borda de um bloco: cor, espessura em pt e lados (padrão: os quatro)."""

    color: Color
    width_pt: float = Field(ge=0.25, le=6)
    sides: list[Side] = Field(default_factory=lambda: list(ALL_SIDES))

    @model_validator(mode="after")
    def _check_sides(self) -> "Border":
        """Os lados não podem ficar vazios nem repetidos."""
        if not self.sides or len(set(self.sides)) != len(self.sides):
            raise ValueError("Os lados da borda devem ser únicos e não vazios")
        return self


class _Block(_Strict):
    """Campos comuns a todos os blocos: identificador, fonte, alinhamento e estilo visual.

    As propriedades visuais são opcionais: `None` significa o padrão do renderizador.
    """

    id: Identifier
    font: Identifier | None = None
    align: Align = "left"
    space_before_mm: float | None = Field(default=None, ge=0, le=50)
    space_after_mm: float | None = Field(default=None, ge=0, le=50)
    padding_mm: float | None = Field(default=None, ge=0, le=30)
    background: Color | None = None
    border: Border | None = None


class HeadingBlock(_Block):
    """Título. O texto pode referenciar campos com {{id_do_campo}}."""

    type: Literal["heading"]
    level: int = Field(default=1, ge=1, le=3)
    text: Text


class TextBlock(_Block):
    """Parágrafo. O texto pode referenciar campos com {{id_do_campo}}."""

    type: Literal["text"]
    text: Text


class TableBlock(_Block):
    """Tabela com cabeçalho e linhas. As células podem referenciar campos.

    Estilo opcional: fundo e fonte do cabeçalho, grade, listras, pesos de largura e alinhamento
    por coluna (as duas listas, quando informadas, têm uma entrada por coluna).
    """

    type: Literal["table"]
    columns: list[Text] = Field(max_length=MAX_TABLE_COLUMNS)
    rows: list[list[Text]] = Field(max_length=MAX_TABLE_ROWS)
    header_fill: Color | None = None
    header_font: Identifier | None = None
    grid: Border | None = None
    stripe_fill: Color | None = None
    column_weights: list[Annotated[int, Field(ge=1, le=20)]] | None = None
    column_align: list[Align] | None = None

    @model_validator(mode="after")
    def _check_columns(self) -> "TableBlock":
        """Pesos e alinhamentos precisam ter uma entrada por coluna."""
        for name in ("column_weights", "column_align"):
            values = getattr(self, name)
            if values is not None and len(values) != len(self.columns):
                raise ValueError(
                    f"'{name}' da tabela '{self.id}' precisa ter uma entrada por coluna"
                )
        return self


class ImageBlock(_Block):
    """Imagem (ex.: logo): posição, tamanho e, opcionalmente, o arquivo guardado (`asset_id`)."""

    type: Literal["image"]
    role: Literal["logo", "image"] = "image"
    width_mm: float = Field(gt=0, le=250)
    height_mm: float = Field(gt=0, le=250)
    asset_id: uuid.UUID | None = None


class DividerBlock(_Block):
    """Linha divisória, com cor e espessura opcionais."""

    type: Literal["divider"]
    color: Color | None = None
    thickness_pt: float | None = Field(default=None, ge=0.25, le=6)


LeafBlock = Annotated[
    HeadingBlock | TextBlock | ImageBlock | DividerBlock,
    Field(discriminator="type"),
]


class Cell(_Strict):
    """Célula de uma linha: peso de largura, alinhamento vertical e blocos simples."""

    weight: int = Field(default=1, ge=1, le=10)
    valign: Literal["top", "middle", "bottom"] = "top"
    blocks: list[LeafBlock] = Field(min_length=1, max_length=MAX_CELL_BLOCKS)


class RowBlock(_Block):
    """Linha com 2 ou 3 células lado a lado (ex.: logo à esquerda e dados da clínica à direita)."""

    type: Literal["row"]
    cells: list[Cell] = Field(min_length=2, max_length=MAX_ROW_CELLS)


AnyBlock = HeadingBlock | TextBlock | TableBlock | ImageBlock | DividerBlock | RowBlock
FlowBlock = Annotated[
    HeadingBlock | TextBlock | ImageBlock | DividerBlock | RowBlock,
    Field(discriminator="type"),
]
Block = Annotated[AnyBlock, Field(discriminator="type")]
# endregion


class Page(_Strict):
    """Formato da página, com cabeçalho e rodapé repetidos (blocos de fluxo, sem tabela)."""

    size: Literal["A4", "Letter"] = "A4"
    orientation: Literal["portrait", "landscape"] = "portrait"
    margins_mm: Margins = Field(default_factory=Margins)
    header: list[FlowBlock] = Field(default_factory=list)
    footer: list[FlowBlock] = Field(default_factory=list)
    header_pages: Literal["all", "first"] = "all"


class TemplateField(_Strict):
    """Campo do modelo: fixo (valor guardado) ou variável (preenchido por paciente)."""

    id: Identifier
    label: str = Field(min_length=1, max_length=100)
    kind: Literal["fixed", "variable"]
    data_type: Literal["text", "long_text", "date", "number"] = "text"
    value: Text | None = None
    instruction: Annotated[str, Field(max_length=500)] | None = None

    @model_validator(mode="after")
    def _check_kind(self) -> "TemplateField":
        """Fixo exige valor; variável exige instrução e nunca guarda valor de exemplo."""
        if self.kind == "fixed":
            if not (self.value or "").strip():
                raise ValueError(f"O campo fixo '{self.id}' precisa de valor")
        else:
            if not (self.instruction or "").strip():
                raise ValueError(f"O campo variável '{self.id}' precisa de instrução")
            self.value = None
        return self


class TemplateStructure(_Strict):
    """Modelo de laudo completo, nas versões 1 e 2 do formato (a 2 só acrescenta opcionais)."""

    schema_version: Literal[1, 2]
    page: Page = Field(default_factory=Page)
    styles: Styles = Field(default_factory=Styles)
    blocks: list[Block] = Field(max_length=MAX_BLOCKS)
    fields: list[TemplateField] = Field(max_length=MAX_FIELDS)

    def walk_blocks(self) -> Iterator[AnyBlock]:
        """Percorre todos os blocos em ordem de documento: cabeçalho, corpo e rodapé.

        As células de uma linha vêm logo depois da própria linha.
        """
        for block, _ in self._blocks_with_region():
            yield block

    def asset_ids(self) -> list[uuid.UUID]:
        """Retorna os arquivos de imagem usados pelos blocos, sem repetir, em ordem de documento."""
        found = (b.asset_id for b in self.walk_blocks() if isinstance(b, ImageBlock) and b.asset_id)
        return list(dict.fromkeys(found))

    def _blocks_with_region(self) -> Iterator[tuple[AnyBlock, bool]]:
        """Percorre os blocos; o booleano indica cabeçalho ou rodapé (onde valem os marcadores)."""
        sections: list[tuple[Sequence[AnyBlock], bool]] = [
            (self.page.header, True),
            (self.blocks, False),
            (self.page.footer, True),
        ]
        for section, in_page_chrome in sections:
            for block in section:
                yield from _expand(block, in_page_chrome=in_page_chrome)

    @model_validator(mode="after")
    def _check_consistency(self) -> "TemplateStructure":
        """Limite de blocos, ids únicos, fontes existentes e referências a campos que existem."""
        blocks = list(self._blocks_with_region())
        if len(blocks) > MAX_BLOCKS:
            raise ValueError(f"A estrutura excede o máximo de {MAX_BLOCKS} blocos")
        block_ids = [block.id for block, _ in blocks]
        if len(set(block_ids)) != len(block_ids):
            raise ValueError("Há identificadores de bloco repetidos")
        field_ids = [f.id for f in self.fields]
        if len(set(field_ids)) != len(field_ids):
            raise ValueError("Há identificadores de campo repetidos")
        reserved = PAGE_MARKERS.intersection(field_ids)
        if reserved:
            raise ValueError(f"O identificador de campo '{sorted(reserved)[0]}' é reservado")
        for block, in_page_chrome in blocks:
            fonts = [block.font, block.header_font if isinstance(block, TableBlock) else None]
            for font in fonts:
                if font is not None and font not in self.styles.fonts:
                    raise ValueError(f"O bloco '{block.id}' usa a fonte inexistente '{font}'")
            for ref in _references(block):
                if ref in PAGE_MARKERS and in_page_chrome:
                    continue
                if ref not in field_ids:
                    raise ValueError(f"O bloco '{block.id}' referencia o campo inexistente '{ref}'")
        return self


def _expand(block: AnyBlock, *, in_page_chrome: bool) -> Iterator[tuple[AnyBlock, bool]]:
    """Devolve o bloco e, se for uma linha, os blocos das suas células."""
    yield block, in_page_chrome
    if isinstance(block, RowBlock):
        for cell in block.cells:
            for inner in cell.blocks:
                yield inner, in_page_chrome


def _references(block: AnyBlock) -> list[str]:
    """Retorna os identificadores de campo citados no texto do bloco."""
    if isinstance(block, HeadingBlock | TextBlock):
        texts = [block.text]
    elif isinstance(block, TableBlock):
        texts = [*block.columns, *(cell for row in block.rows for cell in row)]
    else:
        return []
    return [ref for text in texts for ref in FIELD_REFERENCE.findall(text)]
