"""Executor da tarefa `drive.sync`: atualiza o índice de PDFs da pasta escolhida.

Contrato com o runner: o que o executor grava é desfeito se ele levantar erro. Por isso erro
repetível com tentativas sobrando levanta (o índice anterior fica intacto), e erro permanente
ou última tentativa grava o estado "failed" com o código e retorna normalmente. A listagem
inteira é lida na memória antes de qualquer escrita: falha no meio nunca deixa índice parcial.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.integrations.models import DriveConnection
from app.modules.integrations.models.drive_connection import (
    CONNECTED,
    NEEDS_RECONNECT,
    SYNC_FAILED,
    SYNC_OK,
)
from app.modules.integrations.repositories.drive_connection_repository import (
    DriveConnectionRepository,
)
from app.modules.integrations.services.drive_connection_service import SYNC_JOB
from app.modules.integrations.services.drive_file_service import (
    DriveFileService,
    ListingSummary,
)
from app.modules.integrations.services.google_drive_client import (
    DriveAuthRevokedError,
    DriveError,
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.patients.services.patient_service import PatientService
from app.shared.crypto import DecryptionError, decrypt
from app.shared.jobs.errors import RetryableJobError
from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobHandler, JobRegistry

MAX_FILES = 5000

logger = logging.getLogger("saudia.integrations")


def make_sync_handler(
    settings: Settings,
    *,
    client: GoogleDriveClient | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> JobHandler:
    """Cria o executor da sincronização. Retorna a função (session, job) -> resultado."""
    google = client or GoogleDriveClient(GoogleOAuthConfig.from_settings(settings))

    def handler(session: Session, job: Job) -> dict[str, object]:
        connection = DriveConnectionRepository(session).get_for_update(job.owner_id)
        if connection is None or connection.status != CONNECTED or connection.folder_id is None:
            return {"status": "skipped"}  # desconectada, a reconectar ou sem pasta
        try:
            summary = _synchronize(session, connection, google, settings, job.owner_id)
        except DriveError as erro:
            if erro.retryable and job.attempts < job.max_attempts:
                raise RetryableJobError(erro.code) from None
            if isinstance(erro, DriveAuthRevokedError):
                connection.status = NEEDS_RECONNECT
            connection.last_sync_status = SYNC_FAILED
            connection.last_error_code = erro.code
            logger.info(
                "event=drive_sync connection=%s status=%s code=%s",
                connection.id,
                SYNC_FAILED,
                erro.code,
            )
            return {"status": SYNC_FAILED, "error": erro.code}
        connection.last_sync_at = now()
        connection.last_sync_status = SYNC_OK
        connection.last_error_code = None
        logger.info("event=drive_sync connection=%s status=%s code=-", connection.id, SYNC_OK)
        return {
            "status": SYNC_OK,
            "added": summary.added,
            "removed": summary.removed,
            "identified": summary.identified,
            "unidentified": summary.unidentified,
        }

    return handler


def register(
    registry: JobRegistry, settings: Settings, *, client: GoogleDriveClient | None = None
) -> None:
    """Registra o executor `drive.sync` no registro do worker."""
    registry.register(SYNC_JOB, make_sync_handler(settings, client=client))


def _synchronize(
    session: Session,
    connection: DriveConnection,
    google: GoogleDriveClient,
    settings: Settings,
    owner_id: uuid.UUID,
) -> ListingSummary:
    """Renova o acesso, lista os PDFs da pasta e aplica ao índice. Levanta DriveError."""
    try:
        refresh = decrypt(str(connection.encrypted_refresh_token), settings.encryption_key)
    except DecryptionError:
        raise DriveAuthRevokedError from None  # token ilegível: só reconectando resolve
    access = google.refresh_access_token(refresh)
    pdfs = google.list_pdfs(access, str(connection.folder_id), max_files=MAX_FILES)
    files = DriveFileService(session, owner_id, PatientService(session, owner_id))
    return files.apply_listing(pdfs)
