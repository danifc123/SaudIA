from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

RAIZ_BACKEND = Path(__file__).resolve().parents[2]


def test_deveria_aplicar_migracoes_em_banco_vazio_e_ser_idempotente(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    with engine.begin() as conexao:
        conexao.execute(text("DROP TABLE IF EXISTS alembic_version"))
    config = Config(str(RAIZ_BACKEND / "alembic.ini"))
    head = ScriptDirectory.from_config(config).get_current_head()

    # Act
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    # Assert
    with engine.connect() as conexao:
        revisao: str = conexao.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revisao == head
