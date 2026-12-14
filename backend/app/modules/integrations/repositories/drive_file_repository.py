"""Acesso a dados do índice de arquivos do Drive. Sempre filtrado pelo dono (além da RLS)."""

import uuid
from collections.abc import Collection, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.integrations.models import DriveFile


class DriveFileRepository:
    """Persistência dos metadados dos PDFs da pasta conectada."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, file: DriveFile) -> DriveFile:
        """Grava o arquivo novo e o retorna."""
        self._session.add(file)
        self._session.flush()
        return file

    def get(self, owner_id: uuid.UUID, file_id: uuid.UUID) -> DriveFile | None:
        """Busca um arquivo do dono. Retorna o registro ou None (inclusive de outro dono)."""
        query = select(DriveFile).where(DriveFile.id == file_id, DriveFile.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def by_drive_id(self, owner_id: uuid.UUID) -> dict[str, DriveFile]:
        """Retorna todos os arquivos do dono indexados pelo identificador no Drive."""
        query = select(DriveFile).where(DriveFile.owner_id == owner_id)
        return {f.drive_file_id: f for f in self._session.scalars(query)}

    def list_by_owner(
        self,
        owner_id: uuid.UUID,
        *,
        identified: bool | None,
        patient_id: uuid.UUID | None,
        limit: int,
        offset: int,
    ) -> Sequence[DriveFile]:
        """Lista os arquivos do dono por nome, com filtro de situação e de paciente."""
        statement = select(DriveFile).where(DriveFile.owner_id == owner_id)
        if identified is True:
            statement = statement.where(DriveFile.patient_id.is_not(None))
        elif identified is False:
            statement = statement.where(DriveFile.patient_id.is_(None))
        if patient_id is not None:
            statement = statement.where(DriveFile.patient_id == patient_id)
        statement = statement.order_by(DriveFile.name, DriveFile.id).limit(limit).offset(offset)
        return self._session.scalars(statement).all()

    def count_by_situation(self, owner_id: uuid.UUID) -> tuple[int, int]:
        """Retorna (identificados, não identificados) do dono."""
        identified = func.count(DriveFile.patient_id)
        statement = select(identified, func.count() - identified).where(
            DriveFile.owner_id == owner_id
        )
        total_identified, total_unidentified = self._session.execute(statement).one()
        return total_identified, total_unidentified

    def delete_missing(self, owner_id: uuid.UUID, *, keep: Collection[str]) -> int:
        """Apaga os arquivos do dono cujo id no Drive não está em `keep`. Retorna a contagem."""
        statement = delete(DriveFile).where(DriveFile.owner_id == owner_id)
        if keep:
            statement = statement.where(DriveFile.drive_file_id.not_in(keep))
        result = self._session.execute(
            statement, execution_options={"synchronize_session": "fetch"}
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    def delete_all(self, owner_id: uuid.UUID) -> None:
        """Apaga todo o índice do dono (desconexão)."""
        self.delete_missing(owner_id, keep=[])

    def save(self, file: DriveFile) -> None:
        """Grava as alterações feitas no arquivo."""
        self._session.flush()
