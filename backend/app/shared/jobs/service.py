"""Enfileiramento e consulta de tarefas em nome de um profissional (o dono)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.shared.jobs.models import Job
from app.shared.jobs.repository import JobRepository

DEFAULT_MAX_ATTEMPTS = 3


class JobNotFoundError(Exception):
    """Tarefa inexistente ou de outro profissional (indistinguíveis de propósito)."""


class JobService:
    """Casos de uso da fila para um profissional."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._owner_id = owner_id
        self._now = now
        self._jobs = JobRepository(session)

    def enqueue(
        self,
        job_type: str,
        payload: dict[str, Any],
        *,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> Job:
        """Grava a tarefa como pendente, sem executá-la. Retorna a tarefa com o identificador.

        O payload deve levar identificadores, nunca conteúdo clínico em texto claro.
        """
        job = Job(
            owner_id=self._owner_id,
            type=job_type,
            payload=payload,
            status="pending",
            attempts=0,
            max_attempts=max_attempts,
            run_after=self._now(),
        )
        return self._jobs.add(job)

    def get(self, job_id: uuid.UUID) -> Job:
        """Retorna a tarefa do dono. Levanta JobNotFoundError."""
        job = self._jobs.get(self._owner_id, job_id)
        if job is None:
            raise JobNotFoundError
        return job
