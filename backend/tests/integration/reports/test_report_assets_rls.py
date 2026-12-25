"""Isolamento das imagens do laudo por RLS: o banco recusa outro dono, sem a aplicação."""

import uuid
from collections.abc import Callable
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
Contexto = tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID]
INSERIR_PACIENTE = text("INSERT INTO patients (id, owner_id, name) VALUES (:id, :dono, :nome)")
INSERIR_LAUDO = text(
    "INSERT INTO reports (id, owner_id, patient_id, status) VALUES (:id, :dono, :paciente, 'draft')"
)
INSERIR_IMAGEM = text(
    "INSERT INTO report_assets (id, owner_id, report_id, asset_id, role, mime, width_px,"
    " height_px, content_encrypted)"
    " VALUES (gen_random_uuid(), :dono, :laudo, gen_random_uuid(), 'logo', 'image/png', 10, 10,"
    " :conteudo)"
)


@pytest.fixture
def dois_donos(sessao_da_aplicacao: Session, criar_dono: CriarDono) -> Contexto:
    a, b = criar_dono(), criar_dono()
    laudo_de_b = uuid.uuid4()
    for dono, laudo in ((a, uuid.uuid4()), (b, laudo_de_b)):
        bind_current_user(sessao_da_aplicacao, dono)
        paciente = uuid.uuid4()
        sessao_da_aplicacao.execute(
            INSERIR_PACIENTE, {"id": paciente, "dono": dono, "nome": f"Paciente {paciente.hex[:8]}"}
        )
        sessao_da_aplicacao.execute(
            INSERIR_LAUDO, {"id": laudo, "dono": dono, "paciente": paciente}
        )
        sessao_da_aplicacao.execute(
            INSERIR_IMAGEM, {"dono": dono, "laudo": laudo, "conteudo": b"abc"}
        )
    return sessao_da_aplicacao, a, b, laudo_de_b


def test_deveria_devolver_so_as_imagens_do_contexto_mesmo_sem_filtro(dois_donos: Contexto) -> None:
    # Arrange
    sessao, a, _, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    donos = list(sessao.execute(text("SELECT owner_id FROM report_assets")).scalars())

    # Assert
    assert donos == [a]


def test_deveria_recusar_insercao_de_imagem_em_nome_de_outro_dono(dois_donos: Contexto) -> None:
    # Arrange
    sessao, a, b, laudo_de_b = dois_donos
    bind_current_user(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(INSERIR_IMAGEM, {"dono": b, "laudo": laudo_de_b, "conteudo": b"x"})


def test_deveria_ignorar_alteracao_e_exclusao_de_imagem_de_outro_dono(
    dois_donos: Contexto,
) -> None:
    # Arrange
    sessao, a, b, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    alteradas = cast(
        CursorResult[Any],
        sessao.execute(
            text("UPDATE report_assets SET role = 'image' WHERE owner_id = :b"), {"b": b}
        ),
    ).rowcount
    removidas = cast(
        CursorResult[Any],
        sessao.execute(text("DELETE FROM report_assets WHERE owner_id = :b"), {"b": b}),
    ).rowcount

    # Assert
    bind_current_user(sessao, b)
    papel: str = sessao.execute(text("SELECT role FROM report_assets")).scalar_one()
    assert (alteradas, removidas, papel) == (0, 0, "logo")


def test_deveria_negar_imagens_quando_nao_ha_profissional_no_contexto(
    dois_donos: Contexto,
) -> None:
    # Arrange
    sessao, _, _, _ = dois_donos
    sessao.info.pop("current_user_id", None)
    sessao.execute(text("SELECT set_config('app.current_user_id', '', true)"))

    # Act
    total: int = sessao.execute(text("SELECT count(*) FROM report_assets")).scalar_one()

    # Assert
    assert total == 0
