"""Isolamento da tabela de laudos por RLS: o banco recusa outro dono, sem a aplicação."""

import uuid
from collections.abc import Callable
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
Contexto = tuple[Session, uuid.UUID, uuid.UUID]
INSERIR_PACIENTE = text("INSERT INTO patients (id, owner_id, name) VALUES (:id, :dono, :nome)")
INSERIR_LAUDO = text(
    "INSERT INTO reports (id, owner_id, patient_id, status)"
    " VALUES (gen_random_uuid(), :dono, :paciente, 'draft')"
)


def _paciente(sessao: Session, dono: uuid.UUID) -> uuid.UUID:
    paciente = uuid.uuid4()
    sessao.execute(
        INSERIR_PACIENTE, {"id": paciente, "dono": dono, "nome": f"Paciente {paciente.hex[:8]}"}
    )
    return paciente


@pytest.fixture
def dois_donos(sessao_da_aplicacao: Session, criar_dono: CriarDono) -> Contexto:
    a, b = criar_dono(), criar_dono()
    for dono in (a, b):
        bind_current_user(sessao_da_aplicacao, dono)
        sessao_da_aplicacao.execute(
            INSERIR_LAUDO, {"dono": dono, "paciente": _paciente(sessao_da_aplicacao, dono)}
        )
    return sessao_da_aplicacao, a, b


def test_deveria_devolver_so_os_laudos_do_contexto_mesmo_sem_filtro(dois_donos: Contexto) -> None:
    # Arrange
    sessao, a, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    donos: list[uuid.UUID] = list(sessao.execute(text("SELECT owner_id FROM reports")).scalars())

    # Assert
    assert donos == [a]


def test_deveria_recusar_insercao_de_laudo_em_nome_de_outro_dono(dois_donos: Contexto) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)
    paciente = _paciente(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(INSERIR_LAUDO, {"dono": b, "paciente": paciente})


def test_deveria_ignorar_alteracao_e_exclusao_de_laudo_de_outro_dono(dois_donos: Contexto) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act
    alterados = cast(
        CursorResult[Any],
        sessao.execute(
            text("UPDATE reports SET status = 'approved' WHERE owner_id = :b"), {"b": b}
        ),
    )
    apagados = cast(
        CursorResult[Any], sessao.execute(text("DELETE FROM reports WHERE owner_id = :b"), {"b": b})
    )

    # Assert
    assert (alterados.rowcount, apagados.rowcount) == (0, 0)
    bind_current_user(sessao, b)
    assert sessao.execute(text("SELECT status FROM reports")).scalar_one() == "draft"
