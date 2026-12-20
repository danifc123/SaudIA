"""Conteúdo do laudo, guardado cifrado em uma única coluna.

Reúne uma cópia da estrutura do modelo (o laudo não muda se o modelo for editado depois), os
valores dos campos variáveis e a trilha dos arquivos usados.
"""

import uuid

from pydantic import BaseModel, ConfigDict

from app.modules.templates.schemas.structure import TemplateStructure


class ReportFile(BaseModel):
    """Arquivo confirmado e o que aconteceu com ele (`used` é None até a geração rodar)."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    name: str
    used: bool | None = None
    reason: str | None = None


class ReportContent(BaseModel):
    """Estrutura, valores (None = campo em branco) e arquivos do laudo."""

    model_config = ConfigDict(extra="forbid")

    structure: TemplateStructure
    values: dict[str, str | None] = {}
    files: list[ReportFile] = []
