"""Imagem de um modelo (logo e outras): arquivo cifrado e seus metadados em claro."""

import uuid
from datetime import datetime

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
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

EXTRACTED = "extracted"
UPLOADED = "uploaded"


class TemplateAsset(Base):
    """Imagem de um modelo. A RLS do banco restringe as linhas ao `owner_id`.

    Só identificadores, papel, tipo, dimensões e origem ficam em claro; os bytes da imagem ficam
    cifrados em `content_encrypted`, carregado apenas quando o arquivo é de fato usado.
    """

    __tablename__ = "template_assets"
    __table_args__ = (
        CheckConstraint("role IN ('logo', 'image')", name="ck_template_assets_role"),
        CheckConstraint("mime IN ('image/png', 'image/jpeg')", name="ck_template_assets_mime"),
        CheckConstraint("source IN ('uploaded', 'extracted')", name="ck_template_assets_source"),
        Index("ix_template_assets_template", "template_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("templates.id", ondelete="CASCADE")
    )
    role: Mapped[str] = mapped_column(String(10))
    mime: Mapped[str] = mapped_column(String(20))
    width_px: Mapped[int] = mapped_column(Integer)
    height_px: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(10))
    # Diferido: só é lido quando o arquivo é realmente usado (download, cópia para o laudo)
    content_encrypted: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
