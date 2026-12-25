"""Cópia de uma imagem do modelo guardada no laudo (cifrada, isolada por dono)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ReportAsset(Base):
    """Imagem usada pela estrutura do laudo. A RLS do banco restringe as linhas ao `owner_id`.

    `asset_id` é o identificador citado na cópia da estrutura do laudo; o laudo continua
    completo mesmo que o modelo e a imagem original sejam excluídos depois.
    """

    __tablename__ = "report_assets"
    __table_args__ = (
        UniqueConstraint("report_id", "asset_id", name="uq_report_assets_report_asset"),
        CheckConstraint("role IN ('logo', 'image')", name="ck_report_assets_role"),
        CheckConstraint("mime IN ('image/png', 'image/jpeg')", name="ck_report_assets_mime"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    report_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("reports.id", ondelete="CASCADE"))
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    role: Mapped[str] = mapped_column(String(10))
    mime: Mapped[str] = mapped_column(String(20))
    width_px: Mapped[int] = mapped_column(Integer)
    height_px: Mapped[int] = mapped_column(Integer)
    # Diferido: só é lido quando o arquivo é realmente usado (exportação)
    content_encrypted: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
