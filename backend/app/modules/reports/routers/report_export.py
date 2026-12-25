"""Rota REST da exportação do laudo: GET /api/v1/reports/{id}/export. Exclusiva do dono."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_session, get_settings
from app.modules.identity.services.authorization import CurrentProfessional
from app.modules.reports.dependencies import get_report_service
from app.modules.reports.services.export_service import (
    ExportFailedError,
    ExportFormat,
    ReportExportService,
    ReportNotApprovedError,
)
from app.modules.reports.services.report_content import ContentUnreadableError
from app.modules.reports.services.report_service import ReportNotFoundError, ReportService

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def get_report_export_service(
    user: CurrentProfessional,
    reports: Annotated[ReportService, Depends(get_report_service)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReportExportService:
    """Monta o service da requisição sobre o mesmo laudo já ligado ao profissional (RLS)."""
    return ReportExportService(session, user.id, settings.encryption_key, reports)


ServiceDep = Annotated[ReportExportService, Depends(get_report_export_service)]


@router.get("/{report_id}/export")
def export_report(
    report_id: uuid.UUID,
    service: ServiceDep,
    file_format: Annotated[ExportFormat, Query(alias="format")],
) -> Response:
    """Gera na hora o PDF ou o Word do laudo aprovado e o entrega sem guardar nem usar cache."""
    try:
        exported = service.export(report_id, file_format)
    except ReportNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Laudo não encontrado") from None
    except ReportNotApprovedError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Só um laudo aprovado pode ser exportado"
        ) from None
    except ContentUnreadableError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Não foi possível ler o conteúdo do laudo"
        ) from None
    except ExportFailedError:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Não foi possível gerar o arquivo"
        ) from None
    return Response(
        content=exported.content,
        media_type=exported.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{exported.filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
