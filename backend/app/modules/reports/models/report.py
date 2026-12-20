"""Laudo de um paciente: estado do rascunho e conteúdo criptografado."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

APPROVED = "approved"
DRAFT = "draft"
FAILED = "failed"
GENERATING = "generating"
STATUSES = (GENERATING, DRAFT, APPROVED, FAILED)  # na ordem do fluxo, não alfabética


class Report(Base):
    """Laudo de um profissional. A RLS do banco restringe as linhas ao `owner_id`.

    `content_encrypted` guarda, cifrado, o JSON com estrutura, valores e arquivos usados; nada
    do conteúdo clínico fica em coluna aberta.
    """

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('generating', 'draft', 'approved', 'failed')", name="ck_reports_status"
        ),
        Index("ix_reports_owner_patient", "owner_id", "patient_id"),
        Index("ix_reports_owner_status", "owner_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patients.id", ondelete="CASCADE")
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("templates.id", ondelete="SET NULL"), default=None
    )
    status: Mapped[str] = mapped_column(String(20), default=GENERATING)
    error_code: Mapped[str | None] = mapped_column(String(100), default=None)
    generate_job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Diferido: só é lido quando o conteúdo é realmente usado (nunca em listagens)
    content_encrypted: Mapped[str | None] = mapped_column(Text, default=None, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
