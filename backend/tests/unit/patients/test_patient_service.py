import uuid
from datetime import UTC, date, datetime
from unittest.mock import MagicMock

import pytest

from app.modules.patients.models import Patient
from app.modules.patients.services.patient_service import (
    InvalidPatientError,
    PatientNotArchivedError,
    PatientNotFoundError,
    PatientService,
)

DONO = uuid.uuid4()
AGORA = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def _paciente(**campos: object) -> Patient:
    base: dict[str, object] = {
        "id": uuid.uuid4(),
        "owner_id": DONO,
        "name": "Maria Fictícia",
        "identification_number": None,
        "birth_date": None,
        "archived_at": None,
    }
    return Patient(**(base | campos))


def _aplicar_alteracoes(paciente: Patient, **dados: object) -> None:
    """Imita o repositório real: grava os campos recebidos no paciente."""
    for campo, valor in dados.items():
        setattr(paciente, campo, valor)


def _servico(paciente: Patient | None = None) -> tuple[PatientService, MagicMock, MagicMock]:
    repositorio = MagicMock()
    repositorio.get.return_value = paciente
    repositorio.add.side_effect = lambda owner, **dados: Patient(owner_id=owner, **dados)
    repositorio.update.side_effect = _aplicar_alteracoes
    sessao = MagicMock()
    servico = PatientService(sessao, DONO, now=lambda: AGORA, repository=repositorio)
    return servico, repositorio, sessao


def test_deveria_normalizar_o_nome_removendo_espacos_das_pontas_e_repetidos() -> None:
    # Arrange
    servico, repositorio, _ = _servico()

    # Act
    servico.create("  Maria   Fictícia ", None, None)

    # Assert
    assert repositorio.add.call_args.kwargs["name"] == "Maria Fictícia"


@pytest.mark.parametrize("nome", ["", "   ", "\t\n"])
def test_deveria_recusar_nome_em_branco(nome: str) -> None:
    # Arrange
    servico, repositorio, _ = _servico()

    # Act / Assert
    with pytest.raises(InvalidPatientError):
        servico.create(nome, None, None)
    repositorio.add.assert_not_called()


def test_deveria_guardar_numero_de_identificacao_em_branco_como_ausente() -> None:
    # Arrange
    servico, repositorio, _ = _servico()

    # Act
    servico.create("Maria Fictícia", "   ", None)

    # Assert
    assert repositorio.add.call_args.kwargs["identification_number"] is None


def test_deveria_recusar_data_de_nascimento_futura_e_aceitar_a_de_hoje() -> None:
    # Arrange
    servico, repositorio, _ = _servico()

    # Act
    servico.create("Maria Fictícia", None, date(2026, 12, 13))
    with pytest.raises(InvalidPatientError):
        servico.create("Ana Fictícia", None, date(2026, 12, 14))

    # Assert
    assert repositorio.add.call_count == 1


def test_deveria_confirmar_a_transacao_ao_criar() -> None:
    # Arrange
    servico, _, sessao = _servico()

    # Act
    servico.create("Maria Fictícia", None, None)

    # Assert
    sessao.commit.assert_called_once()


def test_deveria_retornar_nao_encontrado_para_paciente_de_outro_dono() -> None:
    # Arrange (o repositório filtra por dono e devolve None para registro alheio)
    servico, repositorio, _ = _servico(paciente=None)
    alvo = uuid.uuid4()

    # Act / Assert
    with pytest.raises(PatientNotFoundError):
        servico.get(alvo)
    repositorio.get.assert_called_once_with(DONO, alvo)


def test_deveria_alterar_somente_os_campos_informados() -> None:
    # Arrange
    paciente = _paciente(identification_number="0123", birth_date=date(2015, 1, 1))
    servico, _, _ = _servico(paciente)

    # Act
    atualizado = servico.update(paciente.id, {"name": "  Maria  Souza Fictícia"})

    # Assert
    assert atualizado.name == "Maria Souza Fictícia"
    assert atualizado.identification_number == "0123"
    assert atualizado.birth_date == date(2015, 1, 1)


def test_deveria_limpar_o_numero_quando_a_edicao_enviar_nulo() -> None:
    # Arrange
    paciente = _paciente(identification_number="0123")
    servico, _, _ = _servico(paciente)

    # Act
    atualizado = servico.update(paciente.id, {"identification_number": None})

    # Assert
    assert atualizado.identification_number is None


def test_deveria_recusar_edicao_com_nome_em_branco_sem_alterar_o_paciente() -> None:
    # Arrange
    paciente = _paciente()
    servico, repositorio, _ = _servico(paciente)

    # Act / Assert
    with pytest.raises(InvalidPatientError):
        servico.update(paciente.id, {"name": "  "})
    assert paciente.name == "Maria Fictícia"
    repositorio.update.assert_not_called()


def test_deveria_arquivar_e_desarquivar_com_o_relogio_injetado() -> None:
    # Arrange
    paciente = _paciente()
    servico, _, _ = _servico(paciente)

    # Act
    arquivado = servico.archive(paciente.id)
    data = arquivado.archived_at
    desarquivado = servico.unarchive(paciente.id)

    # Assert
    assert data == AGORA
    assert desarquivado.archived_at is None


def test_deveria_recusar_exclusao_de_paciente_ativo() -> None:
    # Arrange
    paciente = _paciente()
    servico, repositorio, _ = _servico(paciente)

    # Act / Assert
    with pytest.raises(PatientNotArchivedError):
        servico.delete(paciente.id)
    repositorio.delete.assert_not_called()


def test_deveria_excluir_definitivamente_paciente_arquivado() -> None:
    # Arrange
    paciente = _paciente(archived_at=AGORA)
    servico, repositorio, sessao = _servico(paciente)

    # Act
    servico.delete(paciente.id)

    # Assert
    repositorio.delete.assert_called_once_with(paciente)
    sessao.commit.assert_called_once()
