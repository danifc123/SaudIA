"""Dependências de autenticação e autorização, interface pública do módulo identity."""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.modules.identity.models import Role, User
from app.modules.identity.services.account_service import AccountService
from app.modules.identity.services.session_service import InvalidSessionError, SessionService
from app.modules.identity.services.two_factor_service import TwoFactorService

_bearer = HTTPBearer(auto_error=False)


def get_session_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> SessionService:
    """Monta o service de sessão da requisição."""
    return SessionService(session, settings, clock)


def get_two_factor_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> TwoFactorService:
    """Monta o service de 2FA da requisição."""
    return TwoFactorService(session, settings, clock)


def get_account_service(
    session: Annotated[Session, Depends(get_session)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> AccountService:
    """Monta o service de contas da requisição."""
    return AccountService(session, clock)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    service: Annotated[SessionService, Depends(get_session_service)],
) -> User:
    """Retorna o usuário do access token; responde 401 se ausente, inválido ou conta suspensa."""
    nao_autenticado = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail="Não autenticado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise nao_autenticado
    try:
        return service.authenticate_access_token(credentials.credentials)
    except InvalidSessionError:
        raise nao_autenticado from None


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Cria a dependência que exige autenticação e um dos papéis informados.

    Responde 403 se o papel não for permitido. Rotas clínicas usam
    require_roles(Role.PROFISSIONAL), o que exclui o admin. Retorna o usuário.
    """
    permitidos = {role.value for role in roles}

    def verificar(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in permitidos:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Acesso negado")
        return user

    return verificar


# Profissional logado: atalho para as rotas clínicas (exclui o admin), sem expor os models.
CurrentProfessional = Annotated[User, Depends(require_roles(Role.PROFISSIONAL))]
