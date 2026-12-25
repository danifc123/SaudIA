"""Importação com imagens: extração do PDF original, ligação aos blocos e falha isolada."""

import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.models import Template
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.services import import_job
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.import_job import make_import_handler
from app.modules.templates.services.template_service import TemplateService
from app.shared.jobs.models import Job
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png
from tests.support.pdfs import gerar_pdf, gerar_pdf_com_imagens

CHAVE = Fernet.generate_key().decode()
CriarDono = Callable[[], uuid.UUID]
Preparar = Callable[[bytes], tuple[Template, Job, Callable[..., Any], uuid.UUID]]
IMAGEM = {"type": "image", "role": "logo", "width_mm": 30, "height_mm": 15}
# Duas imagens no PDF: o logo no alto e outra abaixo.
POSICOES = [(40.0, 700.0, 120.0, 60.0), (40.0, 400.0, 120.0, 60.0)]


def _estrutura(blocos: list[dict[str, Any]], cabecalho: list[dict[str, Any]] | None = None) -> str:
    pagina = {"header": cabecalho} if cabecalho else {}
    return json.dumps(
        {
            "schema_version": 2,
            "page": pagina,
            "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}, *blocos],
            "fields": [
                {"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}
            ],
        }
    )


class Provedor:
    """Provedor de IA simulado que devolve `texto`."""

    def __init__(self) -> None:
        self.texto = _estrutura([])

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": self.texto}}]})


@pytest.fixture
def provedor() -> Provedor:
    return Provedor()


@pytest.fixture
def preparar(
    sessao_da_aplicacao: Session, criar_dono: CriarDono, relogio: RelogioFalso, provedor: Provedor
) -> Preparar:
    """Cria um modelo "importando" do PDF dado; devolve (modelo, tarefa, executor, dono)."""

    def montar(pdf: bytes) -> tuple[Template, Job, Callable[..., Any], uuid.UUID]:
        dono = criar_dono()
        bind_current_user(sessao_da_aplicacao, dono)
        cliente = httpx.Client(transport=httpx.MockTransport(provedor))
        credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE, http_client=cliente)
        credenciais.save("openai_compatible", "m", "chave-ficticia", "http://localhost:11434/v1")
        modelo = TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio).create(
            "Avaliação", pdf, declaration=True
        )
        tarefa = sessao_da_aplicacao.get(Job, modelo.import_job_id)
        assert tarefa is not None
        tarefa.attempts = 1
        executor = make_import_handler(CHAVE, allow_fake=False, http_client=cliente)
        return modelo, tarefa, executor, dono

    return montar


def _imagens(sessao: Session, dono: uuid.UUID, modelo: Template) -> list[Any]:
    return TemplateAssetRepository(sessao).list_by_template(dono, modelo.id)


# region Extração e ligação
def test_deveria_guardar_a_imagem_extraida_e_ligar_ao_bloco_de_imagem_sem_arquivo(
    sessao_da_aplicacao: Session, preparar: Preparar, provedor: Provedor
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES[:1]))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    guardadas = _imagens(sessao_da_aplicacao, dono, modelo)
    assert resultado == {"status": "review"}
    assert [(a.source, a.role) for a in guardadas] == [("extracted", "logo")]
    assert modelo.content is not None
    ligado = [b for b in modelo.content["blocks"] if b["type"] == "image"][0]
    assert ligado["asset_id"] == str(guardadas[0].id)
    bytes_guardados = TemplateAssetService(sessao_da_aplicacao, dono, CHAVE).download(
        modelo.id, guardadas[0].id
    )
    assert bytes_guardados.data.startswith(b"\x89PNG")
    assert b"\x89PNG" not in bytes(guardadas[0].content_encrypted)


def test_deveria_ligar_as_imagens_na_ordem_de_leitura_comecando_pelo_cabecalho(
    sessao_da_aplicacao: Session, preparar: Preparar, provedor: Provedor
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES))
    provedor.texto = _estrutura(
        [{**IMAGEM, "role": "image", "id": "corpo"}], cabecalho=[{**IMAGEM, "id": "cab"}]
    )

    # Act
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert modelo.content is not None
    cabecalho = modelo.content["page"]["header"][0]["asset_id"]
    corpo = [b for b in modelo.content["blocks"] if b["type"] == "image"][0]["asset_id"]
    assert cabecalho != corpo and {cabecalho, corpo} == {
        str(a.id) for a in _imagens(sessao_da_aplicacao, dono, modelo)
    }


def test_deveria_descartar_a_imagem_que_sobra_quando_nao_ha_bloco_para_ela(
    sessao_da_aplicacao: Session, preparar: Preparar, provedor: Provedor
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])

    # Act
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert len(_imagens(sessao_da_aplicacao, dono, modelo)) == 1


def test_deveria_deixar_sem_arquivo_o_bloco_de_imagem_que_sobra(
    sessao_da_aplicacao: Session, preparar: Preparar, provedor: Provedor
) -> None:
    # Arrange
    modelo, tarefa, executor, _ = preparar(gerar_pdf_com_imagens(POSICOES[:1]))
    provedor.texto = _estrutura([{**IMAGEM, "id": "a"}, {**IMAGEM, "id": "b"}])

    # Act
    executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert modelo.content is not None
    imagens = [b for b in modelo.content["blocks"] if b["type"] == "image"]
    assert [b.get("asset_id") is not None for b in imagens] == [True, False]


def test_deveria_importar_normalmente_um_pdf_sem_imagens(
    sessao_da_aplicacao: Session, preparar: Preparar, provedor: Provedor
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf(1))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "review"}
    assert _imagens(sessao_da_aplicacao, dono, modelo) == []


# endregion


# region Falha na extração
def test_deveria_concluir_a_importacao_quando_a_extracao_das_imagens_falha(
    sessao_da_aplicacao: Session,
    preparar: Preparar,
    provedor: Provedor,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES[:1]))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])

    def quebrar(_: bytes) -> list[Any]:
        raise RuntimeError("conteudo-sigiloso-do-pdf")

    monkeypatch.setattr(import_job, "extract_images", quebrar)
    caplog.set_level(logging.DEBUG)

    # Act
    resultado = executor(sessao_da_aplicacao, tarefa)

    # Assert
    assert resultado == {"status": "review"} and modelo.status == "review"
    assert _imagens(sessao_da_aplicacao, dono, modelo) == []
    assert "image_extraction_failed" in caplog.text
    assert "conteudo-sigiloso-do-pdf" not in caplog.text
    assert "Traceback" not in caplog.text


# endregion


# region Reimportação
def test_deveria_substituir_a_imagem_extraida_e_manter_a_enviada_ao_reimportar(
    sessao_da_aplicacao: Session,
    preparar: Preparar,
    provedor: Provedor,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES[:1]))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])
    executor(sessao_da_aplicacao, tarefa)
    enviada = TemplateAssetService(sessao_da_aplicacao, dono, CHAVE).upload(
        modelo.id, gerar_png(), "logo"
    )
    extraida_antes = {a.id for a in _imagens(sessao_da_aplicacao, dono, modelo)} - {enviada.id}
    credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE)
    servico = TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio)

    # Act
    novo = servico.reimport(modelo.id)
    tarefa2 = sessao_da_aplicacao.get(Job, novo.import_job_id)
    assert tarefa2 is not None
    tarefa2.attempts = 1
    executor(sessao_da_aplicacao, tarefa2)

    # Assert
    depois = {a.id for a in _imagens(sessao_da_aplicacao, dono, modelo)}
    assert enviada.id in depois
    assert extraida_antes.isdisjoint(depois) and len(depois) == 2


# endregion


def test_deveria_limpar_da_estrutura_a_referencia_da_imagem_extraida_ao_reimportar(
    sessao_da_aplicacao: Session,
    preparar: Preparar,
    provedor: Provedor,
    relogio: RelogioFalso,
) -> None:
    # Arrange
    modelo, tarefa, executor, dono = preparar(gerar_pdf_com_imagens(POSICOES[:1]))
    provedor.texto = _estrutura([{**IMAGEM, "id": "logo"}])
    executor(sessao_da_aplicacao, tarefa)
    credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE)
    servico = TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio)

    # Act
    servico.reimport(modelo.id)

    # Assert
    assert modelo.content is not None
    imagens = [b for b in modelo.content["blocks"] if b["type"] == "image"]
    assert [b.get("asset_id") for b in imagens] == [None]
    assert _imagens(sessao_da_aplicacao, dono, modelo) == []
