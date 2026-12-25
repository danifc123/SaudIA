"""Isolamento das imagens do modelo por RLS: o banco recusa outro dono, sem a aplicação."""

import uuid
from collections.abc import Callable
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
INSERIR_MODELO = text(
    "INSERT INTO templates (id, owner_id, name, status, declared_no_patient_data_at)"
    " VALUES (:id, :dono, :nome, 'review', now())"
)
INSERIR_IMAGEM = text(
    "INSERT INTO template_assets (id, owner_id, template_id, role, mime, width_px, height_px,"
    " size_bytes, source, content_encrypted)"
    " VALUES (gen_random_uuid(), :dono, :modelo, 'logo', 'image/png', 10, 10, 3, 'uploaded',"
    " :conteudo)"
)


@pytest.fixture
def dois_donos(
    sessao_da_aplicacao: Session, criar_dono: CriarDono
) -> tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID]:
    a, b = criar_dono(), criar_dono()
    modelo_de_b = uuid.uuid4()
    for dono, modelo, nome in ((a, uuid.uuid4(), "Modelo de A"), (b, modelo_de_b, "Modelo de B")):
        bind_current_user(sessao_da_aplicacao, dono)
        sessao_da_aplicacao.execute(INSERIR_MODELO, {"id": modelo, "dono": dono, "nome": nome})
        sessao_da_aplicacao.execute(
            INSERIR_IMAGEM, {"dono": dono, "modelo": modelo, "conteudo": b"abc"}
        )
    return sessao_da_aplicacao, a, b, modelo_de_b


def test_deveria_devolver_so_as_imagens_do_contexto_mesmo_sem_filtro_na_consulta(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    donos = list(sessao.execute(text("SELECT owner_id FROM template_assets")).scalars().all())

    # Assert
    assert donos == [a]


def test_deveria_recusar_insercao_de_imagem_em_nome_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b, modelo_de_b = dois_donos
    bind_current_user(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(INSERIR_IMAGEM, {"dono": b, "modelo": modelo_de_b, "conteudo": b"x"})


def test_deveria_ignorar_alteracao_e_exclusao_de_imagem_de_outro_dono(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b, _ = dois_donos
    bind_current_user(sessao, a)

    # Act
    alteradas = cast(
        CursorResult[Any],
        sessao.execute(
            text("UPDATE template_assets SET role = 'image' WHERE owner_id = :b"), {"b": b}
        ),
    ).rowcount
    removidas = cast(
        CursorResult[Any],
        sessao.execute(text("DELETE FROM template_assets WHERE owner_id = :b"), {"b": b}),
    ).rowcount

    # Assert
    bind_current_user(sessao, b)
    papel: str = sessao.execute(text("SELECT role FROM template_assets")).scalar_one()
    assert (alteradas, removidas, papel) == (0, 0, "logo")


def test_deveria_negar_imagens_quando_nao_ha_profissional_no_contexto(
    dois_donos: tuple[Session, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, _, _, _ = dois_donos
    sessao.info.pop("current_user_id", None)
    sessao.execute(text("SELECT set_config('app.current_user_id', '', true)"))

    # Act
    total: int = sessao.execute(text("SELECT count(*) FROM template_assets")).scalar_one()

    # Assert
    assert total == 0
