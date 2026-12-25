"""Guarda as imagens extraídas do PDF original e as liga aos blocos de imagem da estrutura."""

import uuid
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.modules.templates.models import TemplateAsset
from app.modules.templates.models.template_asset import EXTRACTED
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.schemas.structure import ImageBlock, TemplateStructure
from app.modules.templates.services.asset_service import MAX_ASSETS_PER_TEMPLATE
from app.modules.templates.services.pdf_images import ExtractedImage
from app.shared.crypto import encrypt_bytes


def link_extracted_images(
    session: Session,
    owner_id: uuid.UUID,
    template_id: uuid.UUID,
    structure: TemplateStructure,
    images: Sequence[ExtractedImage],
    key: str,
) -> int:
    """Liga, por ordem de leitura, cada imagem extraída a um bloco de imagem sem arquivo.

    Regra de negócio: a ordem das imagens (página, topo, esquerda) é casada com a ordem dos
    blocos (cabeçalho, corpo, rodapé). Imagem sem bloco é descartada; bloco sem imagem fica
    sem arquivo; o limite de imagens por modelo é respeitado. Só grava as imagens usadas.
    Retorna quantas imagens foram guardadas.
    """
    repository = TemplateAssetRepository(session)
    room = MAX_ASSETS_PER_TEMPLATE - repository.count(owner_id, template_id)
    free_blocks = [
        block
        for block in structure.walk_blocks()
        if isinstance(block, ImageBlock) and block.asset_id is None
    ]
    linked = 0
    for block, extracted in zip(free_blocks, images[: max(room, 0)], strict=False):
        image = extracted.image
        asset = repository.add(
            TemplateAsset(
                owner_id=owner_id,
                template_id=template_id,
                role=block.role,
                mime=image.mime,
                width_px=image.width_px,
                height_px=image.height_px,
                size_bytes=len(image.data),
                source=EXTRACTED,
                content_encrypted=encrypt_bytes(image.data, key),
            )
        )
        block.asset_id = asset.id
        linked += 1
    return linked
