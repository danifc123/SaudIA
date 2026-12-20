"""Contratos HTTP de laudos. Nunca expõem o conteúdo cifrado, a chave nem mensagens livres."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.reports.models import Report
from app.modules.reports.schemas.content import ReportContent, ReportFile

MAX_FILES = 10
ReportStatus = Literal["generating", "draft", "approved", "failed"]


class ReportCreateRequest(BaseModel):
    """Pedido de criação: modelo, paciente e a lista de arquivos confirmada pelo profissional."""

    model_config = ConfigDict(extra="forbid")

    template_id: uuid.UUID
    patient_id: uuid.UUID
    file_ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_FILES)
    files_confirmed: Literal[True]


class ReportEditRequest(BaseModel):
    """Novos valores dos campos variáveis (vazio ou nulo deixa o campo em branco)."""

    model_config = ConfigDict(extra="forbid")

    values: dict[str, str | None] = Field(min_length=1)


class ReportAccepted(BaseModel):
    """Resposta 202: o laudo e a tarefa de geração enfileirada."""

    report_id: uuid.UUID
    job_id: uuid.UUID | None
    status: str

    @classmethod
    def of(cls, report: Report) -> "ReportAccepted":
        """Monta a resposta a partir do laudo."""
        return cls(report_id=report.id, job_id=report.generate_job_id, status=report.status)


class ReportSummary(BaseModel):
    """Laudo na listagem, sem nenhum conteúdo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    template_id: uuid.UUID | None
    status: str
    error_code: str | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReportDetail(ReportSummary):
    """Laudo completo: estrutura usada, valores, campos em branco e trilha dos arquivos."""

    structure: dict[str, Any]
    values: dict[str, str | None]
    blank_fields: list[str]
    files: list[ReportFile]

    @classmethod
    def of(cls, report: Report, content: ReportContent) -> "ReportDetail":
        """Monta o detalhe; só campos variáveis podem estar em branco."""
        variable = [f.id for f in content.structure.fields if f.kind == "variable"]
        filled = bool(content.values) or report.status in ("draft", "approved")
        blank = [i for i in variable if filled and not content.values.get(i)]
        return cls(
            **ReportSummary.model_validate(report).model_dump(),
            structure=content.structure.model_dump(mode="json"),
            values=content.values,
            blank_fields=blank,
            files=content.files,
        )
