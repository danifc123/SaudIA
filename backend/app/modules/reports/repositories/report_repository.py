"""Acesso a dados de laudos. Todo acesso é filtrado pelo dono (segunda camada, além da RLS)."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reports.models import Report


class ReportRepository:
    """Persistência de laudos, sempre restrita ao dono informado."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, report: Report) -> Report:
        """Grava o laudo novo e o retorna, já com o identificador."""
        self._session.add(report)
        self._session.flush()
        return report

    def get(self, owner_id: uuid.UUID, report_id: uuid.UUID) -> Report | None:
        """Busca um laudo do dono. Retorna o registro ou None (inclusive de outro dono)."""
        query = select(Report).where(Report.id == report_id, Report.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def get_for_update(self, owner_id: uuid.UUID, report_id: uuid.UUID) -> Report | None:
        """Como `get`, mas trava a linha até o fim da transação (transições de estado)."""
        query = (
            select(Report)
            .where(Report.id == report_id, Report.owner_id == owner_id)
            .with_for_update()
        )
        return self._session.execute(query).scalar_one_or_none()

    def list_by_owner(
        self,
        owner_id: uuid.UUID,
        *,
        status: str | None,
        patient_id: uuid.UUID | None,
        limit: int,
        offset: int,
    ) -> Sequence[Report]:
        """Lista os laudos do dono, do mais novo ao mais antigo, com filtros opcionais.

        Não carrega o conteúdo criptografado (coluna diferida).
        """
        statement = select(Report).where(Report.owner_id == owner_id)
        if status:
            statement = statement.where(Report.status == status)
        if patient_id:
            statement = statement.where(Report.patient_id == patient_id)
        statement = (
            statement.order_by(Report.created_at.desc(), Report.id).limit(limit).offset(offset)
        )
        return self._session.scalars(statement).all()

    def save(self, report: Report) -> None:
        """Grava as alterações do laudo."""
        self._session.flush()

    def delete(self, report: Report) -> None:
        """Remove definitivamente o laudo."""
        self._session.delete(report)
        self._session.flush()
