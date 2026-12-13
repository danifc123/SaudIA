from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, text

RAIZ_BACKEND = Path(__file__).resolve().parents[2]


def test_deveria_aplicar_migracoes_em_banco_vazio_e_ser_idempotente(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    config = Config(str(RAIZ_BACKEND / "alembic.ini"))
    command.downgrade(config, "base")  # parte de um banco sem as tabelas da aplicação
    with engine.begin() as conexao:
        conexao.execute(text("DROP TABLE IF EXISTS alembic_version"))
    head = ScriptDirectory.from_config(config).get_current_head()

    # Act
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    # Assert
    with engine.connect() as conexao:
        revisao: str = conexao.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revisao == head


def test_deveria_criar_tabelas_de_identidade_ao_aplicar_a_migracao_0002(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    config = Config(str(RAIZ_BACKEND / "alembic.ini"))
    command.downgrade(config, "base")

    # Act
    command.upgrade(config, "head")

    # Assert
    tabelas = set(inspect(engine).get_table_names())
    assert {"users", "refresh_tokens", "recovery_codes"} <= tabelas


def test_deveria_manter_os_modelos_equivalentes_ao_esquema_migrado(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    import app.modules.identity.models  # noqa: F401  # registra os modelos em Base.metadata
    from app.database import Base

    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    command.upgrade(Config(str(RAIZ_BACKEND / "alembic.ini")), "head")

    # Act
    with engine.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)

    # Assert
    assert diferencas == []
