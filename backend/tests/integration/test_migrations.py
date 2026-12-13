from collections.abc import Sequence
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
    import app.modules.patients.models  # noqa: F401
    from app.database import Base

    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    command.upgrade(Config(str(RAIZ_BACKEND / "alembic.ini")), "head")

    # Act
    with engine.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)

    # Assert
    assert diferencas == []


def _migrar_do_zero(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setenv("DATABASE_URL", engine.url.render_as_string(hide_password=False))
    config = Config(str(RAIZ_BACKEND / "alembic.ini"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return config


def test_deveria_criar_papel_da_aplicacao_sem_superusuario_nem_bypass_de_rls_na_migracao_0003(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange / Act
    _migrar_do_zero(engine, monkeypatch)

    # Assert
    with engine.connect() as conexao:
        papel = conexao.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcanlogin FROM pg_roles "
                "WHERE rolname = 'saudia_app'"
            )
        ).one()
        pode_ler_usuarios: bool = conexao.execute(
            text("SELECT has_table_privilege('saudia_app', 'users', 'SELECT, INSERT, UPDATE')")
        ).scalar_one()
    assert tuple(papel) == (False, False, False)
    assert pode_ler_usuarios is True


def test_deveria_criar_tabela_de_pacientes_com_rls_ativada_e_forcada_e_politica_por_dono(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange / Act
    _migrar_do_zero(engine, monkeypatch)

    # Assert
    with engine.connect() as conexao:
        rls = conexao.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity "
                "FROM pg_class WHERE relname = 'patients'"
            )
        ).one()
        politicas: Sequence[str] = (
            conexao.execute(text("SELECT policyname FROM pg_policies WHERE tablename = 'patients'"))
            .scalars()
            .all()
        )
        indices: Sequence[str] = (
            conexao.execute(text("SELECT indexname FROM pg_indexes WHERE tablename = 'patients'"))
            .scalars()
            .all()
        )
        privilegio: bool = conexao.execute(
            text("SELECT has_table_privilege('saudia_app', 'patients', 'SELECT, DELETE')")
        ).scalar_one()
    assert tuple(rls) == (True, True)
    assert list(politicas) == ["patients_owner_isolation"]
    assert "uq_patients_owner_name_identification" in indices
    assert privilegio is True


def test_deveria_reverter_a_migracao_0003_sem_deixar_papel_nem_tabela(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0002")

    # Assert
    with engine.connect() as conexao:
        papel = conexao.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'saudia_app'")).first()
    assert papel is None
    assert "patients" not in set(inspect(engine).get_table_names())
    command.upgrade(config, "head")
