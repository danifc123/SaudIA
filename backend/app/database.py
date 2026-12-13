"""Acesso ao PostgreSQL: engine e fábrica de sessões, criados sob demanda."""

from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import load_settings
from app.shared.rls import install_rls_hooks


class Base(DeclarativeBase):
    """Base declarativa de todos os modelos; seus metadados alimentam o Alembic."""


@lru_cache
def get_engine() -> Engine:
    """Cria (uma única vez) o engine a partir de DATABASE_URL. Retorna o Engine."""
    return create_engine(load_settings().database_url, pool_pre_ping=True)


def create_session_factory(bind: Any, **options: Any) -> sessionmaker[Session]:
    """Cria uma fábrica cujas transações rodam como o papel da aplicação, sob RLS."""
    factory = sessionmaker(bind=bind, expire_on_commit=False, **options)
    install_rls_hooks(factory)
    return factory


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Retorna a fábrica de sessões ligada ao engine da aplicação."""
    return create_session_factory(get_engine())
