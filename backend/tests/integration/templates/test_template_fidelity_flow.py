"""Fluxo de fidelidade: importar PDF com imagem, ajustar o logo, confirmar e emitir o laudo."""

import copy
import json
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy.orm import Session

from app.modules.reports.repositories.report_asset_repository import ReportAssetRepository
from app.modules.reports.services.report_content import load_content
from app.modules.templates.services import import_job
from app.modules.templates.services.import_job import make_import_handler
from app.shared.crypto import decrypt_bytes
from app.shared.jobs.models import Job
from tests.integration.reports.cenario import CHAVE, Cenario
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png
from tests.support.pdfs import gerar_pdf_com_imagens

ESTRUTURA_V2 = {
    "schema_version": 2,
    "page": {
        "header": [
            {
                "type": "row",
                "id": "linha",
                "cells": [
                    {
                        "blocks": [
                            {
                                "type": "image",
                                "id": "logo",
                                "role": "logo",
                                "width_mm": 30,
                                "height_mm": 15,
                            }
                        ]
                    },
                    {"blocks": [{"type": "text", "id": "clinica", "text": "{{clinica}}"}]},
                ],
            }
        ]
    },
    "blocks": [{"type": "text", "id": "t", "text": "{{avaliacao}}"}],
    "fields": [
        {"id": "avaliacao", "label": "Avaliação", "kind": "variable", "instruction": "Resumir"},
        {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Fictícia"},
    ],
}
LOGO = (40.0, 700.0, 120.0, 60.0)


def _ia_simulada(_: httpx.Request) -> httpx.Response:
    texto = json.dumps(ESTRUTURA_V2)
    return httpx.Response(200, json={"choices": [{"message": {"content": texto}}]})


@pytest.fixture
def cenario(
    sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: Callable[[], Any]
) -> Any:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono())


def _importar(cenario: Cenario) -> Any:
    """Cria o modelo a partir de um PDF fictício com logo e roda a importação com IA simulada."""
    cliente = httpx.Client(transport=httpx.MockTransport(_ia_simulada))
    cenario.credenciais.save("openai_compatible", "m", "chave-ficticia", "http://localhost:1/v1")
    modelo = cenario.modelos.create(
        "Avaliação fiel", gerar_pdf_com_imagens([LOGO]), declaration=True
    )
    tarefa = cenario.sessao.get(Job, modelo.import_job_id)
    assert tarefa is not None
    tarefa.attempts = 1
    make_import_handler(CHAVE, allow_fake=False, http_client=cliente)(cenario.sessao, tarefa)
    return modelo


def _ligar_logo_enviado(cenario: Cenario, modelo: Any) -> uuid.UUID:
    """Envia um logo próprio e o liga ao bloco de imagem do cabeçalho. Retorna o id."""
    enviado = cenario.imagens.upload(modelo.id, gerar_png(60, 30), "logo")
    estrutura = copy.deepcopy(modelo.content)
    estrutura["page"]["header"][0]["cells"][0]["blocks"][0]["asset_id"] = str(enviado.id)
    cenario.modelos.update(modelo.id, content=estrutura)
    return enviado.id


def test_deveria_ligar_o_logo_enviado_no_lugar_do_extraido_e_manter_a_estrutura_valida(
    cenario: Cenario,
) -> None:
    # Arrange
    modelo = _importar(cenario)
    extraido = modelo.content["page"]["header"][0]["cells"][0]["blocks"][0]["asset_id"]

    # Act
    enviado = _ligar_logo_enviado(cenario, modelo)

    # Assert
    assert extraido is not None and str(enviado) != extraido
    ligado = modelo.content["page"]["header"][0]["cells"][0]["blocks"][0]["asset_id"]
    assert ligado == str(enviado)


def test_deveria_manter_a_estrutura_e_a_copia_da_imagem_no_laudo_apos_excluir_o_modelo(
    cenario: Cenario,
) -> None:
    # Arrange
    modelo = _importar(cenario)
    enviado = _ligar_logo_enviado(cenario, modelo)
    cenario.modelos.confirm(modelo.id)
    laudo = cenario.criar(template_id=modelo.id)

    # Act
    cenario.modelos.delete(modelo.id)

    # Assert
    assert enviado in load_content(laudo, CHAVE).structure.asset_ids()
    copia = ReportAssetRepository(cenario.sessao).get(cenario.dono, laudo.id, enviado)
    assert copia is not None and (copia.width_px, copia.height_px) == (60, 30)
    assert decrypt_bytes(copia.content_encrypted, CHAVE).startswith(b"\x89PNG")


def test_deveria_usar_o_logo_enviado_quando_a_extracao_das_imagens_falha(
    cenario: Cenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    def quebrar(_: bytes) -> list[Any]:
        raise RuntimeError("falha")

    monkeypatch.setattr(import_job, "extract_images", quebrar)
    modelo = _importar(cenario)
    assert modelo.status == "review"
    enviado = _ligar_logo_enviado(cenario, modelo)
    cenario.modelos.confirm(modelo.id)

    # Act
    laudo = cenario.criar(template_id=modelo.id)

    # Assert
    copias = ReportAssetRepository(cenario.sessao).list_by_report(cenario.dono, laudo.id)
    assert [c.asset_id for c in copias] == [enviado]
