"""Rota REST de consulta de tarefas: /api/v1/jobs. Exclusiva do profissional dono."""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.dependencies import get_clock, get_session
from app.modules.identity.models import Role, User
from app.modules.identity.services.authorization import require_roles
from app.shared.jobs.service import JobNotFoundError, JobService
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class JobResponse(BaseModel):
    """Estado de uma tarefa. Não inclui o payload de entrada."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    status: str
    attempts: int
    result: dict[str, Any] | None
    error_code: str | None
    created_at: datetime


def get_job_service(
    user: Annotated[User, Depends(require_roles(Role.PROFISSIONAL))],
    session: Annotated[Session, Depends(get_session)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> JobService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    return JobService(session, user.id, clock)


@router.get("/{job_id}")
def get_job(
    job_id: uuid.UUID, service: Annotated[JobService, Depends(get_job_service)]
) -> JobResponse:
    """Consulta o estado e o resultado de uma tarefa do profissional."""
    try:
        return JobResponse.model_validate(service.get(job_id))
    except JobNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarefa não encontrada") from None
