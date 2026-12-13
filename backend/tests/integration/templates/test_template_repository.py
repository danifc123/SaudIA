import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.modules.templates.models import Template
from app.modules.templates.repositories.template_repository import (
    DuplicateTemplateNameError,
    TemplateRepository,
)
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]


def _novo(dono: uuid.UUID, nome: str, status: str = "importing") -> Template:
    return Template(
        owner_id=dono,
        name=nome,
        status=status,
        page_count=1,
        declared_no_patient_data_at=datetime.now(UTC),
    )


@pytest.fixture
def repositorio(sessao_da_aplicacao: Session) -> TemplateRepository:
    return TemplateRepository(sessao_da_aplicacao)


def test_deveria_buscar_o_modelo_do_dono_e_devolver_none_para_o_de_outro(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    modelo = repositorio.add(_novo(a, "Avaliação"))

    # Act
    do_dono = repositorio.get(a, modelo.id)
    de_outro = repositorio.get(b, modelo.id)

    # Assert
    assert do_dono is not None and de_outro is None


def test_deveria_recusar_nome_repetido_do_mesmo_dono_sem_diferenciar_caixa(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    a = criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    repositorio.add(_novo(a, "Avaliação"))

    # Act e Assert
    with pytest.raises(DuplicateTemplateNameError):
        repositorio.add(_novo(a, "AVALIAÇÃO"))
    assert repositorio.add(_novo(a, "Evolução")) is not None  # a transação segue válida


def test_deveria_permitir_o_mesmo_nome_para_donos_diferentes(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    repositorio.add(_novo(a, "Avaliação"))
    bind_current_user(sessao_da_aplicacao, b)

    # Act
    segundo = repositorio.add(_novo(b, "Avaliação"))

    # Assert
    assert segundo.id is not None


def test_deveria_listar_so_os_do_dono_com_filtro_de_estado_e_paginacao(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    for nome, estado in (("A1", "review"), ("A2", "confirmed"), ("A3", "review")):
        repositorio.add(_novo(a, nome, estado))
    bind_current_user(sessao_da_aplicacao, b)
    repositorio.add(_novo(b, "B1", "review"))
    bind_current_user(sessao_da_aplicacao, a)

    # Act
    todos = repositorio.list_by_owner(a, status=None, limit=50, offset=0)
    em_revisao = repositorio.list_by_owner(a, status="review", limit=50, offset=0)
    pagina = repositorio.list_by_owner(a, status=None, limit=1, offset=1)

    # Assert
    assert [m.name for m in todos] == ["A1", "A2", "A3"]
    assert [m.name for m in em_revisao] == ["A1", "A3"]
    assert [m.name for m in pagina] == ["A2"]


def test_deveria_guardar_o_original_cifrado_e_remover_o_modelo_por_completo(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    a = criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    modelo = _novo(a, "Com original")
    modelo.original_encrypted = b"token-cifrado-ficticio"
    repositorio.add(modelo)

    # Act
    guardado: bytes = sessao_da_aplicacao.execute(
        text("SELECT original_encrypted FROM templates")
    ).scalar_one()
    repositorio.delete(modelo)

    # Assert
    restantes: int = sessao_da_aplicacao.execute(
        text("SELECT count(*) FROM templates")
    ).scalar_one()
    assert bytes(guardado) == b"token-cifrado-ficticio" and restantes == 0


def test_deveria_travar_a_linha_ao_buscar_para_alterar_o_estado(
    sessao_da_aplicacao: Session, repositorio: TemplateRepository, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    bind_current_user(sessao_da_aplicacao, dono)
    modelo = repositorio.add(_novo(dono, "Avaliação"))
    consultas: list[str] = []
    motor = sessao_da_aplicacao.get_bind()
    capturar = lambda _c, _cur, statement, *_a: consultas.append(statement)  # noqa: E731
    event.listen(motor, "before_cursor_execute", capturar)

    # Act
    try:
        encontrado = repositorio.get_for_update(dono, modelo.id)
    finally:
        event.remove(motor, "before_cursor_execute", capturar)

    # Assert
    assert encontrado is modelo
    assert any("FOR UPDATE" in c for c in consultas)
