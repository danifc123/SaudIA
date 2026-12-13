"""Fixtures de integração: exigem um PostgreSQL real em TEST_DATABASE_URL."""

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Engine para o banco de teste. Falha, em vez de pular, se a variável não existir."""
    url = os.environ.get("TEST_DATABASE_URL")
    assert url, "Defina TEST_DATABASE_URL para rodar os testes de integração"
    engine = create_engine(url)
    yield engine
    engine.dispose()
