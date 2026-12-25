"""Regras de negócio dos modelos de laudo. Age sempre em nome de um único profissional (o dono).

Estados: importing -> review | failed; review -> confirmed; editar a estrutura volta a review;
reimportar volta a importing. Só `confirmed` fica apto a gerar laudos.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.models import Template
from app.modules.templates.models.template import CONFIRMED, IMPORTING, NAME_MAX_LENGTH, REVIEW
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.repositories.template_repository import TemplateRepository
from app.modules.templates.schemas.structure import ImageBlock, TemplateStructure
from app.modules.templates.services.pdf import inspect_pdf
from app.shared.crypto import decrypt_bytes, encrypt_bytes
from app.shared.jobs.service import JobService

IMPORT_JOB = "template.import"
ASSET_NOT_FOUND_MESSAGE = "Estrutura inválida: imagem do modelo não encontrada"

logger = logging.getLogger("saudia.templates")


class TemplateNotFoundError(Exception):
    """Modelo inexistente ou de outro profissional (indistinguíveis de propósito)."""


class DeclarationRequiredError(Exception):
    """O profissional não declarou que o PDF não contém dado de paciente."""


class CredentialMissingError(Exception):
    """O profissional ainda não cadastrou a credencial de IA."""


class InvalidTemplateError(ValueError):
    """Nome ou estrutura fora das regras. A mensagem não traz o conteúdo enviado."""


class InvalidStateError(Exception):
    """A operação não vale para o estado atual do modelo."""


class OriginalNotFoundError(Exception):
    """O PDF original não existe (nunca guardado ou já apagado)."""


def normalize_name(name: str) -> str:
    """Remove espaços das pontas e repetidos. Levanta InvalidTemplateError se ficar vazio."""
    normalized = " ".join(name.split())
    if not normalized or len(normalized) > NAME_MAX_LENGTH:
        raise InvalidTemplateError(
            f"O nome do modelo é obrigatório e tem até {NAME_MAX_LENGTH} caracteres"
        )
    return normalized


@dataclass(frozen=True)
class ConfirmedTemplate:
    """Nome e estrutura validada de um modelo confirmado, para quem gera laudos."""

    name: str
    structure: TemplateStructure


class TemplateService:
    """Casos de uso de modelos de um profissional."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        encryption_key: str,
        credentials: AICredentialService,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._session = session
        self._owner_id = owner_id
        self._key = encryption_key
        self._credentials = credentials
        self._now = now
        self._templates = TemplateRepository(session)
        self._assets = TemplateAssetRepository(session)
        self._jobs = JobService(session, owner_id, now)

    # region Consultas

    def get(self, template_id: uuid.UUID) -> Template:
        """Retorna o modelo do dono. Levanta TemplateNotFoundError."""
        template = self._templates.get(self._owner_id, template_id)
        if template is None:
            raise TemplateNotFoundError
        return template

    def _get_locked(self, template_id: uuid.UUID) -> Template:
        """Como `get`, mas trava a linha: evita transições de estado concorrentes."""
        template = self._templates.get_for_update(self._owner_id, template_id)
        if template is None:
            raise TemplateNotFoundError
        return template

    def list_templates(self, *, status: str | None, limit: int, offset: int) -> list[Template]:
        """Lista os modelos do dono, com filtro opcional de estado."""
        return self._templates.list_by_owner(
            self._owner_id, status=status, limit=limit, offset=offset
        )

    def confirmed_structure(self, template_id: uuid.UUID) -> ConfirmedTemplate:
        """Retorna nome e estrutura do modelo confirmado.

        Levanta TemplateNotFoundError (inexistente ou de outro dono) e InvalidStateError
        (modelo ainda não confirmado).
        """
        template = self.get(template_id)
        if template.status != CONFIRMED or template.content is None:
            raise InvalidStateError
        return ConfirmedTemplate(template.name, self._validate(template.content))

    def original(self, template_id: uuid.UUID) -> bytes:
        """Retorna o PDF original descriptografado. Levanta OriginalNotFoundError."""
        template = self.get(template_id)
        if template.original_encrypted is None:
            raise OriginalNotFoundError
        return decrypt_bytes(template.original_encrypted, self._key)

    # endregion

    # region Importação

    def create(self, name: str, pdf: bytes, *, declaration: bool) -> Template:
        """Cria o modelo "importando" e enfileira a extração. Retorna o modelo.

        Levanta DeclarationRequiredError, CredentialMissingError, InvalidPdfError,
        InvalidTemplateError ou DuplicateTemplateNameError; nesses casos nada é gravado.
        """
        if not declaration:
            raise DeclarationRequiredError
        clean_name = normalize_name(name)
        if not self._credentials.exists():
            raise CredentialMissingError
        pages = inspect_pdf(pdf)
        template = self._templates.add(
            Template(
                owner_id=self._owner_id,
                name=clean_name,
                status=IMPORTING,
                page_count=pages,
                original_encrypted=encrypt_bytes(pdf, self._key),
                declared_no_patient_data_at=self._now(),
            )
        )
        self._enqueue_import(template)
        self._session.commit()
        logger.info("event=template_created template=%s status=%s", template.id, template.status)
        return template

    def reimport(self, template_id: uuid.UUID) -> Template:
        """Repete a extração a partir do original guardado. Retorna o modelo "importando".

        Levanta OriginalNotFoundError, InvalidStateError ou CredentialMissingError.
        """
        template = self._get_locked(template_id)
        if template.original_encrypted is None:
            raise OriginalNotFoundError
        if template.status == IMPORTING:
            raise InvalidStateError
        if not self._credentials.exists():
            raise CredentialMissingError
        template.status = IMPORTING
        template.error_code = None
        template.confirmed_at = None
        self._assets.delete_extracted(self._owner_id, template.id)  # as enviadas permanecem
        self._drop_dangling_assets(template)
        self._enqueue_import(template)
        self._session.commit()
        logger.info("event=template_reimport template=%s status=%s", template.id, template.status)
        return template

    # endregion

    # region Revisão

    def update(
        self,
        template_id: uuid.UUID,
        *,
        name: str | None = None,
        content: dict[str, Any] | None = None,
    ) -> Template:
        """Altera nome e/ou estrutura. Editar a estrutura volta o modelo para revisão.

        Levanta InvalidStateError (só em revisão ou confirmado), InvalidTemplateError ou
        DuplicateTemplateNameError; nesses casos o modelo permanece como estava.
        """
        template = self._get_locked(template_id)
        if template.status not in (REVIEW, CONFIRMED):
            raise InvalidStateError
        structure = self._validate(content) if content is not None else None
        if structure is not None:
            self._check_assets(template.id, structure)
        if name is not None:
            self._templates.update_name(template, normalize_name(name))
        if structure is not None:
            template.content = structure.model_dump(mode="json")
            template.status = REVIEW
            template.confirmed_at = None
        self._templates.save(template)
        self._session.commit()
        return template

    def confirm(self, template_id: uuid.UUID) -> Template:
        """Confirma o modelo revisado. Levanta InvalidStateError se não estiver em revisão."""
        template = self._get_locked(template_id)
        if template.status != REVIEW or template.content is None:
            raise InvalidStateError
        template.status = CONFIRMED
        template.confirmed_at = self._now()
        self._templates.save(template)
        self._session.commit()
        logger.info("event=template_confirmed template=%s status=%s", template.id, template.status)
        return template

    # endregion

    # region Exclusão

    def delete_original(self, template_id: uuid.UUID) -> None:
        """Apaga só o PDF original; o modelo e a estrutura continuam."""
        self._templates.clear_original(self._get_locked(template_id))
        self._session.commit()

    def delete(self, template_id: uuid.UUID) -> None:
        """Exclui definitivamente o modelo, com a estrutura e o PDF original."""
        self._templates.delete(self.get(template_id))
        self._session.commit()

    # endregion

    def _enqueue_import(self, template: Template) -> None:
        """Enfileira a extração e guarda o id da tarefa. O payload leva só o identificador."""
        job = self._jobs.enqueue(IMPORT_JOB, {"template_id": str(template.id)}, max_attempts=3)
        template.import_job_id = job.id
        self._templates.save(template)

    def _drop_dangling_assets(self, template: Template) -> None:
        """Tira da estrutura a ligação com imagens que não existem mais (as extraídas apagadas)."""
        if template.content is None:
            return
        structure = self._validate(template.content)
        existing = self._assets.ids_of_template(self._owner_id, template.id)
        for block in structure.walk_blocks():
            if isinstance(block, ImageBlock) and block.asset_id not in (None, *existing):
                block.asset_id = None
        template.content = structure.model_dump(mode="json")

    def _check_assets(self, template_id: uuid.UUID, structure: TemplateStructure) -> None:
        """Exige que toda imagem citada seja do modelo; o erro é o mesmo para qualquer outro caso.

        Levanta InvalidTemplateError sem distinguir imagem inexistente, de outro modelo ou de
        outro dono.
        """
        wanted = set(structure.asset_ids())
        if wanted and not wanted <= self._assets.ids_of_template(self._owner_id, template_id):
            raise InvalidTemplateError(ASSET_NOT_FOUND_MESSAGE)

    @staticmethod
    def _validate(content: dict[str, Any]) -> TemplateStructure:
        """Valida a estrutura e a retorna; levanta InvalidTemplateError sem o valor recebido."""
        try:
            return TemplateStructure.model_validate(content)
        except ValidationError as error:
            # Só local e motivo de cada falha; nunca o valor recebido.
            details = "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or 'estrutura'}: {e['msg']}"
                for e in error.errors()
            )
            raise InvalidTemplateError(f"Estrutura inválida: {details}") from None
