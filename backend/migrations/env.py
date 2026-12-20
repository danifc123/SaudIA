"""Ambiente do Alembic: lê DATABASE_URL do ambiente e executa as migrações online."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.config import load_database_url
from app.database import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

import app.modules.identity.models  # noqa: E402,F401  # registra os modelos em Base.metadata
import app.modules.integrations.models  # noqa: E402,F401
import app.modules.patients.models  # noqa: E402,F401
import app.modules.reports.models  # noqa: E402,F401
import app.modules.templates.models  # noqa: E402,F401
import app.shared.jobs.models  # noqa: E402,F401

target_metadata = Base.metadata


def run_migrations_online() -> None:
    """Aplica as migrações usando uma conexão criada a partir de DATABASE_URL."""
    engine = create_engine(load_database_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations_online()
