"""Acesso ao PostgreSQL: engine e fábrica de sessões, criados sob demanda."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import load_settings


class Base(DeclarativeBase):
    """Base declarativa de todos os modelos; seus metadados alimentam o Alembic."""


@lru_cache
def get_engine() -> Engine:
    """Cria (uma única vez) o engine a partir de DATABASE_URL. Retorna o Engine."""
    return create_engine(load_settings().database_url, pool_pre_ping=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Retorna a fábrica de sessões ligada ao engine da aplicação."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False)
