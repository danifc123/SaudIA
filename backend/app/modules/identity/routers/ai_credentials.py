"""Rotas REST da credencial de IA do profissional: /api/v1/ai-credential."""

from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_session, get_settings
from app.modules.identity.models import AICredential, Role, User
from app.modules.identity.schemas.ai_credentials import (
    AICredentialPublic,
    AICredentialRequest,
    AICredentialTestResponse,
)
from app.modules.identity.services.ai_credential_service import (
    AICredentialNotFoundError,
    AICredentialService,
    InvalidAICredentialError,
    mask_key,
)
from app.modules.identity.services.authorization import require_roles
from app.shared.rls import bind_current_user

router = APIRouter(prefix="/api/v1/ai-credential", tags=["ai-credential"])


def get_ai_http_client() -> httpx.Client | None:
    """Cliente HTTP das chamadas à IA; None usa o padrão (substituível nos testes)."""
    return None


def get_ai_credential_service(
    user: Annotated[User, Depends(require_roles(Role.PROFISSIONAL))],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.Client | None, Depends(get_ai_http_client)],
) -> AICredentialService:
    """Liga o profissional logado ao banco (RLS) e monta o service da requisição."""
    bind_current_user(session, user.id)
    return AICredentialService(
        session,
        user.id,
        settings.encryption_key,
        allow_fake=not settings.is_production,
        http_client=client,
    )


ServiceDep = Annotated[AICredentialService, Depends(get_ai_credential_service)]


def _public(credential: AICredential) -> AICredentialPublic:
    return AICredentialPublic(
        provider=credential.provider,
        model=credential.model,
        base_url=credential.base_url,
        masked_key=mask_key(credential.key_suffix),
        updated_at=credential.updated_at,
    )


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Credencial de IA não cadastrada")


@router.put("")
def save_credential(body: AICredentialRequest, service: ServiceDep) -> AICredentialPublic:
    """Cadastra ou substitui a credencial de IA do profissional."""
    try:
        credential = service.save(body.provider, body.model, body.api_key, body.base_url)
    except InvalidAICredentialError as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from None
    return _public(credential)


@router.get("")
def get_credential(service: ServiceDep) -> AICredentialPublic:
    """Consulta a credencial, sem a chave."""
    try:
        return _public(service.get())
    except AICredentialNotFoundError:
        raise _not_found() from None


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_credential(service: ServiceDep) -> None:
    """Remove a credencial e a chave cifrada."""
    try:
        service.delete()
    except AICredentialNotFoundError:
        raise _not_found() from None


@router.post("/test")
def test_credential(service: ServiceDep) -> AICredentialTestResponse:
    """Testa a conexão com o provedor usando uma chamada mínima, sem dado clínico."""
    try:
        erro = service.test_connection()
    except AICredentialNotFoundError:
        raise _not_found() from None
    return AICredentialTestResponse(ok=erro is None, error=erro)
