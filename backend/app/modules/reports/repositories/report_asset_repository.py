"""Acesso a dados das imagens do laudo. Todo acesso é filtrado pelo dono (além da RLS)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, undefer

from app.modules.reports.models import ReportAsset


class ReportAssetRepository:
    """Persistência das imagens copiadas para o laudo, sempre restrita ao dono informado."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, asset: ReportAsset) -> ReportAsset:
        """Grava a imagem copiada e a retorna."""
        self._session.add(asset)
        self._session.flush()
        return asset

    def get(
        self, owner_id: uuid.UUID, report_id: uuid.UUID, asset_id: uuid.UUID
    ) -> ReportAsset | None:
        """Busca, com o conteúdo cifrado, a imagem que a estrutura do laudo cita por `asset_id`."""
        return self._session.execute(
            select(ReportAsset)
            .options(undefer(ReportAsset.content_encrypted))
            .where(
                ReportAsset.report_id == report_id,
                ReportAsset.asset_id == asset_id,
                ReportAsset.owner_id == owner_id,
            )
        ).scalar_one_or_none()

    def list_by_report(self, owner_id: uuid.UUID, report_id: uuid.UUID) -> list[ReportAsset]:
        """Lista as imagens do laudo (sem o conteúdo), das mais antigas para as mais novas."""
        statement = (
            select(ReportAsset)
            .where(ReportAsset.report_id == report_id, ReportAsset.owner_id == owner_id)
            .order_by(ReportAsset.created_at, ReportAsset.id)
        )
        return list(self._session.scalars(statement))
