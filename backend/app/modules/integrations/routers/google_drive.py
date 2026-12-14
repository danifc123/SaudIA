"""Rotas REST do Google Drive: /api/v1/integrations/google-drive. Exclusivas do profissional.

A única rota sem login é o `callback`: o Google devolve o navegador sem cabeçalho de
autorização, então o profissional é identificado pelo `state` assinado.
"""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.modules.identity.models import Role, User
from app.modules.identity.services.authorization import require_roles
from app.modules.integrations.models import DriveFile
from app.modules.integrations.schemas.google_drive import (
    DRIVE_ID_PATTERN,
    NOT_CONNECTED,
    AuthorizationResponse,
    ConnectionResponse,
    DriveFileResponse,
    FolderChoiceRequest,
    FolderResponse,
    PatientLinkRequest,
    SyncAccepted,
)
from app.modules.integrations.services.drive_connection_service import (
    ConnectionStatus,
    DriveConnectionService,
    DriveNotConfiguredError,
    InvalidFolderError,
    NoFolderError,
    NotConnectedError,
    SyncInProgressError,
    complete_from_callback,
)
from app.modules.integrations.services.drive_file_service import (
    DriveFileNotFoundError,
    DriveFileService,
    reason_for,
)
from app.modules.integrations.services.google_drive_client import (
    DriveError,
    DriveFolder,
    GoogleDriveClient,
)
from app.modules.integrations.services.oauth_state import InvalidOAuthStateError
from app.modules.patients.services.patient_service import PatientNotFoundError, PatientService
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/integrations/google-drive", tags=["google-drive"])

Professional = Annotated[User, Depends(require_roles(Role.PROFISSIONAL))]
Clock = Annotated[Callable[[], datetime], Depends(get_clock)]


def get_drive_client() -> GoogleDriveClient | None:
    """Cliente do Google da requisição. None faz o service criar o cliente real (ponto de teste)."""
    return None


def get_drive_connection_service(
    user: Professional,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[GoogleDriveClient | None, Depends(get_drive_client)],
    clock: Clock,
) -> DriveConnectionService:
    """Liga o profissional logado ao banco (RLS) e monta o service da conexão."""
    bind_current_user(session, user.id)
    return DriveConnectionService(session, user.id, settings, client=client, now=clock)


def get_drive_file_service(
    user: Professional,
    session: Annotated[Session, Depends(get_session)],
    clock: Clock,
) -> DriveFileService:
    """Liga o profissional logado ao banco (RLS) e monta o service dos arquivos."""
    bind_current_user(session, user.id)
    return DriveFileService(session, user.id, PatientService(session, user.id, clock))


ConnectionDep = Annotated[DriveConnectionService, Depends(get_drive_connection_service)]
FileDep = Annotated[DriveFileService, Depends(get_drive_file_service)]


def _not_configured() -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Integração com o Drive indisponível")


def _not_connected() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "Conecte o Google Drive antes de continuar")


def _file_not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado")


def _patient_not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Paciente não encontrado")


def _google_failed(erro: DriveError) -> HTTPException:
    """Falha do Google vira 502 com o código padronizado, sem a mensagem original."""
    return HTTPException(status.HTTP_502_BAD_GATEWAY, erro.code)


def _connection_response(state: ConnectionStatus) -> ConnectionResponse:
    """Monta a resposta da conexão; sem conexão, o estado é `not_connected`."""
    connection = state.connection
    return ConnectionResponse(
        status=connection.status if connection else NOT_CONNECTED,
        folder_id=connection.folder_id if connection else None,
        folder_name=connection.folder_name if connection else None,
        last_sync_at=connection.last_sync_at if connection else None,
        last_sync_status=connection.last_sync_status if connection else None,
        last_error_code=connection.last_error_code if connection else None,
        identified_files=state.identified,
        unidentified_files=state.unidentified,
    )


def _file_response(file: DriveFile) -> DriveFileResponse:
    """Monta a resposta do arquivo; o motivo só aparece quando não há paciente."""
    return DriveFileResponse(
        id=file.id,
        name=file.name,
        size_bytes=file.size_bytes,
        modified_at=file.modified_at,
        patient_id=file.patient_id,
        association_source=file.association_source,
        unidentified_reason=reason_for(file),
    )


def _folder_response(folder: DriveFolder) -> FolderResponse:
    return FolderResponse(id=folder.id, name=folder.name)


def _redirect(settings: Settings, outcome: Literal["connected", "error"]) -> RedirectResponse:
    """Redireciona o navegador ao frontend só com o resultado, sem nenhum detalhe."""
    return RedirectResponse(
        f"{settings.frontend_url}?{urlencode({'drive': outcome})}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


# region Autorização
@router.post("/authorization")
def start_authorization(service: ConnectionDep) -> AuthorizationResponse:
    """Retorna a URL de autorização do Google para o profissional conectar o Drive."""
    try:
        return AuthorizationResponse(authorization_url=service.start_authorization())
    except DriveNotConfiguredError:
        raise _not_configured() from None


@router.get("/callback")
def authorization_callback(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[GoogleDriveClient | None, Depends(get_drive_client)],
    clock: Clock,
    state: str | None = None,
    code: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Recebe o retorno do Google (sem login) e redireciona ao frontend com o resultado."""
    if not settings.google_drive_configured:
        raise _not_configured()
    if error is not None or code is None or state is None:
        return _redirect(settings, "error")
    try:
        complete_from_callback(session, settings, state, code, client=client, now=clock)
    except (InvalidOAuthStateError, DriveError):
        session.rollback()
        return _redirect(settings, "error")
    return _redirect(settings, "connected")


# endregion


# region Conexão, pasta e sincronização
@router.get("")
def get_connection(service: ConnectionDep) -> ConnectionResponse:
    """Retorna o estado da conexão, da pasta e da última sincronização."""
    return _connection_response(service.status())


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(service: ConnectionDep) -> Response:
    """Desconecta o Drive: revoga o acesso e apaga a conexão e o índice de arquivos."""
    service.disconnect()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/folders")
def list_folders(
    service: ConnectionDep,
    parent: Annotated[str | None, Query(pattern=DRIVE_ID_PATTERN)] = None,
) -> list[FolderResponse]:
    """Lista as pastas do Drive (raiz ou dentro de `parent`) para escolher a pasta dos laudos."""
    try:
        return [_folder_response(folder) for folder in service.list_folders(parent)]
    except NotConnectedError:
        raise _not_connected() from None
    except DriveError as erro:
        raise _google_failed(erro) from None


@router.put("/folder")
def choose_folder(body: FolderChoiceRequest, service: ConnectionDep) -> ConnectionResponse:
    """Define a pasta que será sincronizada, depois de conferir que ela existe no Drive."""
    try:
        service.choose_folder(body.folder_id)
    except NotConnectedError:
        raise _not_connected() from None
    except InvalidFolderError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Pasta não encontrada no Drive"
        ) from None
    except DriveError as erro:
        raise _google_failed(erro) from None
    return _connection_response(service.status())


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
def request_sync(service: ConnectionDep) -> SyncAccepted:
    """Enfileira a sincronização da pasta; o trabalho roda em segundo plano."""
    try:
        return SyncAccepted(job_id=service.request_sync())
    except DriveNotConfiguredError:
        raise _not_configured() from None
    except NotConnectedError:
        raise _not_connected() from None
    except NoFolderError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Escolha a pasta antes de sincronizar"
        ) from None
    except SyncInProgressError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Já existe uma sincronização em andamento"
        ) from None


# endregion


# region Arquivos
@router.get("/files")
def list_files(
    service: FileDep,
    association: Annotated[Literal["identified", "unidentified"] | None, Query()] = None,
    patient_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[DriveFileResponse]:
    """Lista os arquivos indexados, com filtro por situação e por paciente."""
    identified = None if association is None else association == "identified"
    files = service.list_files(
        identified=identified, patient_id=patient_id, limit=limit, offset=offset
    )
    return [_file_response(file) for file in files]


@router.put("/files/{file_id}/patient")
def associate_file(
    file_id: uuid.UUID, body: PatientLinkRequest, service: FileDep
) -> DriveFileResponse:
    """Associa manualmente o arquivo a um paciente do profissional."""
    try:
        return _file_response(service.associate(file_id, body.patient_id))
    except DriveFileNotFoundError:
        raise _file_not_found() from None
    except PatientNotFoundError:
        raise _patient_not_found() from None


@router.delete("/files/{file_id}/patient")
def unassociate_file(file_id: uuid.UUID, service: FileDep) -> DriveFileResponse:
    """Desfaz a associação do arquivo; a regra automática não a refaz."""
    try:
        return _file_response(service.unassociate(file_id))
    except DriveFileNotFoundError:
        raise _file_not_found() from None


# endregion
