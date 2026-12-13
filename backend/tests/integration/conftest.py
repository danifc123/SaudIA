"""Fixtures de integração: exigem um PostgreSQL real em TEST_DATABASE_URL."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pyotp
import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import create_session_factory
from app.dependencies import get_clock, get_session, get_settings
from app.main import create_app
from app.modules.identity.models import Role, User, UserStatus
from app.modules.identity.repositories.user_repository import UserRepository
from app.shared.crypto import encrypt
from app.shared.security import hash_password
from tests.support.clock import RelogioFalso


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine para o banco de teste. Falha, em vez de pular, se a variável não existir."""
    url = os.environ.get("TEST_DATABASE_URL")
    assert url, "Defina TEST_DATABASE_URL para rodar os testes de integração"
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def esquema_migrado(engine: Engine) -> None:
    """Garante o esquema no head, independentemente da ordem dos testes."""
    raiz = Path(__file__).resolve().parents[2]
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
        command.upgrade(Config(str(raiz / "alembic.ini")), "head")


@pytest.fixture
def session(engine: Engine, esquema_migrado: None) -> Iterator[Session]:
    """Sessão transacional: tudo que o teste gravar é desfeito ao final."""
    conexao = engine.connect()
    transacao = conexao.begin()
    sessao = Session(bind=conexao, join_transaction_mode="create_savepoint")
    yield sessao
    sessao.close()
    transacao.rollback()
    conexao.close()


@pytest.fixture
def sessao_da_aplicacao(engine: Engine, esquema_migrado: None) -> Iterator[Session]:
    """Sessão que age como a aplicação (papel saudia_app, sob RLS), desfeita ao final.

    A conexão de teste é de superusuário; os hooks assumem o papel da aplicação, como em produção.
    """
    conexao = engine.connect()
    transacao = conexao.begin()
    fabrica = create_session_factory(conexao, join_transaction_mode="create_savepoint")
    sessao = fabrica()
    yield sessao
    sessao.close()
    transacao.rollback()
    conexao.close()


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
def client(sessao_http: Session, settings: Settings, relogio: RelogioFalso) -> Iterator[TestClient]:
    """Cliente HTTP cuja aplicação usa a sessão transacional e o relógio do teste."""
    app = create_app()
    app.dependency_overrides[get_session] = lambda: sessao_http
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_clock] = lambda: relogio
    yield TestClient(app)


@pytest.fixture
def criar_usuario(sessao_http: Session) -> Callable[..., User]:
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
        usuario = UserRepository(sessao_http).add(
            email=email or f"usuario{contador['n']}@exemplo.test",
            name="Usuária Fictícia",
            password_hash=hash_password(senha),
            role=role,
        )
        usuario.status = status.value
        usuario.totp_enabled = totp_enabled
        sessao_http.flush()
        return usuario

    return criar


@pytest.fixture
def com_totp(sessao_http: Session, settings: Settings) -> Callable[[User], str]:
    """Ativa o 2FA do usuário com um segredo conhecido. Retorna o segredo em texto aberto."""

    def ativar(usuario: User) -> str:
        segredo = pyotp.random_base32()
        usuario.totp_secret_encrypted = encrypt(segredo, settings.encryption_key)
        usuario.totp_enabled = True
        sessao_http.flush()
        return segredo

    return ativar


@pytest.fixture
def autenticar(
    sessao_http: Session, settings: Settings, relogio: RelogioFalso
) -> Callable[[User], dict]:  # type: ignore[type-arg]
    """Abre uma sessão para o usuário e devolve o cabeçalho Authorization e o refresh token."""
    from app.modules.identity.services.session_service import SessionService

    def abrir(usuario: User) -> dict[str, str]:
        emitida = SessionService(sessao_http, settings, relogio).issue_session(usuario)
        return {
            "Authorization": f"Bearer {emitida.access_token}",
            "Cookie": f"refresh_token={emitida.refresh_token}",
        }

    return abrir
