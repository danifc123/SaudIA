"""Isolamento dos modelos por RLS: o banco recusa outro dono, sem depender da aplicação."""

import uuid
from collections.abc import Callable
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
INSERIR = text(
    "INSERT INTO templates (id, owner_id, name, status, declared_no_patient_data_at)"
    " VALUES (gen_random_uuid(), :dono, :nome, 'importing', now())"
)


@pytest.fixture
def dois_donos(
    sessao_da_aplicacao: Session, criar_dono: CriarDono
) -> tuple[Session, uuid.UUID, uuid.UUID]:
    a, b = criar_dono(), criar_dono()
    for dono, nome in ((a, "Modelo de A"), (b, "Modelo de B")):
        bind_current_user(sessao_da_aplicacao, dono)
        sessao_da_aplicacao.execute(INSERIR, {"dono": dono, "nome": nome})
    return sessao_da_aplicacao, a, b


def test_deveria_devolver_so_os_modelos_do_contexto_mesmo_sem_filtro_na_consulta(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    nomes: list[str] = list(sessao.execute(text("SELECT name FROM templates")).scalars().all())

    # Assert
    assert nomes == ["Modelo de A"]


def test_deveria_recusar_insercao_de_modelo_em_nome_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(INSERIR, {"dono": b, "nome": "Invasor"})


def test_deveria_ignorar_alteracao_e_exclusao_de_modelo_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act
    alterados = cast(
        CursorResult[Any],
        sessao.execute(text("UPDATE templates SET name = 'x' WHERE owner_id = :b"), {"b": b}),
    ).rowcount
    removidos = cast(
        CursorResult[Any],
        sessao.execute(text("DELETE FROM templates WHERE owner_id = :b"), {"b": b}),
    ).rowcount

    # Assert
    bind_current_user(sessao, b)
    nome: str = sessao.execute(text("SELECT name FROM templates")).scalar_one()
    assert (alterados, removidos, nome) == (0, 0, "Modelo de B")


def test_deveria_negar_modelos_quando_nao_ha_profissional_no_contexto(
    sessao_da_aplicacao: Session, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    bind_current_user(sessao_da_aplicacao, dono)
    sessao_da_aplicacao.execute(INSERIR, {"dono": dono, "nome": "Modelo"})
    sessao_da_aplicacao.info.pop("current_user_id", None)
    sessao_da_aplicacao.execute(text("SELECT set_config('app.current_user_id', '', true)"))

    # Act
    total: int = sessao_da_aplicacao.execute(text("SELECT count(*) FROM templates")).scalar_one()

    # Assert
    assert total == 0
