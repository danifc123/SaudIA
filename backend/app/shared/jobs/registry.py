"""Registro dos executores de tarefa por tipo."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.shared.jobs.models import Job

JobHandler = Callable[[Session, Job], dict[str, object] | None]


class JobRegistry:
    """Associa cada tipo de tarefa ao seu executor.

    O executor roda no contexto do dono da tarefa (RLS) e retorna o resultado (ou None).
    """

    def __init__(self) -> None:
        self._handlers: dict[str, JobHandler] = {}

    def register(self, job_type: str, handler: JobHandler) -> None:
        """Registra o executor do tipo."""
        self._handlers[job_type] = handler

    def handler_for(self, job_type: str) -> JobHandler | None:
        """Retorna o executor do tipo, ou None se não houver."""
        return self._handlers.get(job_type)
