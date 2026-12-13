"""Isolamento da credencial de IA por RLS: o banco recusa outro dono, sem depender da aplicação."""

import uuid
from collections.abc import Sequence
from typing import Any, cast

import pytest
from sqlalchemy import CursorResult, Result, text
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


def _linhas_afetadas(resultado: Result[Any]) -> int:
    """Linhas afetadas por um UPDATE/DELETE."""
    return cast(CursorResult[Any], resultado).rowcount


def _criar_credencial(sessao: Session, dono: uuid.UUID, modelo: str) -> None:
    bind_current_user(sessao, dono)
    sessao.execute(
        text(
            "INSERT INTO ai_credentials (id, owner_id, provider, model, encrypted_api_key,"
            " key_suffix) VALUES (gen_random_uuid(), :dono, 'fake', :modelo, 'cifrado', 'abcd')"
        ),
        {"dono": dono, "modelo": modelo},
    )


@pytest.fixture
def dois_profissionais(sessao_da_aplicacao: Session) -> tuple[Session, uuid.UUID, uuid.UUID]:
    sessao = sessao_da_aplicacao
    a, b = _criar_usuario(sessao), _criar_usuario(sessao)
    _criar_credencial(sessao, a, "modelo-de-a")
    _criar_credencial(sessao, b, "modelo-de-b")
    return sessao, a, b


def test_deveria_devolver_so_a_credencial_do_contexto_mesmo_sem_filtro_na_consulta(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, _ = dois_profissionais
    bind_current_user(sessao, a)

    # Act
    modelos: Sequence[str] = (
        sessao.execute(text("SELECT model FROM ai_credentials")).scalars().all()
    )

    # Assert
    assert list(modelos) == ["modelo-de-a"]


def test_deveria_recusar_insercao_de_credencial_em_nome_de_outro_dono(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_profissionais
    bind_current_user(sessao, a)

    # Act e Assert
    with pytest.raises(DBAPIError), sessao.begin_nested():
        sessao.execute(
            text(
                "INSERT INTO ai_credentials (id, owner_id, provider, model, encrypted_api_key,"
                " key_suffix) VALUES (gen_random_uuid(), :dono, 'fake', 'x', 'c', 'abcd')"
            ),
            {"dono": b},
        )


def test_deveria_ignorar_alteracao_e_exclusao_de_credencial_de_outro_dono(
    dois_profissionais: tuple[Session, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    sessao, a, b = dois_profissionais
    bind_current_user(sessao, a)

    # Act
    alteradas = _linhas_afetadas(
        sessao.execute(
            text("UPDATE ai_credentials SET model = 'hackeado' WHERE owner_id = :b"), {"b": b}
        )
    )
    removidas = _linhas_afetadas(
        sessao.execute(text("DELETE FROM ai_credentials WHERE owner_id = :b"), {"b": b})
    )

    # Assert
    bind_current_user(sessao, b)
    modelo: str = sessao.execute(text("SELECT model FROM ai_credentials")).scalar_one()
    assert (alteradas, removidas) == (0, 0)
    assert modelo == "modelo-de-b"


def test_deveria_negar_credencial_quando_nao_ha_profissional_no_contexto(
    sessao_da_aplicacao: Session,
) -> None:
    # Arrange
    dono = _criar_usuario(sessao_da_aplicacao)
    _criar_credencial(sessao_da_aplicacao, dono, "modelo")
    sessao_da_aplicacao.info.pop("current_user_id", None)
    sessao_da_aplicacao.execute(text("SELECT set_config('app.current_user_id', '', true)"))

    # Act
    total: int = sessao_da_aplicacao.execute(
        text("SELECT count(*) FROM ai_credentials")
    ).scalar_one()

    # Assert
    assert total == 0
