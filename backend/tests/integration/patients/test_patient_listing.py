import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.patients.repositories.patient_repository import PatientRepository
from app.modules.patients.services.patient_service import PatientService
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


def _servico_com(
    sessao: Session, criar_dono: Criar, pacientes: list[tuple[str, str | None]]
) -> tuple[PatientService, uuid.UUID]:
    dono = criar_dono(sessao)
    bind_current_user(sessao, dono)
    servico = PatientService(sessao, dono)
    for nome, numero in pacientes:
        servico.create(name=nome, identification_number=numero, birth_date=None)
    return servico, dono


def test_deveria_agrupar_o_paciente_pelo_nome_normalizado_e_em_minusculas(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    servico, _ = _servico_com(sessao_da_aplicacao, criar_dono, [("Maria Exemplo", None)])

    # Act
    agrupados = servico.active_by_name()

    # Assert
    assert [p.name for p in agrupados["maria exemplo"]] == ["Maria Exemplo"]


def test_deveria_agrupar_homonimos_ativos_na_mesma_lista_do_nome(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    servico, _ = _servico_com(
        sessao_da_aplicacao,
        criar_dono,
        [("Ana Fictícia", "0001"), ("Ana Fictícia", "0002")],
    )

    # Act
    agrupados = servico.active_by_name()

    # Assert
    numeros = sorted(str(p.identification_number) for p in agrupados["ana fictícia"])
    assert numeros == ["0001", "0002"]


def test_deveria_ignorar_paciente_arquivado_ao_agrupar_por_nome(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    servico, _ = _servico_com(
        sessao_da_aplicacao, criar_dono, [("Maria Exemplo", None), ("João Teste", None)]
    )
    arquivado = servico.active_by_name()["joão teste"][0]
    servico.archive(arquivado.id)

    # Act
    agrupados = servico.active_by_name()

    # Assert
    assert list(agrupados) == ["maria exemplo"]


def test_deveria_nao_achar_paciente_de_outro_profissional(
    sessao_da_aplicacao: Session, criar_dono: Criar
) -> None:
    # Arrange
    _servico_com(sessao_da_aplicacao, criar_dono, [("Maria Exemplo", None)])
    outro = criar_dono(sessao_da_aplicacao)
    bind_current_user(sessao_da_aplicacao, outro)

    # Act
    agrupados = PatientService(sessao_da_aplicacao, outro).active_by_name()

    # Assert
    assert dict(agrupados) == {}
