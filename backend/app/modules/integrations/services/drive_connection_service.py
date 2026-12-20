"""Regras da conexão do profissional com o Google Drive. Age sempre em nome do dono.

Fluxo: `start_authorization` (URL do Google) -> `complete_authorization` (retorno do Google)
-> `choose_folder` -> `request_sync` (tarefa na fila). O token de atualização fica cifrado;
o de acesso só existe em memória durante a chamada. Nada aqui lê o conteúdo de arquivos.
"""

import hmac
import logging
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.integrations.models import DriveConnection
from app.modules.integrations.models.drive_connection import CONNECTED, NEEDS_RECONNECT
from app.modules.integrations.repositories.drive_connection_repository import (
    DriveConnectionRepository,
)
from app.modules.integrations.repositories.drive_file_repository import DriveFileRepository
from app.modules.integrations.services.drive_file_service import DriveFileNotFoundError
from app.modules.integrations.services.google_drive_client import (
    DriveAuthRevokedError,
    DriveError,
    DriveFileTooLargeError,
    DriveFolder,
    DriveFolderNotFoundError,
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.integrations.services.oauth_state import (
    STATE_MINUTES,
    InvalidOAuthStateError,
    issue_state,
    read_state,
)
from app.shared.crypto import decrypt, encrypt
from app.shared.jobs.service import JobNotFoundError, JobService
from app.shared.rls import bind_current_user
from app.shared.security import hash_token

# Superfície pública para outros módulos: erros e cliente do Drive, sem importar os internos.
__all__ = [
    "DriveConnectionService",
    "DriveError",
    "DriveFileTooLargeError",
    "DriveFolderNotFoundError",
    "DriveNotConfiguredError",
    "GoogleDriveClient",
    "NotConnectedError",
]

SYNC_JOB = "drive.sync"
SYNC_MAX_ATTEMPTS = 3
ACTIVE_JOB_STATUSES = ("pending", "running")

logger = logging.getLogger("saudia.integrations")


class DriveNotConfiguredError(Exception):
    """As variáveis do app OAuth do Google não estão configuradas no ambiente."""


class NotConnectedError(Exception):
    """O profissional não tem uma conexão ativa (inexistente, pendente ou a reconectar)."""


class NoFolderError(Exception):
    """A conexão ainda não tem pasta escolhida."""


class InvalidFolderError(Exception):
    """O identificador não é uma pasta existente e acessível."""


class SyncInProgressError(Exception):
    """Já existe uma sincronização pendente ou em andamento."""


@dataclass(frozen=True)
class ConnectionStatus:
    """Estado da conexão e totais do índice; `connection` é None quando não conectado."""

    connection: DriveConnection | None
    identified: int
    unidentified: int


def owner_from_state(state: str, settings: Settings, now: datetime) -> uuid.UUID:
    """Lê o profissional do estado do callback. Levanta InvalidOAuthStateError."""
    return read_state(state, settings.jwt_secret, now).owner_id


def complete_from_callback(
    session: Session,
    settings: Settings,
    state: str,
    code: str,
    *,
    client: GoogleDriveClient | None,
    now: Callable[[], datetime],
) -> None:
    """Conclui a conexão a partir do retorno do Google, que chega sem login.

    Identifica o profissional pelo `state`, liga-o ao banco (RLS) e conclui a autorização.
    Levanta InvalidOAuthStateError, DriveNotConfiguredError ou DriveError.
    """
    owner_id = owner_from_state(state, settings, now())
    bind_current_user(session, owner_id)
    service = DriveConnectionService(session, owner_id, settings, client=client, now=now)
    service.complete_authorization(state, code)


class DriveConnectionService:
    """Casos de uso da conexão com o Drive de um profissional."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        settings: Settings,
        *,
        client: GoogleDriveClient | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._session = session
        self._owner_id = owner_id
        self._settings = settings
        self._client = client
        self._now = now
        self._connections = DriveConnectionRepository(session)
        self._files = DriveFileRepository(session)
        self._jobs = JobService(session, owner_id, now)

    # region Autorização

    def start_authorization(self) -> str:
        """Prepara a conexão e retorna a URL de autorização do Google (com o estado assinado).

        Levanta DriveNotConfiguredError. Nenhum token é gravado nesta etapa.
        """
        client = self._google()
        connection = self._connections.get_for_update(self._owner_id) or self._connections.add(
            DriveConnection(owner_id=self._owner_id)
        )
        nonce = secrets.token_urlsafe(16)
        connection.oauth_nonce_hash = hash_token(nonce)
        connection.oauth_nonce_expires_at = self._now() + timedelta(minutes=STATE_MINUTES)
        self._session.commit()
        state = issue_state(self._owner_id, nonce, self._settings.jwt_secret, self._now())
        return client.authorization_url(state)

    def complete_authorization(self, state: str, code: str) -> None:
        """Conclui a conexão com o código do Google. Levanta InvalidOAuthStateError ou DriveError.

        O nonce é consumido (e confirmado) antes da troca: um estado só vale uma vez.
        """
        client = self._google()
        payload = read_state(state, self._settings.jwt_secret, self._now())
        connection = self._connections.get_for_update(self._owner_id)
        if payload.owner_id != self._owner_id or connection is None:
            raise InvalidOAuthStateError
        expected, expires = connection.oauth_nonce_hash, connection.oauth_nonce_expires_at
        valid = (
            expected is not None
            and expires is not None
            and expires > self._now()
            and hmac.compare_digest(expected, hash_token(payload.nonce))
        )
        if not valid:
            raise InvalidOAuthStateError
        connection.oauth_nonce_hash = None
        connection.oauth_nonce_expires_at = None
        self._session.commit()
        grant = client.exchange_code(code)
        connection.encrypted_refresh_token = encrypt(
            grant.refresh_token, self._settings.encryption_key
        )
        connection.status = CONNECTED
        connection.last_error_code = None
        self._session.commit()
        logger.info("event=drive_connected connection=%s status=%s", connection.id, CONNECTED)

    # endregion

    # region Consulta e pasta

    def status(self) -> ConnectionStatus:
        """Retorna a conexão do dono (ou None) e os totais de arquivos identificados e não."""
        connection = self._connections.get(self._owner_id)
        identified, unidentified = self._files.count_by_situation(self._owner_id)
        return ConnectionStatus(connection, identified, unidentified)

    def list_folders(self, parent: str | None) -> list[DriveFolder]:
        """Lista as pastas do Drive (raiz ou dentro de `parent`) para o profissional escolher.

        Levanta NotConnectedError (inclusive quando o Google recusa o token) ou DriveError.
        """
        connection = self._require_connected()
        access = self._access_token(connection)
        return self._google().list_folders(access, parent)

    def choose_folder(self, folder_id: str) -> DriveConnection:
        """Grava a pasta escolhida depois de conferir no Google que é uma pasta acessível.

        Levanta NotConnectedError ou InvalidFolderError (a pasta anterior não muda).
        """
        connection = self._require_connected()
        access = self._access_token(connection)
        try:
            folder = self._google().get_folder(access, folder_id)
        except DriveFolderNotFoundError:
            raise InvalidFolderError from None
        connection.folder_id = folder.id
        connection.folder_name = folder.name
        self._session.commit()
        return connection

    def read_file(self, file_id: uuid.UUID, *, max_bytes: int) -> bytes:
        """Baixa o conteúdo de um arquivo do índice do dono. Nada é gravado nem registrado.

        Confere o dono e o tamanho do índice antes de qualquer chamada ao Google. Levanta
        DriveFileNotFoundError (inexistente ou de outro dono), DriveFileTooLargeError,
        NotConnectedError (inclusive quando o Google recusa o token) ou outro DriveError.
        """
        file = self._files.get(self._owner_id, file_id)
        if file is None:
            raise DriveFileNotFoundError
        if file.size_bytes is not None and file.size_bytes > max_bytes:
            raise DriveFileTooLargeError
        connection = self._require_connected()
        access = self._access_token(connection)
        try:
            return self._google().download(access, file.drive_file_id, max_bytes=max_bytes)
        except DriveAuthRevokedError as erro:
            self._mark_needs_reconnect(connection, erro)
            raise NotConnectedError from None

    # endregion

    # region Sincronização e desconexão

    def request_sync(self) -> uuid.UUID:
        """Enfileira a sincronização e retorna o id da tarefa.

        Trava a linha da conexão para impedir duas ao mesmo tempo. Levanta
        DriveNotConfiguredError, NotConnectedError, NoFolderError ou SyncInProgressError.
        """
        self._google()
        connection = self._connections.get_for_update(self._owner_id)
        if connection is None or connection.status != CONNECTED:
            raise NotConnectedError
        if connection.folder_id is None:
            raise NoFolderError
        if connection.sync_job_id is not None and self._is_active(connection.sync_job_id):
            raise SyncInProgressError
        job = self._jobs.enqueue(SYNC_JOB, {}, max_attempts=SYNC_MAX_ATTEMPTS)
        connection.sync_job_id = job.id
        self._session.commit()
        return job.id

    def disconnect(self) -> None:
        """Revoga o token no Google (melhor esforço) e apaga a conexão e todo o índice."""
        connection = self._connections.get(self._owner_id)
        if connection is None:
            return
        self._revoke(connection)
        self._files.delete_all(self._owner_id)
        self._connections.delete(connection)
        self._session.commit()
        logger.info("event=drive_disconnected connection=%s status=-", connection.id)

    # endregion

    def _google(self) -> GoogleDriveClient:
        """Retorna o cliente do Google. Levanta DriveNotConfiguredError sem configuração."""
        if not self._settings.google_drive_configured:
            raise DriveNotConfiguredError
        if self._client is not None:
            return self._client
        self._client = GoogleDriveClient(GoogleOAuthConfig.from_settings(self._settings))
        return self._client

    def _require_connected(self) -> DriveConnection:
        connection = self._connections.get(self._owner_id)
        if connection is None or connection.status != CONNECTED:
            raise NotConnectedError
        return connection

    def _access_token(self, connection: DriveConnection) -> str:
        """Renova o token de acesso. Se o Google recusar, marca "precisa reconectar"."""
        refresh = decrypt(str(connection.encrypted_refresh_token), self._settings.encryption_key)
        try:
            return self._google().refresh_access_token(refresh)
        except DriveAuthRevokedError as erro:
            self._mark_needs_reconnect(connection, erro)
            raise NotConnectedError from None

    def _mark_needs_reconnect(self, connection: DriveConnection, error: DriveError) -> None:
        """Marca a conexão como "precisa reconectar" guardando só o código do erro."""
        connection.status = NEEDS_RECONNECT
        connection.last_error_code = error.code
        self._session.commit()

    def _revoke(self, connection: DriveConnection) -> None:
        """Pede a revogação ao Google; qualquer falha só gera log com o código."""
        if connection.encrypted_refresh_token is None:
            return
        try:
            token = decrypt(connection.encrypted_refresh_token, self._settings.encryption_key)
            self._google().revoke(token)
        except DriveError as erro:
            logger.info("event=drive_revoke_failed connection=%s code=%s", connection.id, erro.code)
        except DriveNotConfiguredError:
            logger.info("event=drive_revoke_skipped connection=%s code=-", connection.id)

    def _is_active(self, job_id: uuid.UUID) -> bool:
        try:
            return self._jobs.get(job_id).status in ACTIVE_JOB_STATUSES
        except JobNotFoundError:
            return False
