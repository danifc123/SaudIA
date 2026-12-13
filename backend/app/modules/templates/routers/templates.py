"""Rotas REST de modelos de laudo: /api/v1/templates. Exclusivas do profissional dono."""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.modules.identity.models import Role, User
from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.identity.services.authorization import require_roles
from app.modules.templates.models.template import NAME_MAX_LENGTH
from app.modules.templates.repositories.template_repository import DuplicateTemplateNameError
from app.modules.templates.schemas.templates import (
    TemplateAccepted,
    TemplateDetail,
    TemplateStatus,
    TemplateSummary,
    TemplateUpdateRequest,
)
from app.modules.templates.services.pdf import MAX_PDF_BYTES, InvalidPdfError
from app.modules.templates.services.template_service import (
    CredentialMissingError,
    DeclarationRequiredError,
    InvalidStateError,
    InvalidTemplateError,
    OriginalNotFoundError,
    TemplateNotFoundError,
    TemplateService,
)
from app.shared.crypto import DecryptionError
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])

_PDF_MESSAGES = {
    "not_pdf": "O arquivo enviado não é um PDF",
    "too_large": "O PDF excede o tamanho máximo de 10 MB",
    "too_many_pages": "O PDF excede o máximo de 10 páginas",
    "unreadable": "Não foi possível ler o PDF (corrompido ou protegido)",
}


def get_template_service(
    user: Annotated[User, Depends(require_roles(Role.PROFISSIONAL))],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> TemplateService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    credentials = AICredentialService.from_settings(session, user.id, settings)
    return TemplateService(session, user.id, settings.encryption_key, credentials, clock)


ServiceDep = Annotated[TemplateService, Depends(get_template_service)]


def _not_found() -> HTTPException:
    """Monta o 404 padrão, igual para modelo inexistente e de outro profissional."""
    return HTTPException(status.HTTP_404_NOT_FOUND, "Modelo não encontrado")


def _conflict(message: str) -> HTTPException:
    """Monta um 409 com a mensagem informada."""
    return HTTPException(status.HTTP_409_CONFLICT, message)


def _unprocessable(message: str) -> HTTPException:
    """Monta um 422 com a mensagem informada, sem o conteúdo enviado."""
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


# region Envio e importação
@router.post("", status_code=status.HTTP_202_ACCEPTED)
def import_template(
    service: ServiceDep,
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(max_length=NAME_MAX_LENGTH)],
    declaration: Annotated[bool, Form()] = False,
) -> TemplateAccepted:
    """Recebe o PDF do modelo e enfileira a extração; não processa o PDF na requisição."""
    data = file.file.read(MAX_PDF_BYTES + 1)  # lê um byte além do limite para detectar excesso
    try:
        template = service.create(name, data, declaration=declaration)
    except DeclarationRequiredError:
        raise _unprocessable("Declare que o PDF não contém dado de paciente") from None
    except InvalidPdfError as erro:
        raise _unprocessable(_PDF_MESSAGES[erro.reason]) from None
    except InvalidTemplateError as erro:
        raise _unprocessable(str(erro)) from None
    except CredentialMissingError:
        raise _conflict("Cadastre a credencial de IA antes de importar um modelo") from None
    except DuplicateTemplateNameError:
        raise _conflict("Já existe um modelo com este nome") from None
    return TemplateAccepted.of(template)


@router.post("/{template_id}/reimport", status_code=status.HTTP_202_ACCEPTED)
def reimport_template(template_id: uuid.UUID, service: ServiceDep) -> TemplateAccepted:
    """Repete a extração a partir do PDF original guardado."""
    try:
        return TemplateAccepted.of(service.reimport(template_id))
    except TemplateNotFoundError:
        raise _not_found() from None
    except OriginalNotFoundError:
        raise _conflict("O PDF original não existe mais; envie o modelo de novo") from None
    except InvalidStateError:
        raise _conflict("O modelo já está sendo importado") from None
    except CredentialMissingError:
        raise _conflict("Cadastre a credencial de IA antes de importar um modelo") from None


# endregion


# region Consulta e revisão
@router.get("")
def list_templates(
    service: ServiceDep,
    status_filter: Annotated[TemplateStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TemplateSummary]:
    """Lista os modelos do profissional, com filtro opcional de estado."""
    templates = service.list_templates(status=status_filter, limit=limit, offset=offset)
    return [TemplateSummary.model_validate(t) for t in templates]


@router.get("/{template_id}")
def get_template(template_id: uuid.UUID, service: ServiceDep) -> TemplateDetail:
    """Consulta o modelo, com a estrutura e o estado da importação."""
    try:
        return TemplateDetail.model_validate(service.get(template_id))
    except TemplateNotFoundError:
        raise _not_found() from None


@router.patch("/{template_id}")
def update_template(
    template_id: uuid.UUID, body: TemplateUpdateRequest, service: ServiceDep
) -> TemplateDetail:
    """Altera o nome e/ou a estrutura. Editar a estrutura devolve o modelo para revisão."""
    try:
        template = service.update(template_id, **body.model_dump(exclude_unset=True))
    except TemplateNotFoundError:
        raise _not_found() from None
    except InvalidStateError:
        raise _conflict("O modelo só pode ser editado em revisão ou confirmado") from None
    except InvalidTemplateError as erro:
        raise _unprocessable(str(erro)) from None
    except DuplicateTemplateNameError:
        raise _conflict("Já existe um modelo com este nome") from None
    return TemplateDetail.model_validate(template)


@router.post("/{template_id}/confirm")
def confirm_template(template_id: uuid.UUID, service: ServiceDep) -> TemplateDetail:
    """Confirma o modelo revisado, tornando-o apto a gerar laudos."""
    try:
        return TemplateDetail.model_validate(service.confirm(template_id))
    except TemplateNotFoundError:
        raise _not_found() from None
    except InvalidStateError:
        raise _conflict("Só um modelo em revisão pode ser confirmado") from None


# endregion


# region Original e exclusão
@router.get("/{template_id}/original")
def download_original(template_id: uuid.UUID, service: ServiceDep) -> Response:
    """Entrega o PDF original descriptografado, sem cache e com nome de arquivo fixo."""
    try:
        pdf = service.original(template_id)
    except (TemplateNotFoundError, OriginalNotFoundError):
        raise _not_found() from None
    except DecryptionError:
        raise _conflict("Não foi possível ler o PDF original guardado") from None
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="original.pdf"',
        },
    )


@router.delete("/{template_id}/original", status_code=status.HTTP_204_NO_CONTENT)
def delete_original(template_id: uuid.UUID, service: ServiceDep) -> None:
    """Apaga o PDF original; o modelo e a estrutura continuam."""
    try:
        service.delete_original(template_id)
    except TemplateNotFoundError:
        raise _not_found() from None


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: uuid.UUID, service: ServiceDep) -> None:
    """Exclui definitivamente o modelo, com a estrutura e o PDF original."""
    try:
        service.delete(template_id)
    except TemplateNotFoundError:
        raise _not_found() from None


# endregion
