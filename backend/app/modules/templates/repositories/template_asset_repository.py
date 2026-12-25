"""Acesso a dados das imagens de modelo. Todo acesso é filtrado pelo dono (além da RLS)."""

import uuid
from collections.abc import Collection
from typing import Any, cast

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.orm import Session, undefer

from app.modules.templates.models import TemplateAsset
from app.modules.templates.models.template_asset import EXTRACTED


class TemplateAssetRepository:
    """Persistência de imagens de modelo, sempre restrita ao dono e ao modelo informados."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, asset: TemplateAsset) -> TemplateAsset:
        """Grava a imagem nova e a retorna."""
        self._session.add(asset)
        self._session.flush()
        return asset

    def get(
        self, owner_id: uuid.UUID, template_id: uuid.UUID, asset_id: uuid.UUID
    ) -> TemplateAsset | None:
        """Busca uma imagem do modelo do dono. Retorna o registro ou None (outro dono inclusive)."""
        return self._session.execute(
            select(TemplateAsset).where(
                TemplateAsset.id == asset_id,
                TemplateAsset.template_id == template_id,
                TemplateAsset.owner_id == owner_id,
            )
        ).scalar_one_or_none()

    def list_by_template(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> list[TemplateAsset]:
        """Lista as imagens do modelo (sem o conteúdo), das mais antigas para as mais novas."""
        statement = (
            select(TemplateAsset)
            .where(TemplateAsset.template_id == template_id, TemplateAsset.owner_id == owner_id)
            .order_by(TemplateAsset.created_at, TemplateAsset.id)
        )
        return list(self._session.scalars(statement))

    def count(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> int:
        """Conta as imagens do modelo."""
        statement = (
            select(func.count())
            .select_from(TemplateAsset)
            .where(TemplateAsset.template_id == template_id, TemplateAsset.owner_id == owner_id)
        )
        return int(self._session.execute(statement).scalar_one())

    def ids_of_template(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> set[uuid.UUID]:
        """Retorna os identificadores das imagens do modelo."""
        statement = select(TemplateAsset.id).where(
            TemplateAsset.template_id == template_id, TemplateAsset.owner_id == owner_id
        )
        return set(self._session.scalars(statement))

    def contents(
        self, owner_id: uuid.UUID, template_id: uuid.UUID, asset_ids: Collection[uuid.UUID]
    ) -> list[TemplateAsset]:
        """Retorna, com o conteúdo cifrado carregado, as imagens pedidas que são do modelo."""
        statement = (
            select(TemplateAsset)
            .options(undefer(TemplateAsset.content_encrypted))
            .where(
                TemplateAsset.id.in_(asset_ids),
                TemplateAsset.template_id == template_id,
                TemplateAsset.owner_id == owner_id,
            )
            .order_by(TemplateAsset.created_at, TemplateAsset.id)
        )
        return list(self._session.scalars(statement))

    def delete(self, asset: TemplateAsset) -> None:
        """Remove definitivamente a imagem."""
        self._session.delete(asset)
        self._session.flush()

    def delete_extracted(self, owner_id: uuid.UUID, template_id: uuid.UUID) -> int:
        """Apaga as imagens de origem "extraída" do modelo. Retorna quantas foram apagadas."""
        result = self._session.execute(
            delete(TemplateAsset).where(
                TemplateAsset.template_id == template_id,
                TemplateAsset.owner_id == owner_id,
                TemplateAsset.source == EXTRACTED,
            )
        )
        return int(cast(CursorResult[Any], result).rowcount)
