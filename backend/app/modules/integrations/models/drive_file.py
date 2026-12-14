"""Índice de metadados dos PDFs da pasta do Drive, ligado (ou não) a um paciente."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

AUTO = "auto"
AMBIGUOUS = "ambiguous"
INVALID_NAME = "invalid_name"
MANUAL = "manual"
PATIENT_NOT_FOUND = "patient_not_found"
UNLINKED = "unlinked"


class DriveFile(Base):
    """Metadados de um PDF do Drive. O conteúdo do arquivo nunca é guardado.

    Sem `patient_id` o arquivo é "não identificado"; o motivo vem de `unidentified_reason`.
    """

    __tablename__ = "drive_files"
    __table_args__ = (
        UniqueConstraint("owner_id", "drive_file_id", name="uq_drive_files_owner_file"),
        CheckConstraint(
            "association_source IS NULL OR association_source IN ('auto', 'manual')",
            name="ck_drive_files_source",
        ),
        CheckConstraint(
            "unidentified_reason IS NULL OR unidentified_reason IN"
            " ('invalid_name', 'patient_not_found', 'ambiguous', 'unlinked')",
            name="ck_drive_files_reason",
        ),
        Index("ix_drive_files_owner_patient", "owner_id", "patient_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    drive_file_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, default=None)
    modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("patients.id", ondelete="SET NULL"), default=None
    )
    association_source: Mapped[str | None] = mapped_column(String(10), default=None)
    unidentified_reason: Mapped[str | None] = mapped_column(String(30), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
