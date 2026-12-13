"""Fixtures da fila: fábrica de sessões com RLS sobre uma transação desfeita ao final."""

import uuid
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.database import create_session_factory
from app.shared.jobs.registry import JobRegistry
from app.shared.jobs.runner import JobRunner
from tests.support.clock import RelogioFalso


@pytest.fixture
def sessao_http(sessao_da_aplicacao: Session) -> Session:
    """Sessão usada pela aplicação nos testes HTTP: papel saudia_app, sob RLS."""
    return sessao_da_aplicacao


@pytest.fixture
def fabrica(engine: Engine, esquema_migrado: None) -> Iterator[sessionmaker[Session]]:
    """Fábrica de sessões do worker; commits viram savepoints e tudo é desfeito ao final."""
    conexao = engine.connect()
    transacao = conexao.begin()
    yield create_session_factory(conexao, join_transaction_mode="create_savepoint")
    transacao.rollback()
    conexao.close()


@pytest.fixture
def registro() -> JobRegistry:
    return JobRegistry()


@pytest.fixture
def executor(
    fabrica: sessionmaker[Session], registro: JobRegistry, relogio: RelogioFalso
) -> JobRunner:
    """Runner com relógio controlável e espera de 30 s entre tentativas."""
    return JobRunner(fabrica, registro, clock=relogio, lock_seconds=300, backoff_seconds=30)


@pytest.fixture
def criar_dono(fabrica: sessionmaker[Session]) -> Callable[[], uuid.UUID]:
    """Fábrica de profissionais fictícios gravados na transação do teste."""

    def criar() -> uuid.UUID:
        usuario = uuid.uuid4()
        with fabrica() as sessao:
            sessao.execute(
                text(
                    "INSERT INTO users (id, email, name, password_hash, role, status,"
                    " must_change_password, totp_enabled, failed_attempts) VALUES (:id, :email,"
                    " 'Fictício', 'hash', 'profissional', 'active', false, false, 0)"
                ),
                {"id": usuario, "email": f"{usuario.hex[:10]}@exemplo.test"},
            )
            sessao.commit()
        return usuario

    return criar
