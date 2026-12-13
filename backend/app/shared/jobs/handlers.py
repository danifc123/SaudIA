"""Executores embutidos. Os tipos de negócio são registrados pelos módulos que os usam."""

from sqlalchemy.orm import Session

from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobRegistry

NOOP = "noop"


def _noop(session: Session, job: Job) -> dict[str, object]:
    """Tarefa de verificação do worker: não toca em nenhum dado. Retorna um resultado fixo."""
    return {"ok": True}


def build_registry() -> JobRegistry:
    """Monta o registro de executores do worker. Retorna o JobRegistry."""
    registry = JobRegistry()
    registry.register(NOOP, _noop)
    return registry
