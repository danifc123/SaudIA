import uuid
from collections.abc import Sequence
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.shared.rls import bind_current_user


def _criar_usuario(sessao: Session) -> uuid.UUID:
    usuario = uuid.uuid4()
    sessao.execute(
        text(
            "INSERT INTO users (id, email, name, password_hash, role, status, must_change_password,"
            " totp_enabled, failed_attempts) VALUES (:id, :email, 'Fictício', 'hash',"
            " 'profissional', 'active', false, false, 0)"
        ),
        {"id": usuario, "email": f"{usuario.hex[:10]}@exemplo.test"},
    )
    return usuario


def _criar_paciente(sessao: Session, dono: uuid.UUID, nome: str) -> None:
    bind_current_user(sessao, dono)
    sessao.execute(
        text("INSERT INTO patients (id, owner_id, name) VALUES (gen_random_uuid(), :dono, :nome)"),
        {"dono": dono, "nome": nome},
    )


def _nomes(sessao: Session) -> list[str]:
    linhas: Sequence[str] = (
        sessao.execute(text("SELECT name FROM patients ORDER BY name")).scalars().all()
    )
    return list(linhas)


@pytest.fixture
def dois_profissionais(sessao_da_aplicacao: Session) -> tuple[Session, uuid.UUID, uuid.UUID]:
    """Dois profissionais, cada um com um paciente fictício."""
    sessao = sessao_da_aplicacao
    a, b = _criar_usuario(sessao), _criar_usuario(sessao)
    _criar_paciente(sessao, a, "Paciente Fictício de A")
    _criar_paciente(sessao, b, "Paciente Fictício de B")
    return sessao, a, b


def test_deveria_recusar_leitura_de_pacientes_de_outro_profissional_mesmo_sem_filtro_na_consulta(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _ = dois_profissionais
    bind_current_user(sessao, a)

    # Act
    nomes = _nomes(sessao)

    # Assert
    assert nomes == ["Paciente Fictício de A"]


def test_deveria_recusar_insercao_de_paciente_em_nome_de_outro_dono(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_profissionais
    bind_current_user(sessao, a)

    # Act / Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(
            text("INSERT INTO patients (id, owner_id, name) VALUES (gen_random_uuid(), :b, 'X')"),
            {"b": b},
        )


def test_deveria_nao_alterar_nem_excluir_pacientes_de_outro_dono_em_comando_sem_filtro(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_profissionais
    bind_current_user(sessao, a)

    # Act
    alterados = cast(
        CursorResult[Any], sessao.execute(text("UPDATE patients SET name = 'Alterado'"))
    ).rowcount
    bind_current_user(sessao, a)
    excluidos = cast(CursorResult[Any], sessao.execute(text("DELETE FROM patients"))).rowcount
    bind_current_user(sessao, b)

    # Assert
    assert (alterados, excluidos) == (1, 1)
    assert _nomes(sessao) == ["Paciente Fictício de B"]


def test_deveria_impedir_mover_paciente_para_outro_dono(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_profissionais
    bind_current_user(sessao, a)

    # Act / Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(text("UPDATE patients SET owner_id = :b"), {"b": b})


def test_deveria_nao_devolver_pacientes_quando_nao_houver_contexto_de_profissional(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, _, _ = dois_profissionais
    sessao.execute(text("SELECT set_config('app.current_user_id', '', true)"))

    # Act
    nomes = _nomes(sessao)

    # Assert
    assert nomes == []


def test_deveria_recusar_desligar_a_seguranca_por_linha(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _ = dois_profissionais
    bind_current_user(sessao, a)

    # Act
    try:
        with sessao.begin_nested():
            sessao.execute(text("SET LOCAL row_security = off"))
            nomes = _nomes(sessao)
    except DBAPIError:
        nomes = ["recusado pelo banco"]

    # Assert
    assert nomes in (["recusado pelo banco"], ["Paciente Fictício de A"])


def test_deveria_ver_todas_as_linhas_no_controle_quando_a_conexao_for_de_superusuario(
    engine: Engine, esquema_migrado: None
) -> None:
    # Arrange
    with engine.connect() as conexao:
        transacao = conexao.begin()
        sessao = Session(bind=conexao)
        a, b = _criar_usuario(sessao), _criar_usuario(sessao)
        sessao.execute(text("RESET ROLE"))
        for dono, nome in ((a, "Controle A"), (b, "Controle B")):
            sessao.execute(
                text(
                    "INSERT INTO patients (id, owner_id, name) VALUES (gen_random_uuid(), :d, :n)"
                ),
                {"d": dono, "n": nome},
            )

        # Act
        nomes = _nomes(sessao)
        transacao.rollback()

    # Assert
    assert nomes == ["Controle A", "Controle B"]
