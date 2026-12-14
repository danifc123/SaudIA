"""Acesso a dados da conexão com o Drive. Sempre filtrado pelo dono (além da RLS)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integrations.models import DriveConnection


class DriveConnectionRepository:
    """Persistência da conexão (no máximo uma por profissional)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, connection: DriveConnection) -> DriveConnection:
        """Grava a conexão nova e a retorna."""
        self._session.add(connection)
        self._session.flush()
        return connection

    def get(self, owner_id: uuid.UUID) -> DriveConnection | None:
        """Busca a conexão do dono. Retorna o registro ou None."""
        query = select(DriveConnection).where(DriveConnection.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def get_for_update(self, owner_id: uuid.UUID) -> DriveConnection | None:
        """Como `get`, mas trava a linha até o fim da transação (evita duas sincronizações)."""
        query = (
            select(DriveConnection).where(DriveConnection.owner_id == owner_id).with_for_update()
        )
        return self._session.execute(query).scalar_one_or_none()

    def save(self, connection: DriveConnection) -> None:
        """Grava as alterações feitas na conexão."""
        self._session.flush()

    def delete(self, connection: DriveConnection) -> None:
        """Remove a conexão."""
        self._session.delete(connection)
        self._session.flush()
