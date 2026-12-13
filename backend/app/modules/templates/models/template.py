"""Modelo de laudo do profissional: estrutura extraída e PDF original criptografado."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.database import Base

CONFIRMED = "confirmed"
FAILED = "failed"
IMPORTING = "importing"
NAME_MAX_LENGTH = 120
REVIEW = "review"
STATUSES = (IMPORTING, REVIEW, CONFIRMED, FAILED)  # na ordem do fluxo, não alfabética


class Template(Base):
    """Modelo de um profissional. A RLS do banco restringe as linhas ao `owner_id`."""

    __tablename__ = "templates"
    __table_args__ = (
        CheckConstraint(
            "status IN ('importing', 'review', 'confirmed', 'failed')", name="ck_templates_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH))
    status: Mapped[str] = mapped_column(String(20), default=IMPORTING)
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONB, default=None)
    # Diferido: só é lido quando o PDF é realmente usado (download, reimportação, extração)
    original_encrypted: Mapped[bytes | None] = mapped_column(
        LargeBinary, default=None, deferred=True
    )
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    declared_no_patient_data_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    error_code: Mapped[str | None] = mapped_column(String(100), default=None)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Indica se há PDF original sem trazer os bytes para a memória (listagens)
    has_original: Mapped[bool] = column_property(original_encrypted.is_not(None))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# Nome único por dono, sem diferenciar maiúsculas
Index("uq_templates_owner_name", Template.owner_id, func.lower(Template.name), unique=True)
