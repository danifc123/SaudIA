"""Regras de negócio dos laudos. Age sempre em nome de um único profissional (o dono).

Estados: generating -> draft | failed; draft -> approved; failed -> generating (nova tentativa).
Só o texto dos arquivos confirmados chega à IA, pseudonimizado, e o rascunho sempre passa pela
revisão do profissional antes de ser aprovado.
"""

import logging
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.integrations.services.drive_file_service import (
    DriveFileNotFoundError,
    DriveFileService,
)
from app.modules.patients.services.patient_service import PatientService
from app.modules.reports.models import Report, ReportAsset
from app.modules.reports.models.report import APPROVED, DRAFT, FAILED, GENERATING
from app.modules.reports.repositories.report_asset_repository import ReportAssetRepository
from app.modules.reports.repositories.report_repository import ReportRepository
from app.modules.reports.schemas.content import ReportContent, ReportFile
from app.modules.reports.schemas.reports import MAX_FILES
from app.modules.reports.services.field_filling import InvalidValueError, check_value
from app.modules.reports.services.report_content import load_content, store_content
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import TemplateService
from app.shared.crypto import encrypt_bytes
from app.shared.jobs.service import JobService

GENERATE_JOB = "report.generate"
GENERATE_MAX_ATTEMPTS = 3

logger = logging.getLogger("saudia.reports")


class FilesNotConfirmedError(ValueError):
    """A lista de arquivos não foi confirmada, está vazia ou passa do máximo."""


class InvalidFilesError(ValueError):
    """Algum arquivo não é do paciente (ou não existe), sem distinguir o motivo."""


class InvalidReportStateError(Exception):
    """A operação não vale para o estado atual do laudo."""


class InvalidValuesError(ValueError):
    """Valor inválido, campo fixo ou campo inexistente. Leva só os ids dos campos."""

    def __init__(self, field_ids: Sequence[str]) -> None:
        super().__init__("Valores inválidos")
        self.field_ids = tuple(field_ids)


class ReportNotFoundError(Exception):
    """Laudo inexistente ou de outro profissional (indistinguíveis de propósito)."""


class CredentialMissingError(Exception):
    """O profissional ainda não cadastrou a credencial de IA."""


class ReportService:
    """Casos de uso de laudos de um profissional."""

    def __init__(
        self,
        session: Session,
        owner_id: uuid.UUID,
        encryption_key: str,
        templates: TemplateService,
        template_assets: TemplateAssetService,
        patients: PatientService,
        drive_files: DriveFileService,
        credentials: AICredentialService,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._session = session
        self._owner_id = owner_id
        self._key = encryption_key
        self._templates = templates
        self._template_assets = template_assets
        self._patients = patients
        self._drive_files = drive_files
        self._credentials = credentials
        self._now = now
        self._reports = ReportRepository(session)
        self._report_assets = ReportAssetRepository(session)
        self._jobs = JobService(session, owner_id, now)

    # region Criação

    def create(
        self,
        *,
        template_id: uuid.UUID,
        patient_id: uuid.UUID,
        file_ids: Sequence[uuid.UUID],
        files_confirmed: bool,
    ) -> Report:
        """Cria o laudo "gerando" e enfileira a geração. Retorna o laudo.

        Confere, nesta ordem: confirmação dos arquivos, modelo confirmado, paciente, arquivos do
        paciente e credencial de IA. Levanta FilesNotConfirmedError, TemplateNotFoundError,
        InvalidStateError (modelo não confirmado), PatientNotFoundError, InvalidFilesError ou
        CredentialMissingError, sem criar nada.
        """
        if not files_confirmed or not 0 < len(file_ids) <= MAX_FILES:
            raise FilesNotConfirmedError
        template = self._templates.confirmed_structure(template_id)
        patient = self._patients.get(patient_id)
        try:
            files = self._drive_files.files_of_patient(patient.id, file_ids)
        except DriveFileNotFoundError:
            raise InvalidFilesError from None
        if not self._credentials.exists():
            raise CredentialMissingError
        content = ReportContent(
            structure=template.structure,
            files=[ReportFile(id=file.id, name=file.name) for file in files],
        )
        report = Report(
            owner_id=self._owner_id,
            patient_id=patient.id,
            template_id=template_id,
            status=GENERATING,
        )
        store_content(report, content, self._key)
        self._reports.add(report)
        copied = self._copy_template_images(report, template_id, template.structure.asset_ids())
        self._enqueue(report)
        self._session.commit()
        logger.info("event=report_created report=%s status=%s code=-", report.id, report.status)
        logger.info("event=report_assets_copied report=%s count=%d", report.id, copied)
        return report

    def _copy_template_images(
        self, report: Report, template_id: uuid.UUID, asset_ids: Sequence[uuid.UUID]
    ) -> int:
        """Copia, cifradas, as imagens que a estrutura usa para o laudo. Retorna a quantidade.

        Regra de negócio: o laudo fica autossuficiente; excluir ou reimportar o modelo depois
        não tira a imagem de um laudo já criado. Roda na transação da criação.
        """
        contents = self._template_assets.contents_for(template_id, asset_ids)
        for content in contents:
            self._report_assets.add(
                ReportAsset(
                    owner_id=self._owner_id,
                    report_id=report.id,
                    asset_id=content.id,
                    role=content.role,
                    mime=content.mime,
                    width_px=content.width_px,
                    height_px=content.height_px,
                    content_encrypted=encrypt_bytes(content.data, self._key),
                )
            )
        return len(contents)

    # endregion

    # region Consulta

    def list_reports(
        self, *, status: str | None, patient_id: uuid.UUID | None, limit: int, offset: int
    ) -> Sequence[Report]:
        """Lista os laudos do dono, sem o conteúdo, com filtros de estado e de paciente."""
        return self._reports.list_by_owner(
            self._owner_id, status=status, patient_id=patient_id, limit=limit, offset=offset
        )

    def get_with_content(self, report_id: uuid.UUID) -> tuple[Report, ReportContent]:
        """Retorna o laudo e seu conteúdo descriptografado. Levanta ReportNotFoundError."""
        report = self._get(report_id)
        return report, load_content(report, self._key)

    # endregion

    # region Revisão

    def update_values(
        self, report_id: uuid.UUID, values: dict[str, str | None]
    ) -> tuple[Report, ReportContent]:
        """Grava valores de campos variáveis de um rascunho ou laudo aprovado.

        Um laudo aprovado volta a rascunho. Levanta ReportNotFoundError, InvalidReportStateError
        (gerando ou falho) ou InvalidValuesError (campo fixo, desconhecido ou valor inválido);
        nada é gravado em caso de erro.
        """
        report = self._get_locked(report_id)
        if report.status not in (DRAFT, APPROVED):
            raise InvalidReportStateError
        content = load_content(report, self._key)
        content.values |= _checked(content, values)
        if report.status == APPROVED:
            report.status = DRAFT
            report.approved_at = None
        store_content(report, content, self._key)
        self._commit(report, "report_edited")
        return report, content

    def approve(self, report_id: uuid.UUID) -> Report:
        """Aprova um rascunho, registrando a data. Levanta InvalidReportStateError."""
        report = self._get_locked(report_id)
        if report.status != DRAFT:
            raise InvalidReportStateError
        report.status = APPROVED
        report.approved_at = self._now()
        self._commit(report, "report_approved")
        return report

    def retry(self, report_id: uuid.UUID) -> Report:
        """Repete a geração de um laudo falho com os mesmos arquivos.

        Levanta ReportNotFoundError ou InvalidReportStateError (se não estiver falho).
        """
        report = self._get_locked(report_id)
        if report.status != FAILED:
            raise InvalidReportStateError
        content = load_content(report, self._key)
        for file in content.files:
            file.used, file.reason = None, None
        store_content(report, content, self._key)
        report.status = GENERATING
        report.error_code = None
        self._enqueue(report)
        self._commit(report, "report_retried")
        return report

    def delete(self, report_id: uuid.UUID) -> None:
        """Exclui definitivamente o laudo e seu conteúdo, em qualquer estado."""
        report = self._get(report_id)
        self._reports.delete(report)
        self._session.commit()
        logger.info("event=report_deleted report=%s status=- code=-", report_id)

    # endregion

    def _get(self, report_id: uuid.UUID) -> Report:
        """Retorna o laudo do dono. Levanta ReportNotFoundError (inexistente ou de outro dono)."""
        report = self._reports.get(self._owner_id, report_id)
        if report is None:
            raise ReportNotFoundError
        return report

    def _get_locked(self, report_id: uuid.UUID) -> Report:
        """Como `_get`, mas trava a linha: evita transições de estado concorrentes."""
        report = self._reports.get_for_update(self._owner_id, report_id)
        if report is None:
            raise ReportNotFoundError
        return report

    def _commit(self, report: Report, event: str) -> None:
        """Grava a mudança do laudo e registra o evento, só com identificadores e estado."""
        self._reports.save(report)
        self._session.commit()
        logger.info("event=%s report=%s status=%s code=-", event, report.id, report.status)

    def _enqueue(self, report: Report) -> None:
        """Enfileira a geração e guarda o id da tarefa. O payload leva só o identificador."""
        job = self._jobs.enqueue(
            GENERATE_JOB, {"report_id": str(report.id)}, max_attempts=GENERATE_MAX_ATTEMPTS
        )
        report.generate_job_id = job.id
        self._reports.save(report)


def _checked(content: ReportContent, values: dict[str, str | None]) -> dict[str, str | None]:
    """Valida os valores enviados pelo tipo de cada campo variável.

    Levanta InvalidValuesError com os ids dos campos recusados (nunca os valores).
    """
    editable = {field.id: field for field in content.structure.fields if field.kind == "variable"}
    refused: list[str] = []
    checked: dict[str, str | None] = {}
    for field_id, raw in values.items():
        field = editable.get(field_id)
        if field is None:
            refused.append(field_id)
            continue
        try:
            checked[field_id] = check_value(raw, field.data_type)
        except InvalidValueError:
            refused.append(field_id)
    if refused:
        raise InvalidValuesError(refused)
    return checked
