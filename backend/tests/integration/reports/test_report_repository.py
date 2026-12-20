import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.modules.reports.models import Report
from app.modules.reports.repositories.report_repository import ReportRepository
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
CriarPaciente = Callable[[uuid.UUID], uuid.UUID]


@pytest.fixture
def repositorio(sessao_da_aplicacao: Session) -> ReportRepository:
    return ReportRepository(sessao_da_aplicacao)


@pytest.fixture
def criar_paciente(sessao_da_aplicacao: Session) -> CriarPaciente:
    """Fábrica de pacientes fictícios do dono já ligado à sessão."""

    def criar(dono: uuid.UUID) -> uuid.UUID:
        bind_current_user(sessao_da_aplicacao, dono)
        paciente = uuid.uuid4()
        sessao_da_aplicacao.execute(
            text("INSERT INTO patients (id, owner_id, name) VALUES (:id, :dono, :nome)"),
            {"id": paciente, "dono": dono, "nome": f"Paciente {paciente.hex[:8]}"},
        )
        return paciente

    return criar


def _laudo(dono: uuid.UUID, paciente: uuid.UUID, status: str = "draft") -> Report:
    return Report(owner_id=dono, patient_id=paciente, status=status, content_encrypted="cifrado")


def test_deveria_buscar_o_laudo_do_dono_e_devolver_none_para_o_de_outro(
    repositorio: ReportRepository, criar_dono: CriarDono, criar_paciente: CriarPaciente
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    laudo = repositorio.add(_laudo(a, criar_paciente(a)))

    # Act
    do_dono = repositorio.get(a, laudo.id)
    de_outro = repositorio.get(b, laudo.id)

    # Assert
    assert do_dono is not None and de_outro is None


def test_deveria_listar_so_laudos_do_dono_com_filtros_de_estado_e_de_paciente(
    sessao_da_aplicacao: Session,
    repositorio: ReportRepository,
    criar_dono: CriarDono,
    criar_paciente: CriarPaciente,
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    paciente_1, paciente_2 = criar_paciente(a), criar_paciente(a)
    rascunho = repositorio.add(_laudo(a, paciente_1))
    aprovado = repositorio.add(_laudo(a, paciente_2, "approved"))
    repositorio.add(_laudo(b, criar_paciente(b)))
    bind_current_user(sessao_da_aplicacao, a)

    # Act
    todos = repositorio.list_by_owner(a, status=None, patient_id=None, limit=10, offset=0)
    aprovados = repositorio.list_by_owner(a, status="approved", patient_id=None, limit=10, offset=0)
    do_paciente = repositorio.list_by_owner(
        a, status=None, patient_id=paciente_1, limit=10, offset=0
    )

    # Assert
    assert {laudo.id for laudo in todos} == {rascunho.id, aprovado.id}
    assert [laudo.id for laudo in aprovados] == [aprovado.id]
    assert [laudo.id for laudo in do_paciente] == [rascunho.id]


def test_deveria_nao_carregar_o_conteudo_cifrado_ao_listar(
    sessao_da_aplicacao: Session,
    repositorio: ReportRepository,
    criar_dono: CriarDono,
    criar_paciente: CriarPaciente,
) -> None:
    # Arrange
    a = criar_dono()
    repositorio.add(_laudo(a, criar_paciente(a)))
    sessao_da_aplicacao.expire_all()
    consultas: list[str] = []
    event.listen(
        sessao_da_aplicacao.get_bind(),
        "before_cursor_execute",
        lambda _c, _cur, statement, *_: consultas.append(statement),
    )

    # Act
    repositorio.list_by_owner(a, status=None, patient_id=None, limit=10, offset=0)

    # Assert
    assert consultas and all("content_encrypted" not in c for c in consultas)


def test_deveria_travar_a_linha_ao_buscar_para_atualizar(
    sessao_da_aplicacao: Session,
    repositorio: ReportRepository,
    criar_dono: CriarDono,
    criar_paciente: CriarPaciente,
) -> None:
    # Arrange
    a = criar_dono()
    laudo = repositorio.add(_laudo(a, criar_paciente(a)))
    consultas: list[str] = []
    event.listen(
        sessao_da_aplicacao.get_bind(),
        "before_cursor_execute",
        lambda _c, _cur, statement, *_: consultas.append(statement),
    )

    # Act
    travado = repositorio.get_for_update(a, laudo.id)

    # Assert
    assert travado is not None and any("FOR UPDATE" in c for c in consultas)


def test_deveria_excluir_os_laudos_quando_o_paciente_e_excluido(
    sessao_da_aplicacao: Session,
    repositorio: ReportRepository,
    criar_dono: CriarDono,
    criar_paciente: CriarPaciente,
) -> None:
    # Arrange
    a = criar_dono()
    paciente = criar_paciente(a)
    repositorio.add(_laudo(a, paciente))

    # Act
    sessao_da_aplicacao.execute(text("DELETE FROM patients WHERE id = :id"), {"id": paciente})

    # Assert
    total: int = sessao_da_aplicacao.execute(text("SELECT count(*) FROM reports")).scalar_one()
    assert total == 0


def test_deveria_manter_o_laudo_sem_modelo_quando_o_modelo_e_excluido(
    sessao_da_aplicacao: Session,
    repositorio: ReportRepository,
    criar_dono: CriarDono,
    criar_paciente: CriarPaciente,
) -> None:
    # Arrange
    a = criar_dono()
    modelo = uuid.uuid4()
    bind_current_user(sessao_da_aplicacao, a)
    sessao_da_aplicacao.execute(
        text(
            "INSERT INTO templates (id, owner_id, name, status, page_count,"
            " declared_no_patient_data_at) VALUES (:id, :dono, 'Modelo', 'confirmed', 1, now())"
        ),
        {"id": modelo, "dono": a},
    )
    laudo = _laudo(a, criar_paciente(a))
    laudo.template_id = modelo
    repositorio.add(laudo)

    # Act
    sessao_da_aplicacao.execute(text("DELETE FROM templates WHERE id = :id"), {"id": modelo})

    # Assert
    restante = sessao_da_aplicacao.execute(text("SELECT template_id FROM reports")).one()
    assert restante.template_id is None
