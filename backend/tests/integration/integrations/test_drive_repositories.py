import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.modules.integrations.models import DriveConnection, DriveFile
from app.modules.integrations.repositories.drive_connection_repository import (
    DriveConnectionRepository,
)
from app.modules.integrations.repositories.drive_file_repository import DriveFileRepository
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]


def _arquivo(dono: uuid.UUID, drive_id: str, nome: str = "Arquivo.pdf") -> DriveFile:
    return DriveFile(
        owner_id=dono, drive_file_id=drive_id, name=nome, modified_at=datetime.now(UTC)
    )


def _criar_paciente(sessao: Session, dono: uuid.UUID, nome: str) -> uuid.UUID:
    paciente = uuid.uuid4()
    sessao.execute(
        text("INSERT INTO patients (id, owner_id, name) VALUES (:id, :dono, :nome)"),
        {"id": paciente, "dono": dono, "nome": nome},
    )
    return paciente


@pytest.fixture
def dono(sessao_da_aplicacao: Session, criar_dono: CriarDono) -> uuid.UUID:
    novo = criar_dono()
    bind_current_user(sessao_da_aplicacao, novo)
    return novo


def test_deveria_buscar_a_conexao_so_do_dono_e_travar_a_linha_ao_buscar_para_alterar(
    sessao_da_aplicacao: Session, criar_dono: CriarDono, dono: uuid.UUID
) -> None:
    # Arrange
    repositorio = DriveConnectionRepository(sessao_da_aplicacao)
    conexao = repositorio.add(DriveConnection(owner_id=dono))
    consultas: list[str] = []
    motor = sessao_da_aplicacao.get_bind()
    capturar = lambda _c, _cur, statement, *_a: consultas.append(statement)  # noqa: E731
    event.listen(motor, "before_cursor_execute", capturar)

    # Act
    try:
        travada = repositorio.get_for_update(dono)
    finally:
        event.remove(motor, "before_cursor_execute", capturar)
    outro = criar_dono()
    bind_current_user(sessao_da_aplicacao, outro)

    # Assert
    assert travada is conexao
    assert any("FOR UPDATE" in c for c in consultas)
    assert repositorio.get(outro) is None


def test_deveria_apagar_a_conexao_do_dono(sessao_da_aplicacao: Session, dono: uuid.UUID) -> None:
    # Arrange
    repositorio = DriveConnectionRepository(sessao_da_aplicacao)
    conexao = repositorio.add(DriveConnection(owner_id=dono))

    # Act
    repositorio.delete(conexao)

    # Assert
    assert repositorio.get(dono) is None


def test_deveria_listar_arquivos_por_situacao_e_paciente_com_paginacao(
    sessao_da_aplicacao: Session, dono: uuid.UUID
) -> None:
    # Arrange
    repositorio = DriveFileRepository(sessao_da_aplicacao)
    paciente = _criar_paciente(sessao_da_aplicacao, dono, "Maria Exemplo")
    ligado = _arquivo(dono, "a", "A.pdf")
    ligado.patient_id = paciente
    repositorio.add(ligado)
    repositorio.add(_arquivo(dono, "b", "B.pdf"))
    repositorio.add(_arquivo(dono, "c", "C.pdf"))

    # Act
    todos = repositorio.list_by_owner(dono, identified=None, patient_id=None, limit=50, offset=0)
    identificados = repositorio.list_by_owner(
        dono, identified=True, patient_id=None, limit=50, offset=0
    )
    nao_identificados = repositorio.list_by_owner(
        dono, identified=False, patient_id=None, limit=50, offset=0
    )
    do_paciente = repositorio.list_by_owner(
        dono, identified=None, patient_id=paciente, limit=50, offset=0
    )
    pagina = repositorio.list_by_owner(dono, identified=None, patient_id=None, limit=1, offset=1)

    # Assert
    assert [f.name for f in todos] == ["A.pdf", "B.pdf", "C.pdf"]
    assert [f.name for f in identificados] == ["A.pdf"]
    assert [f.name for f in nao_identificados] == ["B.pdf", "C.pdf"]
    assert [f.name for f in do_paciente] == ["A.pdf"]
    assert [f.name for f in pagina] == ["B.pdf"]


def test_deveria_indexar_por_id_do_drive_remover_os_ausentes_e_apagar_tudo_do_dono(
    sessao_da_aplicacao: Session, criar_dono: CriarDono, dono: uuid.UUID
) -> None:
    # Arrange
    repositorio = DriveFileRepository(sessao_da_aplicacao)
    for drive_id in ("a", "b", "c"):
        repositorio.add(_arquivo(dono, drive_id))
    outro = criar_dono()
    bind_current_user(sessao_da_aplicacao, outro)
    repositorio.add(_arquivo(outro, "a"))
    bind_current_user(sessao_da_aplicacao, dono)

    # Act
    indexados = repositorio.by_drive_id(dono)
    removidos = repositorio.delete_missing(dono, keep={"a"})
    restantes = repositorio.by_drive_id(dono)
    repositorio.delete_all(dono)
    bind_current_user(sessao_da_aplicacao, outro)

    # Assert
    assert set(indexados) == {"a", "b", "c"}
    assert removidos == 2 and set(restantes) == {"a"}
    assert len(repositorio.by_drive_id(outro)) == 1  # a exclusão em massa não alcança o outro


def test_deveria_zerar_o_paciente_do_arquivo_quando_o_paciente_for_excluido(
    sessao_da_aplicacao: Session, dono: uuid.UUID
) -> None:
    # Arrange
    repositorio = DriveFileRepository(sessao_da_aplicacao)
    paciente = _criar_paciente(sessao_da_aplicacao, dono, "João Teste")
    arquivo = _arquivo(dono, "a")
    arquivo.patient_id = paciente
    repositorio.add(arquivo)

    # Act
    sessao_da_aplicacao.execute(text("DELETE FROM patients WHERE id = :id"), {"id": paciente})
    sessao_da_aplicacao.refresh(arquivo)

    # Assert
    assert arquivo.patient_id is None


def test_deveria_contar_identificados_e_nao_identificados_do_dono(
    sessao_da_aplicacao: Session, dono: uuid.UUID
) -> None:
    # Arrange
    repositorio = DriveFileRepository(sessao_da_aplicacao)
    paciente = _criar_paciente(sessao_da_aplicacao, dono, "Ana Fictícia")
    ligado = _arquivo(dono, "a")
    ligado.patient_id = paciente
    repositorio.add(ligado)
    repositorio.add(_arquivo(dono, "b"))

    # Act
    totais = repositorio.count_by_situation(dono)

    # Assert
    assert totais == (1, 1)
