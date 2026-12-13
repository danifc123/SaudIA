"""Ambiente do Alembic: lê DATABASE_URL do ambiente e executa as migrações online."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.config import load_settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Metadados dos modelos entram aqui quando os módulos de negócio existirem.
target_metadata = None


def run_migrations_online() -> None:
    """Aplica as migrações usando uma conexão criada a partir de DATABASE_URL."""
    engine = create_engine(load_settings().database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations_online()
