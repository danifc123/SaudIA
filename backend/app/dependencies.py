"""Dependências compartilhadas do FastAPI."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

from app.database import get_session_factory


def get_session(
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[Session]:
    """Entrega uma sessão por requisição e a fecha ao final, devolvendo a conexão ao pool."""
    with factory() as session:
        yield session
