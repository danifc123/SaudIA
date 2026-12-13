"""Estrutura versionada do modelo de laudo: página, estilos, blocos e campos fixos/variáveis.

É o formato único usado pela extração por IA, pela revisão e, depois, pela geração do laudo.
"""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# region Limites
MAX_BLOCKS = 200
MAX_FIELDS = 100
MAX_TEXT_LENGTH = 5000
MAX_TABLE_ROWS = 100
MAX_TABLE_COLUMNS = 12
# endregion

FIELD_REFERENCE = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")
HEX_COLOR = r"^#[0-9A-Fa-f]{6}$"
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


class Page(_Strict):
    """Formato da página."""

    size: Literal["A4", "Letter"] = "A4"
    orientation: Literal["portrait", "landscape"] = "portrait"
    margins_mm: Margins = Field(default_factory=Margins)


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
    colors: dict[Identifier, Annotated[str, Field(pattern=HEX_COLOR)]] = Field(default_factory=dict)


# endregion


# region Blocos
class _Block(_Strict):
    """Campos comuns a todos os blocos: identificador, fonte e alinhamento."""

    id: Identifier
    font: Identifier | None = None
    align: Literal["left", "center", "right", "justify"] = "left"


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
    """Tabela com cabeçalho e linhas. As células podem referenciar campos."""

    type: Literal["table"]
    columns: list[Text] = Field(max_length=MAX_TABLE_COLUMNS)
    rows: list[list[Text]] = Field(max_length=MAX_TABLE_ROWS)


class ImageBlock(_Block):
    """Imagem (ex.: logo): só posição e tamanho; o arquivo da imagem não faz parte do modelo."""

    type: Literal["image"]
    role: Literal["logo", "image"] = "image"
    width_mm: float = Field(gt=0, le=250)
    height_mm: float = Field(gt=0, le=250)


class DividerBlock(_Block):
    """Linha divisória."""

    type: Literal["divider"]


Block = Annotated[
    HeadingBlock | TextBlock | TableBlock | ImageBlock | DividerBlock,
    Field(discriminator="type"),
]
# endregion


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
    """Modelo de laudo completo, na versão 1 do formato."""

    schema_version: Literal[1]
    page: Page = Field(default_factory=Page)
    styles: Styles = Field(default_factory=Styles)
    blocks: list[Block] = Field(max_length=MAX_BLOCKS)
    fields: list[TemplateField] = Field(max_length=MAX_FIELDS)

    @model_validator(mode="after")
    def _check_consistency(self) -> "TemplateStructure":
        """Ids únicos, fontes existentes e referências a campos que existem."""
        block_ids = [b.id for b in self.blocks]
        if len(set(block_ids)) != len(block_ids):
            raise ValueError("Há identificadores de bloco repetidos")
        field_ids = [f.id for f in self.fields]
        if len(set(field_ids)) != len(field_ids):
            raise ValueError("Há identificadores de campo repetidos")
        for block in self.blocks:
            if block.font is not None and block.font not in self.styles.fonts:
                raise ValueError(f"O bloco '{block.id}' usa a fonte inexistente '{block.font}'")
            for ref in _references(block):
                if ref not in field_ids:
                    raise ValueError(f"O bloco '{block.id}' referencia o campo inexistente '{ref}'")
        return self


def _references(
    block: HeadingBlock | TextBlock | TableBlock | ImageBlock | DividerBlock,
) -> list[str]:
    """Retorna os identificadores de campo citados no texto do bloco."""
    if isinstance(block, HeadingBlock | TextBlock):
        texts = [block.text]
    elif isinstance(block, TableBlock):
        texts = [*block.columns, *(cell for row in block.rows for cell in row)]
    else:
        return []
    return [ref for text in texts for ref in FIELD_REFERENCE.findall(text)]
