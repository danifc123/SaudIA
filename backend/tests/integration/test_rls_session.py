import uuid

from sqlalchemy import Engine, text

from app.database import create_session_factory
from app.shared.rls import bind_current_user


def test_deveria_executar_a_sessao_da_aplicacao_com_o_papel_saudia_app(
    engine: Engine, esquema_migrado: None
) -> None:
    # Arrange
    fabrica = create_session_factory(engine)

    # Act
    with fabrica() as sessao:
        papel: str = sessao.execute(text("SELECT current_user")).scalar_one()
        privilegiado: bool = sessao.execute(
            text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).scalar_one()

    # Assert
    assert papel == "saudia_app"
    assert privilegiado is False


def test_deveria_aplicar_o_contexto_do_profissional_na_transacao(
    engine: Engine, esquema_migrado: None
) -> None:
    # Arrange
    profissional = uuid.uuid4()
    fabrica = create_session_factory(engine)

    # Act
    with fabrica() as sessao:
        bind_current_user(sessao, profissional)
        contexto: str | None = sessao.execute(
            text("SELECT current_setting('app.current_user_id', true)")
        ).scalar_one()

    # Assert
    assert contexto == str(profissional)


def test_deveria_reaplicar_o_contexto_apos_commit(engine: Engine, esquema_migrado: None) -> None:
    # Arrange
    profissional = uuid.uuid4()
    fabrica = create_session_factory(engine)

    # Act
    with fabrica() as sessao:
        bind_current_user(sessao, profissional)
        sessao.execute(text("SELECT 1"))
        sessao.commit()
        contexto: str | None = sessao.execute(
            text("SELECT current_setting('app.current_user_id', true)")
        ).scalar_one()
        papel: str = sessao.execute(text("SELECT current_user")).scalar_one()

    # Assert
    assert contexto == str(profissional)
    assert papel == "saudia_app"


def test_deveria_ficar_sem_contexto_quando_nenhum_profissional_for_definido(
    engine: Engine, esquema_migrado: None
) -> None:
    # Arrange
    fabrica = create_session_factory(engine)

    # Act
    with fabrica() as sessao:
        contexto: str | None = sessao.execute(
            text("SELECT nullif(current_setting('app.current_user_id', true), '')")
        ).scalar_one()

    # Assert
    assert contexto is None
