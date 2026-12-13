"""Acesso a dados da fila. As consultas do dono são filtradas por ele (além da RLS)."""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.shared.jobs.models import Job


@dataclass(frozen=True)
class ClaimedJob:
    """Tarefa reservada pelo worker: só identificadores, nunca o conteúdo."""

    id: uuid.UUID
    owner_id: uuid.UUID
    type: str


_CLAIM = text("SELECT job_id, job_owner_id, job_type FROM claim_next_job(:now, :lock_seconds)")


class JobRepository:
    """Persistência de tarefas."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, job: Job) -> Job:
        """Grava a tarefa nova. Retorna o registro."""
        self._session.add(job)
        self._session.flush()
        return job

    def get(self, owner_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
        """Busca uma tarefa do dono. Retorna o registro ou None (inclusive de outro dono)."""
        query = select(Job).where(Job.id == job_id, Job.owner_id == owner_id)
        return self._session.execute(query).scalar_one_or_none()

    def claim_next(self, now: datetime, lock_seconds: int) -> ClaimedJob | None:
        """Reserva a próxima tarefa disponível, de qualquer dono, sem duplicidade.

        Retorna só os identificadores, ou None se a fila estiver vazia.
        """
        row = self._session.execute(_CLAIM, {"now": now, "lock_seconds": lock_seconds}).first()
        return ClaimedJob(row.job_id, row.job_owner_id, row.job_type) if row else None

    def save(self, job: Job) -> None:
        """Grava alterações da tarefa."""
        self._session.flush()
