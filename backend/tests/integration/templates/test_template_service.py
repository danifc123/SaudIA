import uuid
from collections.abc import Callable
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.models import Template
from app.modules.templates.repositories.template_repository import DuplicateTemplateNameError
from app.modules.templates.services.pdf import InvalidPdfError
from app.modules.templates.services.template_service import (
    CredentialMissingError,
    DeclarationRequiredError,
    InvalidStateError,
    InvalidTemplateError,
    OriginalNotFoundError,
    TemplateNotFoundError,
    TemplateService,
)
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso
from tests.support.pdfs import gerar_pdf

CHAVE = Fernet.generate_key().decode()
CriarDono = Callable[[], uuid.UUID]
Fabrica = Callable[..., TemplateService]


def _estrutura() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "blocks": [{"type": "text", "id": "parecer", "text": "{{avaliacao}}"}],
        "fields": [
            {"id": "avaliacao", "label": "Avaliação", "kind": "variable", "instruction": "Resumir"}
        ],
    }


@pytest.fixture
def fabrica(sessao_da_aplicacao: Session, relogio: RelogioFalso) -> Fabrica:
    """Monta o service de um dono; `com_credencial` cadastra a credencial de IA do dono."""

    def montar(dono: uuid.UUID, *, com_credencial: bool = True) -> TemplateService:
        bind_current_user(sessao_da_aplicacao, dono)
        credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE, allow_fake=True)
        if com_credencial and not credenciais.exists():
            credenciais.save("fake", "m", "chave-ficticia", None)
        return TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio)

    return montar


@pytest.fixture
def em_revisao(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> Callable[[], tuple[TemplateService, Template]]:
    """Modelo já extraído (estado em revisão), pronto para editar e confirmar."""

    def preparar() -> tuple[TemplateService, Template]:
        servico = fabrica(criar_dono())
        modelo = servico.create("Avaliação", gerar_pdf(), declaration=True)
        modelo.content = _estrutura()
        modelo.status = "review"
        sessao_da_aplicacao.flush()
        return servico, modelo

    return preparar


def test_deveria_criar_o_modelo_importando_e_enfileirar_so_o_identificador(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    servico = fabrica(criar_dono())

    # Act
    modelo = servico.create("  Avaliação   inicial ", gerar_pdf(2), declaration=True)

    # Assert
    job = sessao_da_aplicacao.execute(text("SELECT type, payload FROM jobs")).one()
    assert (modelo.name, modelo.status, modelo.page_count) == ("Avaliação inicial", "importing", 2)
    assert modelo.declared_no_patient_data_at is not None
    assert (job.type, job.payload) == ("template.import", {"template_id": str(modelo.id)})
    assert modelo.import_job_id is not None


def test_deveria_guardar_o_original_cifrado_e_devolver_o_mesmo_pdf_ao_dono(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    servico = fabrica(criar_dono())
    pdf = gerar_pdf()

    # Act
    modelo = servico.create("Avaliação", pdf, declaration=True)

    # Assert
    guardado: bytes = bytes(
        sessao_da_aplicacao.execute(text("SELECT original_encrypted FROM templates")).scalar_one()
    )
    assert guardado != pdf and b"%PDF" not in guardado
    assert servico.original(modelo.id) == pdf


def test_deveria_recusar_sem_declaracao_sem_gravar_nem_enfileirar(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    servico = fabrica(criar_dono())

    # Act
    with pytest.raises(DeclarationRequiredError):
        servico.create("Avaliação", gerar_pdf(), declaration=False)

    # Assert
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 0


def test_deveria_recusar_quando_o_profissional_nao_tem_credencial_de_ia(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    servico = fabrica(criar_dono(), com_credencial=False)

    # Act e Assert
    with pytest.raises(CredentialMissingError):
        servico.create("Avaliação", gerar_pdf(), declaration=True)
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0


def test_deveria_recusar_arquivo_que_nao_e_pdf(fabrica: Fabrica, criar_dono: CriarDono) -> None:
    # Arrange
    servico = fabrica(criar_dono())

    # Act e Assert
    with pytest.raises(InvalidPdfError):
        servico.create("Outro", b"nao e pdf", declaration=True)


def test_deveria_recusar_nome_em_branco(fabrica: Fabrica, criar_dono: CriarDono) -> None:
    # Arrange
    servico = fabrica(criar_dono())

    # Act e Assert
    with pytest.raises(InvalidTemplateError):
        servico.create("   ", gerar_pdf(), declaration=True)


def test_deveria_recusar_nome_repetido_sem_diferenciar_maiusculas(
    fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    servico = fabrica(criar_dono())
    servico.create("Avaliação", gerar_pdf(), declaration=True)

    # Act e Assert
    with pytest.raises(DuplicateTemplateNameError):
        servico.create("AVALIAÇÃO", gerar_pdf(), declaration=True)


def test_deveria_voltar_o_modelo_confirmado_para_revisao_ao_alternar_campo_para_fixo(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    servico.confirm(modelo.id)
    nova = _estrutura()
    nova["fields"][0].update({"kind": "fixed", "value": "Texto fixo"})

    # Act
    editado = servico.update(modelo.id, content=nova)

    # Assert
    assert editado.status == "review" and editado.confirmed_at is None
    assert editado.content is not None and editado.content["fields"][0]["kind"] == "fixed"


def test_deveria_manter_o_modelo_como_estava_quando_a_edicao_for_invalida(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    invalida = _estrutura()
    invalida["blocks"][0]["text"] = "{{campo_fantasma}}"

    # Act
    with pytest.raises(InvalidTemplateError):
        servico.update(modelo.id, content=invalida)

    # Assert
    assert servico.get(modelo.id).content == _estrutura()


@pytest.mark.parametrize("estado", ["importing", "failed"])
def test_deveria_recusar_edicao_e_confirmacao_quando_o_modelo_nao_esta_em_revisao(
    sessao_da_aplicacao: Session,
    em_revisao: Callable[[], tuple[TemplateService, Template]],
    estado: str,
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    modelo.status = estado
    sessao_da_aplicacao.flush()

    # Act e Assert
    with pytest.raises(InvalidStateError):
        servico.update(modelo.id, content=_estrutura())
    with pytest.raises(InvalidStateError):
        servico.confirm(modelo.id)


def test_deveria_confirmar_modelo_em_revisao_registrando_a_data(
    em_revisao: Callable[[], tuple[TemplateService, Template]], relogio: RelogioFalso
) -> None:
    # Arrange
    servico, modelo = em_revisao()

    # Act
    confirmado = servico.confirm(modelo.id)

    # Assert
    assert confirmado.status == "confirmed" and confirmado.confirmed_at == relogio()


def test_deveria_reimportar_com_o_original_voltando_a_importando_e_enfileirando_nova_tarefa(
    sessao_da_aplicacao: Session, em_revisao: Callable[[], tuple[TemplateService, Template]]
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    job_anterior = modelo.import_job_id

    # Act
    reimportado = servico.reimport(modelo.id)

    # Assert
    jobs: int = sessao_da_aplicacao.execute(text("SELECT count(*) FROM jobs")).scalar_one()
    assert reimportado.status == "importing" and reimportado.import_job_id != job_anterior
    assert jobs == 2


def test_deveria_recusar_reimportacao_quando_o_original_foi_apagado(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    servico.delete_original(modelo.id)

    # Act e Assert
    with pytest.raises(OriginalNotFoundError):
        servico.reimport(modelo.id)
    with pytest.raises(OriginalNotFoundError):
        servico.original(modelo.id)
    assert servico.get(modelo.id).content == _estrutura()  # o modelo continua


def test_deveria_excluir_o_modelo_sem_deixar_nada_no_banco(
    sessao_da_aplicacao: Session, em_revisao: Callable[[], tuple[TemplateService, Template]]
) -> None:
    # Arrange
    servico, modelo = em_revisao()

    # Act
    servico.delete(modelo.id)

    # Assert
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM templates")).scalar_one() == 0
    with pytest.raises(TemplateNotFoundError):
        servico.get(modelo.id)


def test_deveria_tratar_modelo_de_outro_profissional_como_inexistente_em_todas_as_operacoes(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
    fabrica: Fabrica,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    _, modelo = em_revisao()
    de_outro = fabrica(criar_dono())

    # Act e Assert
    operacoes: list[Callable[[], object]] = [
        lambda: de_outro.get(modelo.id),
        lambda: de_outro.update(modelo.id, name="x"),
        lambda: de_outro.confirm(modelo.id),
        lambda: de_outro.reimport(modelo.id),
        lambda: de_outro.original(modelo.id),
        lambda: de_outro.delete_original(modelo.id),
        lambda: de_outro.delete(modelo.id),
    ]
    for operacao in operacoes:
        with pytest.raises(TemplateNotFoundError):
            operacao()
    assert de_outro.list_templates(status=None, limit=50, offset=0) == []


def test_deveria_devolver_nome_e_estrutura_validada_do_modelo_confirmado(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    servico.confirm(modelo.id)

    # Act
    confirmado = servico.confirmed_structure(modelo.id)

    # Assert
    assert confirmado.name == "Avaliação"
    assert [campo.id for campo in confirmado.structure.fields] == ["avaliacao"]


@pytest.mark.parametrize("estado", ["importing", "review", "failed"])
def test_deveria_recusar_estrutura_de_modelo_que_nao_esta_confirmado(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
    sessao_da_aplicacao: Session,
    estado: str,
) -> None:
    # Arrange
    servico, modelo = em_revisao()
    modelo.status = estado
    sessao_da_aplicacao.flush()

    # Act / Assert
    with pytest.raises(InvalidStateError):
        servico.confirmed_structure(modelo.id)


def test_deveria_tratar_modelo_inexistente_ou_de_outro_dono_como_nao_encontrado(
    em_revisao: Callable[[], tuple[TemplateService, Template]],
    fabrica: Fabrica,
    criar_dono: CriarDono,
) -> None:
    # Arrange
    dono, modelo = em_revisao()
    dono.confirm(modelo.id)
    de_outro = fabrica(criar_dono())

    # Act / Assert
    with pytest.raises(TemplateNotFoundError):
        de_outro.confirmed_structure(modelo.id)
    with pytest.raises(TemplateNotFoundError):
        dono.confirmed_structure(uuid.uuid4())
