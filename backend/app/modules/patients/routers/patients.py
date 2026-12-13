"""Rotas REST de pacientes: /api/v1/patients. Exclusivas do papel profissional."""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.dependencies import get_clock, get_session
from app.modules.identity.models import Role, User
from app.modules.identity.services.authorization import require_roles
from app.modules.patients.repositories.patient_repository import DuplicatePatientError
from app.modules.patients.schemas.patients import (
    PatientCreateRequest,
    PatientResponse,
    PatientUpdateRequest,
)
from app.modules.patients.services.patient_service import (
    InvalidPatientError,
    PatientNotArchivedError,
    PatientNotFoundError,
    PatientService,
)
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


def get_patient_service(
    user: Annotated[User, Depends(require_roles(Role.PROFISSIONAL))],
    session: Annotated[Session, Depends(get_session)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> PatientService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    return PatientService(session, user.id, clock)


ServiceDep = Annotated[PatientService, Depends(get_patient_service)]


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Paciente não encontrado")


def _unprocessable(erro: InvalidPatientError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro))


def _duplicate() -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT,
        "Já existe um paciente com este nome e número de identificação",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_patient(body: PatientCreateRequest, service: ServiceDep) -> PatientResponse:
    """Cadastra um paciente do profissional logado."""
    try:
        patient = service.create(body.name, body.identification_number, body.birth_date)
    except InvalidPatientError as erro:
        raise _unprocessable(erro) from None
    except DuplicatePatientError:
        raise _duplicate() from None
    return PatientResponse.model_validate(patient)


@router.get("")
def list_patients(
    service: ServiceDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    include_archived: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PatientResponse]:
    """Lista os pacientes do profissional por nome, com busca e paginação."""
    patients = service.list(query=q, include_archived=include_archived, limit=limit, offset=offset)
    return [PatientResponse.model_validate(p) for p in patients]


@router.get("/{patient_id}")
def get_patient(patient_id: uuid.UUID, service: ServiceDep) -> PatientResponse:
    """Consulta um paciente do profissional."""
    try:
        return PatientResponse.model_validate(service.get(patient_id))
    except PatientNotFoundError:
        raise _not_found() from None


@router.patch("/{patient_id}")
def update_patient(
    patient_id: uuid.UUID, body: PatientUpdateRequest, service: ServiceDep
) -> PatientResponse:
    """Altera somente os campos enviados."""
    try:
        patient = service.update(patient_id, body.model_dump(exclude_unset=True))
    except PatientNotFoundError:
        raise _not_found() from None
    except InvalidPatientError as erro:
        raise _unprocessable(erro) from None
    except DuplicatePatientError:
        raise _duplicate() from None
    return PatientResponse.model_validate(patient)


@router.post("/{patient_id}/archive")
def archive_patient(patient_id: uuid.UUID, service: ServiceDep) -> PatientResponse:
    """Arquiva o paciente."""
    try:
        return PatientResponse.model_validate(service.archive(patient_id))
    except PatientNotFoundError:
        raise _not_found() from None


@router.post("/{patient_id}/unarchive")
def unarchive_patient(patient_id: uuid.UUID, service: ServiceDep) -> PatientResponse:
    """Desarquiva o paciente."""
    try:
        return PatientResponse.model_validate(service.unarchive(patient_id))
    except PatientNotFoundError:
        raise _not_found() from None


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(patient_id: uuid.UUID, service: ServiceDep) -> None:
    """Exclui definitivamente um paciente arquivado."""
    try:
        service.delete(patient_id)
    except PatientNotFoundError:
        raise _not_found() from None
    except PatientNotArchivedError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Arquive o paciente antes de excluí-lo definitivamente"
        ) from None
