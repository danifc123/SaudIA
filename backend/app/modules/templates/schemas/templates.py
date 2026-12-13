"""Contratos HTTP de modelos. Nunca expõem o PDF original nem mensagens livres de erro."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.templates.models import Template
from app.modules.templates.models.template import NAME_MAX_LENGTH

TemplateStatus = Literal["importing", "review", "confirmed", "failed"]


class TemplateUpdateRequest(BaseModel):
    """Alteração parcial: nome e/ou estrutura completa. Campos desconhecidos são recusados."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=NAME_MAX_LENGTH)
    content: dict[str, Any] | None = None


class TemplateAccepted(BaseModel):
    """Resposta 202: o modelo e a tarefa de extração enfileirada."""

    template_id: uuid.UUID
    job_id: uuid.UUID | None
    status: str

    @classmethod
    def of(cls, template: Template) -> "TemplateAccepted":
        """Monta a resposta a partir do modelo."""
        return cls(template_id=template.id, job_id=template.import_job_id, status=template.status)


class TemplateSummary(BaseModel):
    """Modelo na listagem, sem a estrutura."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    status: str
    page_count: int
    error_code: str | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    has_original: bool


class TemplateDetail(TemplateSummary):
    """Modelo completo, com a estrutura."""

    content: dict[str, Any] | None
