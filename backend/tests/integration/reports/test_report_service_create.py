import json
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.patients.services.patient_service import PatientNotFoundError
from app.modules.reports.services.report_service import (
    CredentialMissingError,
    FilesNotConfirmedError,
    InvalidFilesError,
)
from app.modules.templates.services.template_service import (
    InvalidStateError,
    TemplateNotFoundError,
)
from app.shared.crypto import decrypt
from tests.integration.reports.cenario import CHAVE, NOME_ARQUIVO, Cenario
from tests.support.clock import RelogioFalso

CriarDono = Callable[[], uuid.UUID]


@pytest.fixture
def cenario(sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono) -> Cenario:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()


def test_deveria_criar_o_laudo_gerando_cifrado_e_enfileirar_so_o_identificador(
    cenario: Cenario,
) -> None:
    # Arrange / Act
    laudo = cenario.criar()

    # Assert
    job = cenario.sessao.execute(
        text("SELECT type, payload, max_attempts FROM jobs WHERE type = 'report.generate'")
    ).one()
    bruto: str = cenario.sessao.execute(
        text("SELECT content_encrypted FROM reports WHERE id = :id"), {"id": laudo.id}
    ).scalar_one()
    conteudo = json.loads(decrypt(bruto, CHAVE))
    assert laudo.status == "generating" and laudo.generate_job_id is not None
    assert (job.payload, job.max_attempts) == ({"report_id": str(laudo.id)}, 3)
    assert [f["used"] for f in conteudo["files"]] == [None, None]
    assert conteudo["structure"]["fields"][0]["id"] == "avaliacao"


def test_deveria_gravar_o_conteudo_so_cifrado_sem_nome_de_arquivo_nem_texto_do_modelo(
    cenario: Cenario,
) -> None:
    # Arrange / Act
    laudo = cenario.criar()

    # Assert
    bruto: str = cenario.sessao.execute(
        text("SELECT content_encrypted FROM reports WHERE id = :id"), {"id": laudo.id}
    ).scalar_one()
    for claro in (NOME_ARQUIVO, "Clínica Fictícia", "avaliacao", "Maria"):
        assert claro not in bruto


@pytest.mark.parametrize("arquivos", [[], "onze"])
def test_deveria_recusar_lista_de_arquivos_vazia_ou_com_mais_de_dez(
    cenario: Cenario, arquivos: Any
) -> None:
    # Arrange
    lista = [uuid.uuid4() for _ in range(11)] if arquivos == "onze" else arquivos

    # Act e Assert
    with pytest.raises(FilesNotConfirmedError):
        cenario.criar(file_ids=lista)
    assert cenario.sessao.execute(text("SELECT count(*) FROM reports")).scalar_one() == 0


def test_deveria_recusar_quando_os_arquivos_nao_foram_confirmados(cenario: Cenario) -> None:
    # Act e Assert
    with pytest.raises(FilesNotConfirmedError):
        cenario.criar(files_confirmed=False)


@pytest.mark.parametrize("estado", ["importing", "review", "failed"])
def test_deveria_recusar_modelo_que_nao_esta_confirmado(cenario: Cenario, estado: str) -> None:
    # Arrange
    cenario.modelo.status = estado
    cenario.sessao.flush()

    # Act e Assert
    with pytest.raises(InvalidStateError):
        cenario.criar()
    assert cenario.sessao.execute(text("SELECT count(*) FROM reports")).scalar_one() == 0


def test_deveria_tratar_modelo_e_paciente_inexistentes_como_nao_encontrados(
    cenario: Cenario,
) -> None:
    # Act e Assert
    with pytest.raises(TemplateNotFoundError):
        cenario.criar(template_id=uuid.uuid4())
    with pytest.raises(PatientNotFoundError):
        cenario.criar(patient_id=uuid.uuid4())


def test_deveria_recusar_arquivo_de_outro_paciente_ou_inexistente(cenario: Cenario) -> None:
    # Arrange
    outro = cenario.pacientes.create("Outra Pessoa", None, None)

    # Act e Assert
    with pytest.raises(InvalidFilesError):
        cenario.criar(patient_id=outro.id)
    with pytest.raises(InvalidFilesError):
        cenario.criar(file_ids=[*cenario.ids, uuid.uuid4()])


def test_deveria_recusar_sem_credencial_de_ia_sem_criar_nem_enfileirar(
    sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono
) -> None:
    # Arrange
    cenario = Cenario(sessao_da_aplicacao, relogio, criar_dono())

    # Act e Assert
    with pytest.raises(CredentialMissingError):
        cenario.criar()
    reports: int = sessao_da_aplicacao.execute(text("SELECT count(*) FROM reports")).scalar_one()
    jobs: int = sessao_da_aplicacao.execute(
        text("SELECT count(*) FROM jobs WHERE type = 'report.generate'")
    ).scalar_one()
    assert (reports, jobs) == (0, 0)
