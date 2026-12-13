import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from app.modules.patients.repositories.patient_repository import (
    DuplicatePatientError,
    PatientRepository,
)
from app.shared.rls import bind_current_user

Criar = Callable[[Session], uuid.UUID]


def _novo(repositorio: PatientRepository, dono: uuid.UUID, nome: str, numero: str | None = None):  # type: ignore[no-untyped-def]
    return repositorio.add(dono, name=nome, identification_number=numero, birth_date=None)


def test_deveria_criar_e_buscar_paciente_do_proprio_dono(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)

    # Act
    criado = repositorio.add(
        dono, name="Maria Fictícia", identification_number="0123", birth_date=date(2015, 3, 9)
    )
    encontrado = repositorio.get(dono, criado.id)

    # Assert
    assert encontrado is not None
    assert (encontrado.name, encontrado.identification_number) == ("Maria Fictícia", "0123")
    assert encontrado.birth_date == date(2015, 3, 9)
    assert encontrado.owner_id == dono


def test_deveria_filtrar_por_dono_mesmo_com_a_rls_fora_do_caminho(
    session: Session, criar_dono: Criar
) -> None:
    # Arrange (sessão de superusuário: a RLS não atua, só o filtro do repositório)
    a, b = criar_dono(session), criar_dono(session)
    repositorio = PatientRepository(session)
    de_b = _novo(repositorio, b, "Paciente de B")
    _novo(repositorio, a, "Paciente de A")

    # Act
    consulta = repositorio.get(a, de_b.id)
    lista = repositorio.list(a, query=None, include_archived=True, limit=50, offset=0)

    # Assert
    assert consulta is None
    assert [p.name for p in lista] == ["Paciente de A"]


@pytest.mark.parametrize(
    ("segundo_nome", "segundo_numero"),
    [("maria  fictícia", None), ("MARIA FICTÍCIA", None)],
)
def test_deveria_recusar_homonimo_ambos_sem_numero_ignorando_caixa_e_espacos(
    sessao_da_aplicacao: Session, criar_dono: Criar, segundo_nome: str, segundo_numero: str | None
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    _novo(repositorio, dono, "Maria Fictícia")

    # Act / Assert
    with pytest.raises(DuplicatePatientError):
        _novo(repositorio, dono, segundo_nome.replace("  ", " "), segundo_numero)


def test_deveria_recusar_homonimo_com_o_mesmo_numero(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    _novo(repositorio, dono, "Maria Fictícia", "0123")

    # Act / Assert
    with pytest.raises(DuplicatePatientError):
        _novo(repositorio, dono, "maria fictícia", "0123")


def test_deveria_aceitar_homonimo_com_numero_diferente_ou_ausente(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    _novo(repositorio, dono, "Maria Fictícia")

    # Act
    com_numero = _novo(repositorio, dono, "Maria Fictícia", "0123")
    outro_numero = _novo(repositorio, dono, "Maria Fictícia", "0456")

    # Assert
    assert {com_numero.identification_number, outro_numero.identification_number} == {
        "0123",
        "0456",
    }


def test_deveria_aceitar_o_mesmo_nome_em_donos_diferentes(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    sessao = sessao_da_aplicacao
    a, b = criar_dono(sessao), criar_dono(sessao)
    repositorio = PatientRepository(sessao)
    bind_current_user(sessao, a)
    _novo(repositorio, a, "Maria Fictícia")

    # Act
    bind_current_user(sessao, b)
    do_b = _novo(repositorio, b, "Maria Fictícia")

    # Assert
    assert do_b.owner_id == b


def test_deveria_manter_a_sessao_utilizavel_apos_um_homonimo_recusado(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    _novo(repositorio, dono, "Maria Fictícia")
    with pytest.raises(DuplicatePatientError):
        _novo(repositorio, dono, "Maria Fictícia")

    # Act
    outro = _novo(repositorio, dono, "Ana Fictícia")

    # Assert
    assert outro.id is not None


def test_deveria_excluir_o_paciente_do_dono(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    paciente = _novo(repositorio, dono, "Maria Fictícia")

    # Act
    repositorio.delete(paciente)

    # Assert
    assert repositorio.get(dono, paciente.id) is None


def test_deveria_guardar_a_data_de_arquivamento(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    paciente = _novo(repositorio, dono, "Maria Fictícia")
    instante = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)

    # Act
    paciente.archived_at = instante
    repositorio.save(paciente)

    # Assert
    assert repositorio.get(dono, paciente.id).archived_at == instante  # type: ignore[union-attr]


def test_deveria_manter_o_nome_original_e_a_sessao_utilizavel_ao_renomear_para_homonimo(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    dono = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, dono)
    repositorio = PatientRepository(sessao_da_aplicacao)
    _novo(repositorio, dono, "Ana Fictícia")
    bia = _novo(repositorio, dono, "Bia Fictícia")

    # Act
    with pytest.raises(DuplicatePatientError):
        repositorio.update(bia, name="Ana Fictícia", identification_number=None, birth_date=None)
    recarregada = repositorio.get(dono, bia.id)

    # Assert
    assert recarregada is not None
    assert recarregada.name == "Bia Fictícia"
