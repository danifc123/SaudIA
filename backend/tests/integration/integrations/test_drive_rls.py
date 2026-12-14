"""Isolamento das tabelas do Drive por RLS: o banco recusa outro dono, sem a aplicação."""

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
INSERIR_CONEXAO = text(
    "INSERT INTO drive_connections (id, owner_id, status)"
    " VALUES (gen_random_uuid(), :dono, 'pending')"
)
INSERIR_ARQUIVO = text(
    "INSERT INTO drive_files (id, owner_id, drive_file_id, name)"
    " VALUES (gen_random_uuid(), :dono, :arquivo, :nome)"
)


@pytest.fixture
def dois_donos(sessao_da_aplicacao: Session, criar_dono: CriarDono) -> Contexto:
    a, b = criar_dono(), criar_dono()
    for dono, arquivo in ((a, "arquivo-a"), (b, "arquivo-b")):
        bind_current_user(sessao_da_aplicacao, dono)
        sessao_da_aplicacao.execute(INSERIR_CONEXAO, {"dono": dono})
        sessao_da_aplicacao.execute(
            INSERIR_ARQUIVO, {"dono": dono, "arquivo": arquivo, "nome": f"{arquivo}.pdf"}
        )
    return sessao_da_aplicacao, a, b


def test_deveria_devolver_so_as_linhas_do_contexto_nas_duas_tabelas_mesmo_sem_filtro(
    dois_donos: Contexto,
) -> None:
    # Arrange
    sessao, a, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    conexoes: list[uuid.UUID] = list(
        sessao.execute(text("SELECT owner_id FROM drive_connections")).scalars()
    )
    arquivos: list[str] = list(
        sessao.execute(text("SELECT drive_file_id FROM drive_files")).scalars()
    )

    # Assert
    assert conexoes == [a]
    assert arquivos == ["arquivo-a"]


@pytest.mark.parametrize("tabela", ["drive_connections", "drive_files"])
def test_deveria_recusar_insercao_em_nome_de_outro_dono(dois_donos: Contexto, tabela: str) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)
    insercao = INSERIR_CONEXAO if tabela == "drive_connections" else INSERIR_ARQUIVO

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(insercao, {"dono": b, "arquivo": "invasor", "nome": "invasor.pdf"})


@pytest.mark.parametrize("tabela", ["drive_connections", "drive_files"])
def test_deveria_ignorar_alteracao_e_exclusao_de_linha_de_outro_dono(
    dois_donos: Contexto, tabela: str
) -> None:
    # Arrange
    sessao, a, b = dois_donos
    bind_current_user(sessao, a)

    # Act
    alteradas = cast(
        CursorResult[Any],
        sessao.execute(
            text(f"UPDATE {tabela} SET owner_id = owner_id WHERE owner_id = :b"), {"b": b}
        ),
    )
    apagadas = cast(
        CursorResult[Any],
        sessao.execute(text(f"DELETE FROM {tabela} WHERE owner_id = :b"), {"b": b}),
    )

    # Assert
    assert (alteradas.rowcount, apagadas.rowcount) == (0, 0)
    bind_current_user(sessao, b)
    assert sessao.execute(text(f"SELECT count(*) FROM {tabela}")).scalar_one() == 1
