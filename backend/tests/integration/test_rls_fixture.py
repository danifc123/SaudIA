from sqlalchemy import Engine, text
from sqlalchemy.orm import Session


def test_deveria_desfazer_os_dados_da_sessao_da_aplicacao_ao_final_do_teste(
    sessao_da_aplicacao: Session, engine: Engine
) -> None:
    # Arrange
    sessao_da_aplicacao.execute(
        text(
            "INSERT INTO users (id, email, name, password_hash, role, status, must_change_password,"
            " totp_enabled, failed_attempts) VALUES (gen_random_uuid(), 'rls-fixture@exemplo.test',"
            " 'Fictício', 'hash', 'profissional', 'active', false, false, 0)"
        )
    )

    # Act
    papel: str = sessao_da_aplicacao.execute(text("SELECT current_user")).scalar_one()

    # Assert
    assert papel == "saudia_app"
    assert (
        sessao_da_aplicacao.execute(
            text("SELECT count(*) FROM users WHERE email = 'rls-fixture@exemplo.test'")
        ).scalar_one()
        == 1
    )


def test_nao_deveria_haver_resquicio_do_teste_anterior_no_banco(engine: Engine) -> None:
    # Arrange / Act
    with engine.connect() as conexao:
        total: int = conexao.execute(
            text("SELECT count(*) FROM users WHERE email = 'rls-fixture@exemplo.test'")
        ).scalar_one()

    # Assert
    assert total == 0
