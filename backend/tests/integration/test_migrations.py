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


def test_deveria_criar_credencial_de_ia_e_fila_com_rls_forcada_e_funcao_de_reserva_na_migracao_0004(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    with engine.connect() as conexao:
        rls = conexao.execute(
            text(
                "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class"
                " WHERE relname IN ('ai_credentials', 'jobs') ORDER BY relname"
            )
        ).all()
        pode_chamar: bool = conexao.execute(
            text(
                "SELECT has_function_privilege('saudia_app',"
                " 'claim_next_job(timestamptz, integer)', 'EXECUTE')"
            )
        ).scalar_one()
        publico_pode: bool = conexao.execute(
            text(
                "SELECT has_function_privilege('public',"
                " 'claim_next_job(timestamptz, integer)', 'EXECUTE')"
            )
        ).scalar_one()

    # Assert
    assert [tuple(linha) for linha in rls] == [
        ("ai_credentials", True, True),
        ("jobs", True, True),
    ]
    assert pode_chamar is True and publico_pode is False


def test_deveria_reverter_a_migracao_0004_sem_deixar_tabelas_nem_funcao(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0003")

    # Assert
    tabelas = set(inspect(engine).get_table_names())
    with engine.connect() as conexao:
        funcao = conexao.execute(
            text("SELECT 1 FROM pg_proc WHERE proname = 'claim_next_job'")
        ).first()
    assert {"ai_credentials", "jobs"}.isdisjoint(tabelas)
    assert funcao is None
    command.upgrade(config, "head")


def test_deveria_criar_tabela_de_modelos_com_rls_forcada_e_indice_unico_na_migracao_0005(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    with engine.connect() as conexao:
        rls = conexao.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                " WHERE relname = 'templates'"
            )
        ).one()
        politicas: list[str] = list(
            conexao.execute(
                text("SELECT policyname FROM pg_policies WHERE tablename = 'templates'")
            ).scalars()
        )
    indices = {i["name"] for i in inspect(engine).get_indexes("templates")}

    # Assert
    assert tuple(rls) == (True, True)
    assert list(politicas) == ["templates_owner_isolation"]
    assert "uq_templates_owner_name" in indices


def test_deveria_reverter_a_migracao_0005_sem_deixar_a_tabela_de_modelos(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0004")

    # Assert
    assert "templates" not in set(inspect(engine).get_table_names())
    command.upgrade(config, "head")


def test_deveria_criar_tabelas_do_drive_com_rls_forcada_e_unicidade_na_migracao_0006(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    with engine.connect() as conexao:
        rls = {
            tabela: tuple(
                conexao.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                        " WHERE relname = :t"
                    ),
                    {"t": tabela},
                ).one()
            )
            for tabela in ("drive_connections", "drive_files")
        }
        politicas: set[str] = set(
            conexao.execute(
                text(
                    "SELECT policyname FROM pg_policies"
                    " WHERE tablename IN ('drive_connections', 'drive_files')"
                )
            ).scalars()
        )
    inspetor = inspect(engine)
    unicos_conexao = {
        tuple(u["column_names"]) for u in inspetor.get_unique_constraints("drive_connections")
    }
    unicos_arquivo = {
        tuple(u["column_names"]) for u in inspetor.get_unique_constraints("drive_files")
    }

    # Assert
    assert rls == {"drive_connections": (True, True), "drive_files": (True, True)}
    assert politicas == {"drive_connections_owner_isolation", "drive_files_owner_isolation"}
    assert ("owner_id",) in unicos_conexao
    assert ("owner_id", "drive_file_id") in unicos_arquivo


def test_deveria_reverter_a_migracao_0006_sem_deixar_as_tabelas_do_drive(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0005")

    # Assert
    tabelas = set(inspect(engine).get_table_names())
    assert not {"drive_connections", "drive_files"} & tabelas
    command.upgrade(config, "head")


def test_deveria_criar_a_tabela_de_laudos_com_rls_forcada_indices_e_chaves_na_migracao_0007(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    with engine.connect() as conexao:
        rls = conexao.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'reports'"
            )
        ).one()
        politicas: list[str] = list(
            conexao.execute(
                text("SELECT policyname FROM pg_policies WHERE tablename = 'reports'")
            ).scalars()
        )
        checks: list[str] = list(
            conexao.execute(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                    " WHERE conrelid = 'reports'::regclass AND contype = 'c'"
                )
            ).scalars()
        )
    inspetor = inspect(engine)
    indices = {i["name"]: tuple(i["column_names"]) for i in inspetor.get_indexes("reports")}
    chaves = {
        fk["referred_table"]: fk["options"].get("ondelete")
        for fk in inspetor.get_foreign_keys("reports")
    }

    # Assert
    assert tuple(rls) == (True, True)
    assert politicas == ["reports_owner_isolation"]
    assert indices["ix_reports_owner_patient"] == ("owner_id", "patient_id")
    assert indices["ix_reports_owner_status"] == ("owner_id", "status")
    assert chaves == {"users": "CASCADE", "patients": "CASCADE", "templates": "SET NULL"}
    assert any("generating" in c and "approved" in c and "failed" in c for c in checks)


def test_deveria_reverter_a_migracao_0007_sem_deixar_a_tabela_de_laudos(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0006")

    # Assert
    assert "reports" not in set(inspect(engine).get_table_names())
    command.upgrade(config, "head")


def _rls_politicas_checks_indices_e_chaves(
    engine: Engine, tabela: str
) -> tuple[tuple[bool, bool], list[str], list[str], dict[str, tuple[str, ...]], dict[str, str]]:
    with engine.connect() as conexao:
        rls = conexao.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                f" WHERE relname = '{tabela}'"
            )
        ).one()
        politicas: list[str] = list(
            conexao.execute(
                text(f"SELECT policyname FROM pg_policies WHERE tablename = '{tabela}'")
            ).scalars()
        )
        checks: list[str] = list(
            conexao.execute(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                    f" WHERE conrelid = '{tabela}'::regclass AND contype = 'c'"
                )
            ).scalars()
        )
    inspetor = inspect(engine)
    indices = {i["name"]: tuple(i["column_names"]) for i in inspetor.get_indexes(tabela)}
    chaves = {
        fk["referred_table"]: fk["options"].get("ondelete")
        for fk in inspetor.get_foreign_keys(tabela)
    }
    return (bool(rls[0]), bool(rls[1])), politicas, checks, indices, chaves


def test_deveria_criar_a_tabela_de_imagens_do_modelo_com_rls_forcada_checks_e_chaves_na_0008(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    rls, politicas, checks, indices, chaves = _rls_politicas_checks_indices_e_chaves(
        engine, "template_assets"
    )

    # Assert
    assert rls == (True, True)
    assert politicas == ["template_assets_owner_isolation"]
    assert indices["ix_template_assets_template"] == ("template_id",)
    assert chaves == {"users": "CASCADE", "templates": "CASCADE"}
    assert any("logo" in c and "image" in c for c in checks)
    assert any("image/png" in c and "image/jpeg" in c for c in checks)
    assert any("uploaded" in c and "extracted" in c for c in checks)


def test_deveria_criar_a_tabela_de_imagens_do_laudo_com_rls_forcada_e_unicidade_na_0008(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    _migrar_do_zero(engine, monkeypatch)

    # Act
    rls, politicas, checks, _indices, chaves = _rls_politicas_checks_indices_e_chaves(
        engine, "report_assets"
    )
    unicas = [
        tuple(u["column_names"]) for u in inspect(engine).get_unique_constraints("report_assets")
    ]

    # Assert
    assert rls == (True, True)
    assert politicas == ["report_assets_owner_isolation"]
    assert chaves == {"users": "CASCADE", "reports": "CASCADE"}
    assert ("report_id", "asset_id") in unicas
    assert any("image/png" in c and "image/jpeg" in c for c in checks)


def test_deveria_reverter_a_migracao_0008_sem_deixar_as_tabelas_de_imagens(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    config = _migrar_do_zero(engine, monkeypatch)

    # Act
    command.downgrade(config, "0007")

    # Assert
    assert not {"template_assets", "report_assets"} & set(inspect(engine).get_table_names())
    command.upgrade(config, "head")
