"""Exportação do laudo aprovado em PDF ou Word.

Regra de negócio: só laudo aprovado é exportado. O arquivo é gerado na hora, a partir do conteúdo
cifrado do laudo e das imagens copiadas para ele, e nunca é guardado. O log registra só ids,
formato e código, nunca texto do laudo, valores, nomes ou bytes.
"""

import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.modules.reports.models.report import APPROVED
from app.modules.reports.repositories.report_asset_repository import ReportAssetRepository
from app.modules.reports.services.docx_renderer import render_docx
from app.modules.reports.services.pdf_renderer import render_pdf
from app.modules.reports.services.report_content import ContentUnreadableError
from app.modules.reports.services.report_service import ReportService
from app.modules.templates.schemas.structure import TemplateStructure
from app.shared.crypto import decrypt_bytes

logger = logging.getLogger("saudia.reports")

ExportFormat = Literal["pdf", "docx"]
Renderer = Callable[[TemplateStructure, Mapping[str, str | None], Mapping[uuid.UUID, bytes]], bytes]
PDF_MEDIA_TYPE = "application/pdf"
DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_RENDERERS: dict[ExportFormat, tuple[Renderer, str]] = {
    "pdf": (render_pdf, PDF_MEDIA_TYPE),
    "docx": (render_docx, DOCX_MEDIA_TYPE),
}


class ReportNotApprovedError(Exception):
    """O laudo não está aprovado, então não pode ser exportado."""


class ExportFailedError(Exception):
    """A geração do arquivo falhou. Sem detalhe da causa, que pode conter texto do laudo."""


@dataclass(frozen=True)
class ExportedReport:
    """Arquivo gerado: bytes, tipo de conteúdo e nome neutro (sem dado do paciente)."""

    content: bytes
    media_type: str
    filename: str


class ReportExportService:
    """Gera o PDF ou o Word do laudo do profissional dono."""

    def __init__(
        self, session: Session, owner_id: uuid.UUID, key: str, reports: ReportService
    ) -> None:
        self._owner_id = owner_id
        self._key = key
        self._reports = reports
        self._assets = ReportAssetRepository(session)

    def export(self, report_id: uuid.UUID, file_format: ExportFormat) -> ExportedReport:
        """Exporta o laudo aprovado no formato pedido.

        Levanta ReportNotFoundError (inexistente ou de outro dono), ReportNotApprovedError (não
        aprovado), ContentUnreadableError (conteúdo cifrado ilegível) ou ExportFailedError (falha
        ao gerar o arquivo; a causa original não é registrada nem encadeada). Nada é gravado.
        """
        try:
            report, content = self._reports.get_with_content(report_id)
        except ContentUnreadableError:
            logger.info("event=report_export_refused report=%s code=unreadable", report_id)
            raise
        if report.status != APPROVED:
            logger.info("event=report_export_refused report=%s code=not_approved", report.id)
            raise ReportNotApprovedError
        images = self._images(report.id, content.structure.asset_ids())
        render, media_type = _RENDERERS[file_format]
        try:
            data = render(content.structure, content.values, images)
        except Exception:
            # A mensagem da biblioteca pode citar trechos do laudo: não é registrada nem encadeada.
            logger.warning(
                "event=report_export_failed report=%s format=%s code=render_error",
                report.id,
                file_format,
            )
            raise ExportFailedError from None
        logger.info("event=report_exported report=%s format=%s code=-", report.id, file_format)
        return ExportedReport(data, media_type, f"laudo-{str(report.id)[:8]}.{file_format}")

    def _images(self, report_id: uuid.UUID, asset_ids: list[uuid.UUID]) -> dict[uuid.UUID, bytes]:
        """Decifra, uma vez cada, as cópias das imagens da estrutura (as ausentes ficam de fora)."""
        images: dict[uuid.UUID, bytes] = {}
        for asset_id in asset_ids:
            asset = self._assets.get(self._owner_id, report_id, asset_id)
            if asset is not None:
                images[asset_id] = decrypt_bytes(asset.content_encrypted, self._key)
        return images
