"""Dependências do FastAPI compartilhadas pelas rotas do módulo reports."""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.identity.services.authorization import CurrentProfessional
from app.modules.integrations.services.drive_file_service import DriveFileService
from app.modules.patients.services.patient_service import PatientService
from app.modules.reports.services.report_service import ReportService
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import TemplateService
from app.shared.rls import bind_current_user


def get_report_service(
    user: CurrentProfessional,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> ReportService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    key = settings.encryption_key
    credentials = AICredentialService.from_settings(session, user.id, settings)
    patients = PatientService(session, user.id, clock)
    return ReportService(
        session,
        user.id,
        key,
        TemplateService(session, user.id, key, credentials, clock),
        TemplateAssetService(session, user.id, key),
        patients,
        DriveFileService(session, user.id, patients),
        credentials,
        clock,
    )
