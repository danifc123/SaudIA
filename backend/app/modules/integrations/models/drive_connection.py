"""Conexão do profissional com o Google Drive: token cifrado, pasta e estado da sincronização."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

CONNECTED = "connected"
NEEDS_RECONNECT = "needs_reconnect"
PENDING = "pending"
SYNC_FAILED = "failed"
SYNC_OK = "ok"


class DriveConnection(Base):
    """Uma conexão por profissional. A RLS do banco restringe as linhas ao `owner_id`."""

    __tablename__ = "drive_connections"
    __table_args__ = (
        UniqueConstraint("owner_id", name="uq_drive_connections_owner"),
        CheckConstraint(
            "status IN ('pending', 'connected', 'needs_reconnect')",
            name="ck_drive_connections_status",
        ),
        CheckConstraint(
            "last_sync_status IS NULL OR last_sync_status IN ('ok', 'failed')",
            name="ck_drive_connections_sync_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default=PENDING)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, default=None)
    oauth_nonce_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    oauth_nonce_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    folder_id: Mapped[str | None] = mapped_column(String(100), default=None)
    folder_name: Mapped[str | None] = mapped_column(String(300), default=None)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    last_sync_status: Mapped[str | None] = mapped_column(String(10), default=None)
    last_error_code: Mapped[str | None] = mapped_column(String(100), default=None)
    sync_job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
