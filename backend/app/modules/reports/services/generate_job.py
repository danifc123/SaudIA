"""Executor da tarefa `report.generate`: gera o rascunho do laudo com a IA do profissional.

Contrato com o runner: o que o executor grava é desfeito se ele levantar erro. Por isso erro
repetível com tentativas sobrando levanta (nada fica gravado e o laudo segue "gerando"), e erro
permanente ou última tentativa grava "failed" com o código e retorna normalmente.

Privacidade: só o texto dos arquivos, já pseudonimizado, chega à IA. Nada de texto, nome,
valor de campo, prompt ou resposta vai a log; só identificadores, estados e códigos.
"""

import logging
import uuid

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.services.ai_credential_service import (
    AICredentialNotFoundError,
    AICredentialService,
)
from app.modules.integrations.services.drive_connection_service import (
    DriveConnectionService,
    DriveError,
    DriveNotConfiguredError,
    GoogleDriveClient,
    NotConnectedError,
)
from app.modules.integrations.services.drive_file_service import DriveFileService, PatientFile
from app.modules.patients.services.patient_service import PatientNotFoundError, PatientService
from app.modules.reports.models import Report
from app.modules.reports.models.report import DRAFT, FAILED, GENERATING
from app.modules.reports.repositories.report_repository import ReportRepository
from app.modules.reports.schemas.content import ReportContent, ReportFile
from app.modules.reports.services.corpus import (
    MAX_FILE_BYTES,
    Corpus,
    FileOutcome,
    NoUsableFilesError,
    collect_corpus,
)
from app.modules.reports.services.field_filling import build_request, parse_values
from app.modules.reports.services.report_content import (
    ContentUnreadableError,
    load_content,
    store_content,
)
from app.modules.reports.services.report_service import GENERATE_JOB
from app.shared.ai.errors import AIError, AIInvalidResponseError
from app.shared.jobs.errors import RetryableJobError
from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobHandler, JobRegistry
from app.shared.pseudonymization import Pseudonymizer, Subject

CONTENT_UNREADABLE = "content_unreadable"
CREDENTIAL_MISSING = "credential_missing"
DRIVE_NOT_CONNECTED = "drive_not_connected"
NO_USABLE_FILES = "no_usable_files"
PATIENT_NOT_FOUND = "patient_not_found"
PSEUDONYMIZATION_FAILED = "pseudonymization_failed"

logger = logging.getLogger("saudia.reports")


class _GenerationFailedError(Exception):
    """Falha da geração com código padronizado e indicação de nova tentativa."""

    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


def make_generate_handler(
    settings: Settings,
    *,
    drive_client: GoogleDriveClient | None = None,
    ai_http_client: httpx.Client | None = None,
) -> JobHandler:
    """Cria o executor da geração. Retorna a função (session, job) -> resultado."""

    def handler(session: Session, job: Job) -> dict[str, object]:
        try:
            report_id = uuid.UUID(str(job.payload["report_id"]))
        except (KeyError, ValueError):
            return {"status": "skipped"}  # payload malformado: repetir não adianta
        report = ReportRepository(session).get_for_update(job.owner_id, report_id)
        if report is None or report.status != GENERATING:
            return {"status": "skipped"}  # laudo apagado ou já tratado
        try:
            _generate(session, report, settings, drive_client, ai_http_client)
        except _GenerationFailedError as falha:
            if falha.retryable and job.attempts < job.max_attempts:
                raise RetryableJobError(falha.code) from None
            report.status = FAILED
            report.error_code = falha.code
            logger.info(
                "event=report_generated report=%s status=%s code=%s",
                report.id,
                FAILED,
                falha.code,
            )
            return {"status": FAILED, "error": falha.code}
        logger.info("event=report_generated report=%s status=%s code=-", report.id, DRAFT)
        return {"status": DRAFT}

    return handler


def register(
    registry: JobRegistry,
    settings: Settings,
    *,
    drive_client: GoogleDriveClient | None = None,
    ai_http_client: httpx.Client | None = None,
) -> None:
    """Registra o executor `report.generate` no registro do worker."""
    registry.register(
        GENERATE_JOB,
        make_generate_handler(settings, drive_client=drive_client, ai_http_client=ai_http_client),
    )


def _generate(
    session: Session,
    report: Report,
    settings: Settings,
    drive_client: GoogleDriveClient | None,
    ai_http_client: httpx.Client | None,
) -> None:
    """Gera o rascunho do laudo e o grava. Levanta _GenerationFailedError."""
    key = settings.encryption_key
    try:
        content = load_content(report, key)
        patient = PatientService(session, report.owner_id).get(report.patient_id)
    except ContentUnreadableError:
        raise _GenerationFailedError(CONTENT_UNREADABLE) from None
    except PatientNotFoundError:
        raise _GenerationFailedError(PATIENT_NOT_FOUND) from None
    corpus = _read_corpus(session, report, content, settings, drive_client)
    content.files = _trail(corpus.outcomes)
    pseudonymizer = Pseudonymizer(
        Subject(patient.name, patient.identification_number, patient.birth_date)
    )
    documents = [pseudonymizer.apply(text) for text in corpus.texts]
    if any(pseudonymizer.leaked(document) for document in documents):
        raise _GenerationFailedError(PSEUDONYMIZATION_FAILED)
    credentials = AICredentialService(
        session,
        report.owner_id,
        key,
        allow_fake=not settings.is_production,
        http_client=ai_http_client,
    )
    content.values = _ask_ai(credentials, content, documents, pseudonymizer)
    store_content(report, content, key)
    report.status = DRAFT
    report.error_code = None


def _ask_ai(
    credentials: AICredentialService,
    content: ReportContent,
    documents: list[str],
    pseudonymizer: Pseudonymizer,
) -> dict[str, str | None]:
    """Pede à IA os campos variáveis e devolve os valores restaurados e validados."""
    fields = content.structure.fields
    try:
        response = credentials.provider().generate(build_request(fields, documents))
    except AICredentialNotFoundError:
        raise _GenerationFailedError(CREDENTIAL_MISSING) from None
    except AIError as erro:
        raise _GenerationFailedError(erro.code, retryable=erro.retryable) from None
    try:
        return parse_values(response.text, fields, pseudonymizer.restore)
    except AIInvalidResponseError as erro:  # a IA pode acertar na próxima tentativa
        raise _GenerationFailedError(erro.code, retryable=True) from None


def _read_corpus(
    session: Session,
    report: Report,
    content: ReportContent,
    settings: Settings,
    drive_client: GoogleDriveClient | None,
) -> Corpus:
    """Baixa os arquivos confirmados, um por vez, e devolve o texto aproveitável.

    Se nada servir, grava a trilha dos motivos no laudo antes de falhar.
    """
    owner_id = report.owner_id
    drive_files = DriveFileService(session, owner_id, PatientService(session, owner_id))
    connection = DriveConnectionService(session, owner_id, settings, client=drive_client)

    def read(file_id: uuid.UUID) -> bytes:
        drive_files.files_of_patient(report.patient_id, [file_id])  # ainda é do paciente?
        return connection.read_file(file_id, max_bytes=MAX_FILE_BYTES)

    files = [PatientFile(file.id, file.name, None) for file in content.files]
    try:
        return collect_corpus(files, read)
    except NoUsableFilesError as erro:
        content.files = _trail(erro.outcomes)
        store_content(report, content, settings.encryption_key)
        raise _GenerationFailedError(NO_USABLE_FILES) from None
    except (NotConnectedError, DriveNotConfiguredError):
        raise _GenerationFailedError(DRIVE_NOT_CONNECTED) from None
    except DriveError as erro:
        raise _GenerationFailedError(erro.code, retryable=erro.retryable) from None


def _trail(outcomes: tuple[FileOutcome, ...]) -> list[ReportFile]:
    """Converte a situação de cada arquivo na trilha guardada no laudo."""
    return [ReportFile(id=o.file_id, name=o.name, used=o.used, reason=o.reason) for o in outcomes]
