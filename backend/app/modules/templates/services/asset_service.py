"""Casos de uso das imagens de um modelo: envio, consulta, download e exclusão.

As imagens ficam cifradas em repouso. Nada do conteúdo, nem o nome do arquivo enviado, vai a log.
"""

import logging
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.modules.templates.models import Template, TemplateAsset
from app.modules.templates.models.template import CONFIRMED, REVIEW
from app.modules.templates.models.template_asset import UPLOADED
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.repositories.template_repository import TemplateRepository
from app.modules.templates.schemas.structure import TemplateStructure
from app.modules.templates.services.images import normalize_image
from app.modules.templates.services.template_service import InvalidStateError, TemplateNotFoundError
from app.shared.crypto import decrypt_bytes, encrypt_bytes

logger = logging.getLogger("saudia.templates")

MAX_ASSETS_PER_TEMPLATE = 10
AssetRole = Literal["logo", "image"]


class AssetNotFoundError(Exception):
    """A imagem não existe no modelo (inexistente, de outro modelo ou de outro dono)."""


class AssetLimitError(Exception):
    """O modelo já tem o número máximo de imagens."""


class AssetInUseError(Exception):
    """A estrutura atual do modelo ainda usa a imagem."""


@dataclass(frozen=True)
class AssetContent:
    """Imagem descriptografada, com seus metadados."""

    id: uuid.UUID
    role: str
    mime: str
    width_px: int
    height_px: int
    data: bytes


class TemplateAssetService:
    """Casos de uso das imagens dos modelos de um profissional."""

    def __init__(self, session: Session, owner_id: uuid.UUID, encryption_key: str) -> None:
        self._session = session
        self._owner_id = owner_id
        self._key = encryption_key
        self._templates = TemplateRepository(session)
        self._assets = TemplateAssetRepository(session)

    # region Consultas

    def contents_for(
        self, template_id: uuid.UUID, asset_ids: Collection[uuid.UUID]
    ) -> list[AssetContent]:
        """Retorna as imagens pedidas que pertencem ao modelo do dono (as demais são ignoradas).

        Interface pública para o módulo de laudos copiar as imagens que a estrutura usa.
        """
        return self._contents(template_id, asset_ids) if asset_ids else []

    def download(self, template_id: uuid.UUID, asset_id: uuid.UUID) -> AssetContent:
        """Retorna uma imagem descriptografada. Levanta AssetNotFoundError."""
        contents = self._contents(template_id, [asset_id])
        if not contents:
            raise AssetNotFoundError
        return contents[0]

    def list_assets(self, template_id: uuid.UUID) -> list[TemplateAsset]:
        """Lista as imagens do modelo, sem o conteúdo. Levanta TemplateNotFoundError."""
        self._template(template_id)
        return self._assets.list_by_template(self._owner_id, template_id)

    # endregion

    # region Envio e exclusão

    def delete(self, template_id: uuid.UUID, asset_id: uuid.UUID) -> None:
        """Exclui a imagem. Levanta AssetNotFoundError ou AssetInUseError (a estrutura a usa)."""
        template = self._template(template_id)
        asset = self._assets.get(self._owner_id, template_id, asset_id)
        if asset is None:
            raise AssetNotFoundError
        if template.content is not None and asset_id in _structure_asset_ids(template.content):
            raise AssetInUseError
        self._assets.delete(asset)
        self._session.commit()
        logger.info(
            "event=template_asset_deleted template=%s asset=%s code=-", template_id, asset_id
        )

    def upload(self, template_id: uuid.UUID, data: bytes, role: AssetRole) -> TemplateAsset:
        """Valida, recodifica, cifra e guarda a imagem enviada. Retorna o registro.

        Levanta TemplateNotFoundError, InvalidStateError (só em revisão ou confirmado),
        AssetLimitError ou InvalidImageError; nesses casos nada é gravado.
        """
        template = self._template(template_id)
        if template.status not in (REVIEW, CONFIRMED):
            raise InvalidStateError
        if self._assets.count(self._owner_id, template_id) >= MAX_ASSETS_PER_TEMPLATE:
            raise AssetLimitError
        image = normalize_image(data)
        asset = self._assets.add(
            TemplateAsset(
                owner_id=self._owner_id,
                template_id=template_id,
                role=role,
                mime=image.mime,
                width_px=image.width_px,
                height_px=image.height_px,
                size_bytes=len(image.data),
                source=UPLOADED,
                content_encrypted=encrypt_bytes(image.data, self._key),
            )
        )
        self._session.commit()
        logger.info("event=template_asset_added template=%s asset=%s code=-", template_id, asset.id)
        return asset

    # endregion

    # region Privados

    def _contents(
        self, template_id: uuid.UUID, asset_ids: Collection[uuid.UUID]
    ) -> list[AssetContent]:
        """Lê e descriptografa as imagens pedidas do modelo do dono."""
        self._template(template_id)
        rows = self._assets.contents(self._owner_id, template_id, asset_ids)
        return [
            AssetContent(
                row.id,
                row.role,
                row.mime,
                row.width_px,
                row.height_px,
                decrypt_bytes(row.content_encrypted, self._key),
            )
            for row in rows
        ]

    def _template(self, template_id: uuid.UUID) -> Template:
        """Retorna o modelo do dono. Levanta TemplateNotFoundError (inexistente ou alheio)."""
        template = self._templates.get(self._owner_id, template_id)
        if template is None:
            raise TemplateNotFoundError
        return template

    # endregion


def _structure_asset_ids(content: dict[str, object]) -> list[uuid.UUID]:
    """Retorna os arquivos de imagem que a estrutura do modelo usa."""
    return TemplateStructure.model_validate(content).asset_ids()
