"""Fixtures de identidade: aplicação com sessão e configurações de teste."""

from collections.abc import Callable, Iterator

import pyotp
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.dependencies import get_clock, get_session, get_settings
from app.main import create_app
from app.modules.identity.models import Role, User, UserStatus
from app.modules.identity.repositories.user_repository import UserRepository
from app.shared.crypto import encrypt
from app.shared.security import hash_password
from tests.support.clock import RelogioFalso

SENHA_PADRAO = "senha-ficticia-123"


@pytest.fixture
def settings() -> Settings:
    """Configurações de teste, com segredos fictícios."""
    return Settings(
        database_url="postgresql+psycopg://ficticio",
        jwt_secret="segredo-jwt-ficticio-apenas-para-testes",
        encryption_key=Fernet.generate_key().decode(),
    )


@pytest.fixture
def relogio() -> RelogioFalso:
    """Relógio fixo, usado pela aplicação e pelo teste para gerar códigos TOTP."""
    return RelogioFalso()


@pytest.fixture
def client(session: Session, settings: Settings, relogio: RelogioFalso) -> Iterator[TestClient]:
    """Cliente HTTP cuja aplicação usa a sessão transacional e o relógio do teste."""
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_clock] = lambda: relogio
    yield TestClient(app)


@pytest.fixture
def criar_usuario(session: Session) -> Callable[..., User]:
    """Fábrica de usuários fictícios já persistidos."""
    contador = {"n": 0}

    def criar(
        *,
        email: str | None = None,
        senha: str = SENHA_PADRAO,
        role: Role = Role.PROFISSIONAL,
        status: UserStatus = UserStatus.ACTIVE,
        totp_enabled: bool = True,
    ) -> User:
        contador["n"] += 1
        usuario = UserRepository(session).add(
            email=email or f"usuario{contador['n']}@exemplo.test",
            name="Usuária Fictícia",
            password_hash=hash_password(senha),
            role=role,
        )
        usuario.status = status.value
        usuario.totp_enabled = totp_enabled
        session.flush()
        return usuario

    return criar


@pytest.fixture
def com_totp(session: Session, settings: Settings) -> Callable[[User], str]:
    """Ativa o 2FA do usuário com um segredo conhecido. Retorna o segredo em texto aberto."""

    def ativar(usuario: User) -> str:
        segredo = pyotp.random_base32()
        usuario.totp_secret_encrypted = encrypt(segredo, settings.encryption_key)
        usuario.totp_enabled = True
        session.flush()
        return segredo

    return ativar


@pytest.fixture
def autenticar(
    session: Session, settings: Settings, relogio: RelogioFalso
) -> Callable[[User], dict]:  # type: ignore[type-arg]
    """Abre uma sessão para o usuário e devolve o cabeçalho Authorization e o refresh token."""
    from app.modules.identity.services.session_service import SessionService

    def abrir(usuario: User) -> dict[str, str]:
        emitida = SessionService(session, settings, relogio).issue_session(usuario)
        return {
            "Authorization": f"Bearer {emitida.access_token}",
            "Cookie": f"refresh_token={emitida.refresh_token}",
        }

    return abrir
