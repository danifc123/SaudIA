"""Dependências compartilhadas do FastAPI."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, load_settings
from app.database import get_session_factory


@lru_cache
def get_settings() -> Settings:
    """Carrega as configurações uma única vez. Retorna as Settings validadas."""
    return load_settings()


def get_session(
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[Session]:
    """Entrega uma sessão por requisição e a fecha ao final, devolvendo a conexão ao pool."""
    with factory() as session:
        yield session


def get_clock() -> Callable[[], datetime]:
    """Fornece o relógio da aplicação (substituível nos testes). Retorna uma função de agora."""
    return lambda: datetime.now(UTC)
