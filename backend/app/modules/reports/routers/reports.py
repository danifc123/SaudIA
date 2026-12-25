"""Rotas REST de laudos: /api/v1/reports. Exclusivas do profissional dono."""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.identity.services.authorization import CurrentProfessional
from app.modules.integrations.services.drive_file_service import DriveFileService
from app.modules.patients.services.patient_service import PatientNotFoundError, PatientService
from app.modules.reports.schemas.reports import (
    ReportAccepted,
    ReportCreateRequest,
    ReportDetail,
    ReportEditRequest,
    ReportStatus,
    ReportSummary,
)
from app.modules.reports.services.report_content import ContentUnreadableError
from app.modules.reports.services.report_service import (
    CredentialMissingError,
    FilesNotConfirmedError,
    InvalidFilesError,
    InvalidReportStateError,
    InvalidValuesError,
    ReportNotFoundError,
    ReportService,
)
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import (
    InvalidStateError,
    TemplateNotFoundError,
    TemplateService,
)
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def get_report_service(
    user: CurrentProfessional,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> ReportService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    key = settings.encryption_key
    credentials = AICredentialService.from_settings(session, user.id, settings)
    patients = PatientService(session, user.id, clock)
    return ReportService(
        session,
        user.id,
        key,
        TemplateService(session, user.id, key, credentials, clock),
        TemplateAssetService(session, user.id, key),
        patients,
        DriveFileService(session, user.id, patients),
        credentials,
        clock,
    )


ServiceDep = Annotated[ReportService, Depends(get_report_service)]


def _not_found() -> HTTPException:
    """Monta o 404 padrão, igual para laudo inexistente e de outro profissional."""
    return HTTPException(status.HTTP_404_NOT_FOUND, "Laudo não encontrado")


def _conflict(message: str) -> HTTPException:
    """Monta o 409 (estado do laudo não permite a operação) com a mensagem dada."""
    return HTTPException(status.HTTP_409_CONFLICT, message)


def _unprocessable(message: str) -> HTTPException:
    """Monta o 422 (dados do pedido inválidos) com a mensagem dada."""
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def _detail(service: ReportService, report_id: uuid.UUID) -> ReportDetail:
    """Consulta o laudo com o conteúdo e monta a resposta, traduzindo os erros em HTTP."""
    try:
        report, content = service.get_with_content(report_id)
    except ReportNotFoundError:
        raise _not_found() from None
    except ContentUnreadableError:
        raise _conflict("Não foi possível ler o conteúdo do laudo") from None
    return ReportDetail.of(report, content)


# region Criação
@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_report(body: ReportCreateRequest, service: ServiceDep) -> ReportAccepted:
    """Cria o laudo com os arquivos confirmados e enfileira a geração do rascunho."""
    try:
        report = service.create(
            template_id=body.template_id,
            patient_id=body.patient_id,
            file_ids=body.file_ids,
            files_confirmed=body.files_confirmed,
        )
    except FilesNotConfirmedError:
        raise _unprocessable("Confirme de 1 a 10 arquivos do paciente") from None
    except TemplateNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Modelo não encontrado") from None
    except InvalidStateError:
        raise _conflict("Só um modelo confirmado pode gerar laudos") from None
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paciente não encontrado") from None
    except InvalidFilesError:
        raise _unprocessable("Há arquivos que não são deste paciente") from None
    except CredentialMissingError:
        raise _conflict("Cadastre a credencial de IA antes de gerar um laudo") from None
    return ReportAccepted.of(report)


# endregion


# region Consulta e revisão
@router.get("")
def list_reports(
    service: ServiceDep,
    status_filter: Annotated[ReportStatus | None, Query(alias="status")] = None,
    patient_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ReportSummary]:
    """Lista os laudos do profissional, sem o conteúdo, com filtros de estado e de paciente."""
    reports = service.list_reports(
        status=status_filter, patient_id=patient_id, limit=limit, offset=offset
    )
    return [ReportSummary.model_validate(report) for report in reports]


@router.get("/{report_id}")
def get_report(report_id: uuid.UUID, service: ServiceDep) -> ReportDetail:
    """Consulta o laudo com estrutura, valores, campos em branco e trilha dos arquivos."""
    return _detail(service, report_id)


@router.patch("/{report_id}")
def edit_report(report_id: uuid.UUID, body: ReportEditRequest, service: ServiceDep) -> ReportDetail:
    """Edita valores de campos variáveis; um laudo aprovado volta a rascunho."""
    try:
        service.update_values(report_id, body.values)
    except ReportNotFoundError:
        raise _not_found() from None
    except InvalidReportStateError:
        raise _conflict("Só rascunho ou laudo aprovado pode ser editado") from None
    except InvalidValuesError as erro:
        campos = ", ".join(erro.field_ids)
        raise _unprocessable(f"Campos inválidos, fixos ou desconhecidos: {campos}") from None
    except ContentUnreadableError:
        raise _conflict("Não foi possível ler o conteúdo do laudo") from None
    return _detail(service, report_id)


@router.post("/{report_id}/approve")
def approve_report(report_id: uuid.UUID, service: ServiceDep) -> ReportSummary:
    """Aprova o rascunho depois da revisão do profissional."""
    try:
        return ReportSummary.model_validate(service.approve(report_id))
    except ReportNotFoundError:
        raise _not_found() from None
    except InvalidReportStateError:
        raise _conflict("Só um rascunho pode ser aprovado") from None


@router.post("/{report_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_report(report_id: uuid.UUID, service: ServiceDep) -> ReportAccepted:
    """Repete a geração de um laudo falho com os mesmos arquivos."""
    try:
        return ReportAccepted.of(service.retry(report_id))
    except ReportNotFoundError:
        raise _not_found() from None
    except InvalidReportStateError:
        raise _conflict("Só um laudo com falha pode ser gerado de novo") from None
    except ContentUnreadableError:
        raise _conflict("Não foi possível ler o conteúdo do laudo") from None


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: uuid.UUID, service: ServiceDep) -> Response:
    """Exclui definitivamente o laudo e todo o seu conteúdo, em qualquer estado."""
    try:
        service.delete(report_id)
    except ReportNotFoundError:
        raise _not_found() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# endregion
