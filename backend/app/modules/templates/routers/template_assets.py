"""Rotas REST das imagens do modelo: /api/v1/templates/{id}/assets. Exclusivas do dono."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_session, get_settings
from app.modules.identity.services.authorization import CurrentProfessional
from app.modules.templates.schemas.assets import TemplateAssetSummary
from app.modules.templates.services.asset_service import (
    MAX_ASSETS_PER_TEMPLATE,
    AssetInUseError,
    AssetLimitError,
    AssetNotFoundError,
    AssetRole,
    TemplateAssetService,
)
from app.modules.templates.services.images import MAX_IMAGE_BYTES, MAX_SIDE_PX, InvalidImageError
from app.modules.templates.services.template_service import (
    InvalidStateError,
    TemplateNotFoundError,
)
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/templates/{template_id}/assets", tags=["template-assets"])

_IMAGE_MESSAGES = {
    "not_image": "O arquivo enviado não é uma imagem PNG ou JPEG",
    "too_large": f"A imagem excede o tamanho máximo de {MAX_IMAGE_BYTES // (1024 * 1024)} MB",
    "too_many_pixels": f"A imagem excede o máximo de {MAX_SIDE_PX} pixels de lado",
}


def get_template_asset_service(
    user: CurrentProfessional,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TemplateAssetService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    return TemplateAssetService(session, user.id, settings.encryption_key)


ServiceDep = Annotated[TemplateAssetService, Depends(get_template_asset_service)]


def _not_found(message: str) -> HTTPException:
    """Monta o 404 padrão, igual para o recurso inexistente e o de outro profissional."""
    return HTTPException(status.HTTP_404_NOT_FOUND, message)


@router.get("", response_model=list[TemplateAssetSummary])
def list_assets(template_id: uuid.UUID, service: ServiceDep) -> list[TemplateAssetSummary]:
    """Lista os metadados das imagens do modelo."""
    try:
        assets = service.list_assets(template_id)
    except TemplateNotFoundError:
        raise _not_found("Modelo não encontrado") from None
    return [TemplateAssetSummary.model_validate(asset) for asset in assets]


@router.post("", response_model=TemplateAssetSummary, status_code=status.HTTP_201_CREATED)
def upload_asset(
    template_id: uuid.UUID,
    service: ServiceDep,
    file: Annotated[UploadFile, File()],
    role: Annotated[AssetRole, Form()] = "image",
) -> TemplateAssetSummary:
    """Recebe uma imagem PNG ou JPEG (até 2 MB), valida, recodifica e guarda cifrada."""
    data = file.file.read(MAX_IMAGE_BYTES + 1)
    try:
        asset = service.upload(template_id, data, role)
    except TemplateNotFoundError:
        raise _not_found("Modelo não encontrado") from None
    except InvalidStateError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O modelo não aceita imagens neste estado"
        ) from None
    except AssetLimitError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"O modelo já tem o máximo de {MAX_ASSETS_PER_TEMPLATE} imagens",
        ) from None
    except InvalidImageError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, _IMAGE_MESSAGES[error.reason]
        ) from None
    return TemplateAssetSummary.model_validate(asset)


@router.get("/{asset_id}")
def download_asset(template_id: uuid.UUID, asset_id: uuid.UUID, service: ServiceDep) -> Response:
    """Baixa a imagem descriptografada, sem cache e sem deixar o navegador adivinhar o tipo."""
    try:
        content = service.download(template_id, asset_id)
    except (TemplateNotFoundError, AssetNotFoundError):
        raise _not_found("Imagem não encontrada") from None
    return Response(
        content=content.data,
        media_type=content.mime,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(template_id: uuid.UUID, asset_id: uuid.UUID, service: ServiceDep) -> Response:
    """Exclui a imagem; recusa com 409 quando a estrutura do modelo a usa."""
    try:
        service.delete(template_id, asset_id)
    except (TemplateNotFoundError, AssetNotFoundError):
        raise _not_found("Imagem não encontrada") from None
    except AssetInUseError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A imagem está em uso pela estrutura do modelo"
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
