"""Execução das tarefas: reserva, roda o executor no contexto do dono e registra o desfecho."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.shared.jobs.errors import JobError
from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobRegistry
from app.shared.jobs.repository import ClaimedJob, JobRepository
from app.shared.rls import bind_current_user

logger = logging.getLogger("saudia.jobs")

NO_HANDLER = "no_handler"
ATTEMPTS_EXHAUSTED = "attempts_exhausted"
UNEXPECTED_ERROR = "unexpected_error"


class JobRunner:
    """Processa uma tarefa por vez. O worker chama `run_once` em laço."""

    def __init__(
        self,
        factory: sessionmaker[Session],
        registry: JobRegistry,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        lock_seconds: int = 300,
        backoff_seconds: int = 30,
    ) -> None:
        self._factory = factory
        self._registry = registry
        self._clock = clock
        self._lock_seconds = lock_seconds
        self._backoff_seconds = backoff_seconds

    def run_once(self) -> bool:
        """Reserva e processa a próxima tarefa. Retorna False se a fila estava vazia."""
        claimed = self._claim()
        if claimed is None:
            return False
        self._execute(claimed)
        return True

    def _claim(self) -> ClaimedJob | None:
        with self._factory() as session:
            claimed = JobRepository(session).claim_next(self._clock(), self._lock_seconds)
            session.commit()
        return claimed

    def _execute(self, claimed: ClaimedJob) -> None:
        # Sessão do dono: o executor só enxerga os dados dele (RLS).
        with self._factory() as session:
            bind_current_user(session, claimed.owner_id)
            job = JobRepository(session).get(claimed.owner_id, claimed.id)
            if job is not None:
                self._finish(session, job)
            session.commit()

    def _finish(self, session: Session, job: Job) -> None:
        handler = self._registry.handler_for(job.type)
        if job.attempts > job.max_attempts:
            self._fail(job, ATTEMPTS_EXHAUSTED)
        elif handler is None:
            self._fail(job, NO_HANDLER)
        else:
            self._run_handler(session, job, handler)
        logger.info(
            "job=%s type=%s status=%s code=%s", job.id, job.type, job.status, job.error_code or "-"
        )

    def _run_handler(self, session: Session, job: Job, handler: Callable[..., object]) -> None:
        try:
            with session.begin_nested():  # falha desfaz o que o executor gravou
                result = handler(session, job)
        except JobError as erro:
            self._on_error(job, erro.code, erro.retryable)
        except Exception as erro:  # o motivo exato pode conter conteúdo: só o tipo é registrado
            logger.error("job=%s type=%s error_type=%s", job.id, job.type, type(erro).__name__)
            self._on_error(job, UNEXPECTED_ERROR, False)
        else:
            job.status = "succeeded"
            job.result = result if isinstance(result, dict) else None
            job.error_code = None
            job.locked_until = None

    def _on_error(self, job: Job, code: str, retryable: bool) -> None:
        if retryable and job.attempts < job.max_attempts:
            espera = self._backoff_seconds * 2 ** (job.attempts - 1)
            job.status = "pending"
            job.run_after = self._clock() + timedelta(seconds=espera)
            job.error_code = code
            job.locked_until = None
        else:
            self._fail(job, code)

    @staticmethod
    def _fail(job: Job, code: str) -> None:
        job.status = "failed"
        job.error_code = code
        job.locked_until = None
