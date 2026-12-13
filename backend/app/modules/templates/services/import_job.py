"""Executor da tarefa `template.import`: extrai a estrutura do modelo com a IA do profissional.

Contrato com o runner: o que o executor grava é desfeito se ele levantar erro. Por isso erro
repetível com tentativas sobrando levanta (nada fica gravado e o modelo segue "importando"),
e erro permanente ou última tentativa grava "failed" com o código e retorna normalmente.
"""

import logging
import uuid

import httpx
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import (
    AICredentialNotFoundError,
    AICredentialService,
)
from app.modules.templates.models import Template
from app.modules.templates.models.template import FAILED, IMPORTING, REVIEW
from app.modules.templates.repositories.template_repository import TemplateRepository
from app.modules.templates.services.extraction_prompt import build_request, parse_structure
from app.modules.templates.services.pdf import InvalidPdfError, render_pages
from app.modules.templates.services.template_service import IMPORT_JOB
from app.shared.ai.errors import AIError, AIInvalidResponseError
from app.shared.crypto import DecryptionError, decrypt_bytes
from app.shared.jobs.errors import RetryableJobError
from app.shared.jobs.models import Job
from app.shared.jobs.registry import JobHandler, JobRegistry

logger = logging.getLogger("saudia.templates")

PDF_UNREADABLE = "pdf_unreadable"
CREDENTIAL_MISSING = "credential_missing"


class _ImportFailedError(Exception):
    """Falha de importação com código padronizado e indicação de nova tentativa."""

    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


def make_import_handler(
    encryption_key: str, *, allow_fake: bool, http_client: httpx.Client | None = None
) -> JobHandler:
    """Cria o executor da importação. Retorna a função (session, job) -> resultado."""

    def handler(session: Session, job: Job) -> dict[str, object]:
        try:
            template_id = uuid.UUID(str(job.payload["template_id"]))
        except (KeyError, ValueError):
            return {"status": "skipped"}  # payload malformado: repetir não adianta
        template = TemplateRepository(session).get(job.owner_id, template_id)
        if template is None or template.status != IMPORTING:
            return {"status": "skipped"}  # modelo apagado ou já tratado
        try:
            _extract(session, template, encryption_key, allow_fake, http_client)
        except _ImportFailedError as falha:
            if falha.retryable and job.attempts < job.max_attempts:
                raise RetryableJobError(falha.code) from None
            template.status = FAILED
            template.error_code = falha.code
            logger.info(
                "event=template_import template=%s status=%s code=%s",
                template.id,
                FAILED,
                falha.code,
            )
            return {"status": FAILED, "error": falha.code}
        logger.info("event=template_import template=%s status=%s code=-", template.id, REVIEW)
        return {"status": REVIEW}

    return handler


def register(
    registry: JobRegistry,
    encryption_key: str,
    *,
    allow_fake: bool,
    http_client: httpx.Client | None = None,
) -> None:
    """Registra o executor `template.import` no registro do worker."""
    registry.register(
        IMPORT_JOB,
        make_import_handler(encryption_key, allow_fake=allow_fake, http_client=http_client),
    )


def _extract(
    session: Session,
    template: Template,
    key: str,
    allow_fake: bool,
    http_client: httpx.Client | None,
) -> None:
    """Renderiza o original, consulta a IA e grava a estrutura. Levanta _ImportFailedError."""
    try:
        if template.original_encrypted is None:
            raise _ImportFailedError(PDF_UNREADABLE)
        images = render_pages(decrypt_bytes(template.original_encrypted, key))
    except (InvalidPdfError, DecryptionError):
        raise _ImportFailedError(PDF_UNREADABLE) from None
    credentials = AICredentialService(
        session, template.owner_id, key, allow_fake=allow_fake, http_client=http_client
    )
    try:
        response = credentials.provider().generate(build_request(images))
    except AICredentialNotFoundError:
        raise _ImportFailedError(CREDENTIAL_MISSING) from None
    except AIError as erro:
        raise _ImportFailedError(erro.code, retryable=erro.retryable) from None
    try:
        structure = parse_structure(response.text)
    except AIInvalidResponseError as erro:  # a IA pode acertar na próxima tentativa
        raise _ImportFailedError(erro.code, retryable=True) from None
    template.content = structure.model_dump(mode="json")
    template.status = REVIEW
    template.error_code = None
