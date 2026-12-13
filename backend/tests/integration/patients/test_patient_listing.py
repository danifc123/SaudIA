import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.patients.repositories.patient_repository import PatientRepository
from app.shared.rls import bind_current_user

Criar = Callable[[Session], uuid.UUID]


def _preparar(
    sessao: Session, criar_dono: Criar, nomes: list[str]
) -> tuple[PatientRepository, uuid.UUID]:
    dono = criar_dono(sessao)
    bind_current_user(sessao, dono)
    repositorio = PatientRepository(sessao)
    for nome in nomes:
        repositorio.add(dono, name=nome, identification_number=None, birth_date=None)
    return repositorio, dono


def test_deveria_listar_ordenado_por_nome_com_busca_sem_diferenciar_caixa_e_escapando_curingas(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    repositorio, dono = _preparar(
        sessao_da_aplicacao,
        criar_dono,
        ["Carla Fictícia", "Ana Fictícia", "Bruno 100%_", "Bruna X"],
    )

    # Act
    todos = repositorio.list(dono, query=None, include_archived=False, limit=50, offset=0)
    por_trecho = repositorio.list(dono, query="CARL", include_archived=False, limit=50, offset=0)
    com_curinga = repositorio.list(dono, query="%", include_archived=False, limit=50, offset=0)
    com_sublinhado = repositorio.list(dono, query="_", include_archived=False, limit=50, offset=0)

    # Assert
    assert [p.name for p in todos] == ["Ana Fictícia", "Bruna X", "Bruno 100%_", "Carla Fictícia"]
    assert [p.name for p in por_trecho] == ["Carla Fictícia"]
    assert [p.name for p in com_curinga] == ["Bruno 100%_"]
    assert [p.name for p in com_sublinhado] == ["Bruno 100%_"]


def test_deveria_ocultar_arquivados_por_padrao_e_incluir_quando_pedido(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    repositorio, dono = _preparar(sessao_da_aplicacao, criar_dono, ["Ana Fictícia", "Bia Fictícia"])
    bia = repositorio.list(dono, query="Bia", include_archived=False, limit=50, offset=0)[0]
    bia.archived_at = datetime(2026, 12, 13, tzinfo=UTC)
    repositorio.save(bia)

    # Act
    ativos = repositorio.list(dono, query=None, include_archived=False, limit=50, offset=0)
    com_arquivados = repositorio.list(dono, query=None, include_archived=True, limit=50, offset=0)

    # Assert
    assert [p.name for p in ativos] == ["Ana Fictícia"]
    assert [p.name for p in com_arquivados] == ["Ana Fictícia", "Bia Fictícia"]


def test_deveria_respeitar_limite_e_deslocamento(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    nomes = [f"Paciente {letra}" for letra in "ABCDE"]
    repositorio, dono = _preparar(sessao_da_aplicacao, criar_dono, nomes)

    # Act
    pagina = repositorio.list(dono, query=None, include_archived=False, limit=2, offset=2)

    # Assert
    assert [p.name for p in pagina] == ["Paciente C", "Paciente D"]
