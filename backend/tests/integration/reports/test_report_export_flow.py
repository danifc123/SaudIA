"""Fluxo completo até a exportação: importar modelo com logo, gerar, aprovar e exportar."""

import copy
import io
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from docx import Document
from sqlalchemy.orm import Session

from app.modules.reports.services.export_service import ReportExportService
from app.modules.templates.services.import_job import make_import_handler
from app.shared.jobs.models import Job
from tests.integration.reports.cenario import CHAVE, Cenario
from tests.integration.reports.geracao import Geracao, Google, Provedor
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png
from tests.support.leitura_pdf import ler_pdf
from tests.support.pdfs import gerar_pdf_com_imagens, gerar_pdf_com_texto

ESTRUTURA_V2 = {
    "schema_version": 2,
    "page": {
        "header": [
            {
                "type": "row",
                "id": "linha",
                "cells": [
                    {
                        "weight": 1,
                        "blocks": [
                            {
                                "type": "image",
                                "id": "logo",
                                "role": "logo",
                                "width_mm": 30,
                                "height_mm": 15,
                            }
                        ],
                    },
                    {
                        "weight": 3,
                        "blocks": [{"type": "text", "id": "clinica", "text": "{{clinica}}"}],
                    },
                ],
            }
        ],
        "footer": [
            {"type": "text", "id": "rodape", "text": "Página {{pagina}} de {{total_paginas}}"}
        ],
    },
    "blocks": [
        {"type": "heading", "id": "titulo", "text": "Laudo Terapêutico", "level": 1},
        {"type": "text", "id": "parecer", "text": "{{avaliacao}}"},
    ],
    "fields": [
        {"id": "avaliacao", "label": "Avaliação", "kind": "variable", "instruction": "Resumir"},
        {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Fictícia"},
    ],
}
LOGO = (40.0, 700.0, 120.0, 60.0)
TEXTO_DO_PACIENTE = (
    "Maria Exemplo Silva (ficha 0123), nascida em 09/03/2015, participou da sessão. "
    "Maria manteve a atenção na atividade."
)
RESPOSTA_DA_IA = json.dumps({"avaliacao": "[PACIENTE_1] manteve a atenção."})


def _ia_do_modelo(_: httpx.Request) -> httpx.Response:
    texto = json.dumps(ESTRUTURA_V2)
    return httpx.Response(200, json={"choices": [{"message": {"content": texto}}]})


@pytest.fixture
def cenario(
    sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: Callable[[], Any]
) -> Cenario:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono(), com_numero=True)


def _modelo_confirmado(cenario: Cenario) -> Any:
    """Importa o PDF fictício com logo (IA simulada), troca o logo por um enviado e confirma."""
    cliente = httpx.Client(transport=httpx.MockTransport(_ia_do_modelo))
    cenario.credenciais.save("openai_compatible", "m", "chave-ficticia", "http://localhost:1/v1")
    modelo = cenario.modelos.create(
        "Avaliação fiel", gerar_pdf_com_imagens([LOGO]), declaration=True
    )
    tarefa = cenario.sessao.get(Job, modelo.import_job_id)
    assert tarefa is not None
    tarefa.attempts = 1
    make_import_handler(CHAVE, allow_fake=False, http_client=cliente)(cenario.sessao, tarefa)
    enviado = cenario.imagens.upload(modelo.id, gerar_png(60, 30, (30, 90, 160)), "logo")
    estrutura = copy.deepcopy(modelo.content)
    estrutura["page"]["header"][0]["cells"][0]["blocks"][0]["asset_id"] = str(enviado.id)
    cenario.modelos.update(modelo.id, content=estrutura)
    cenario.modelos.confirm(modelo.id)
    return modelo


def _laudo_aprovado(cenario: Cenario) -> Any:
    """Gera o laudo com a IA simulada (pseudonimizada e restaurada) e o aprova."""
    cenario.modelo = _modelo_confirmado(cenario)
    google = Google(
        {
            "d1": gerar_pdf_com_texto([TEXTO_DO_PACIENTE]),
            "d2": gerar_pdf_com_texto([TEXTO_DO_PACIENTE]),
        }
    )
    geracao = Geracao(cenario, google, Provedor(RESPOSTA_DA_IA))
    geracao.executar()
    cenario.servico.approve(geracao.laudo.id)
    return geracao.laudo


def test_deveria_exportar_pdf_e_word_do_laudo_gerado_com_logo_valores_e_numero_de_pagina(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _laudo_aprovado(cenario)
    exportador = ReportExportService(cenario.sessao, cenario.dono, CHAVE, cenario.servico)

    # Act
    pdf = exportador.export(laudo.id, "pdf").content
    docx = exportador.export(laudo.id, "docx").content

    # Assert: PDF
    paginas = ler_pdf(pdf)
    texto = paginas[0].texto
    assert len(paginas) == 1
    assert "Maria Exemplo Silva manteve a atenção." in texto
    assert "Clínica Fictícia" in texto and "Laudo Terapêutico" in texto
    assert "Página 1 de 1" in texto
    assert "[PACIENTE_1]" not in texto and "{{" not in texto
    assert b"/Subtype /Image" in pdf
    # Assert: Word
    documento = Document(io.BytesIO(docx))
    corpo = "\n".join(p.text for p in documento.paragraphs)
    assert "Maria Exemplo Silva manteve a atenção." in corpo
    assert len(documento.sections[0].header.tables) == 1
    assert "<pic:pic" in str(documento.sections[0].header._element.xml)  # noqa: SLF001
    assert 'w:instr="NUMPAGES"' in str(documento.sections[0].footer._element.xml)  # noqa: SLF001
