"""Fixtures de integração: exigem um PostgreSQL real em TEST_DATABASE_URL."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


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
