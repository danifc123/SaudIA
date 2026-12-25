"""Serviço de exportação do laudo: estado, dono, conteúdo ilegível e imagens do próprio laudo."""

import copy
import io
import logging
import uuid
from typing import Any

import pytest
from docx import Document
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.reports.models import Report
from app.modules.reports.services.export_service import (
    _RENDERERS,
    DOCX_MEDIA_TYPE,
    PDF_MEDIA_TYPE,
    ExportFailedError,
    ReportExportService,
    ReportNotApprovedError,
)
from app.modules.reports.services.report_content import ContentUnreadableError
from app.modules.reports.services.report_service import ReportNotFoundError
from tests.integration.reports.cenario import CHAVE, ESTRUTURA, Cenario
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png
from tests.support.leitura_pdf import ler_pdf

CriarDono = Any
VALORES = {"avaliacao": "Texto-Reconhecivel-Do-Laudo", "nascimento": "09/03/2015"}


@pytest.fixture
def cenario(sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono) -> Cenario:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()


def _exportador(cenario: Cenario) -> ReportExportService:
    return ReportExportService(cenario.sessao, cenario.dono, CHAVE, cenario.servico)


def _aprovado(cenario: Cenario) -> Report:
    laudo: Report = cenario.rascunho(VALORES, estado="approved")
    return laudo


def _aprovado_com_logo(cenario: Cenario) -> Report:
    """Laudo aprovado cuja estrutura usa um logo (a criação do laudo copia a imagem)."""
    imagem = cenario.imagens.upload(cenario.modelo.id, gerar_png(40, 20), "logo")
    estrutura = copy.deepcopy(ESTRUTURA)
    estrutura["schema_version"] = 2
    estrutura["blocks"].insert(
        0,
        {
            "type": "image",
            "id": "logo",
            "role": "logo",
            "width_mm": 30,
            "height_mm": 15,
            "asset_id": str(imagem.id),
        },
    )
    cenario.modelo.content = estrutura
    cenario.sessao.flush()
    laudo: Report = cenario.rascunho(VALORES, estado="approved")
    return laudo


# region Exportação do laudo aprovado
def test_deveria_exportar_o_laudo_aprovado_em_pdf_com_os_valores_dos_campos(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado(cenario)

    # Act
    arquivo = _exportador(cenario).export(laudo.id, "pdf")

    # Assert
    texto = ler_pdf(arquivo.content)[0].texto
    assert arquivo.media_type == PDF_MEDIA_TYPE
    assert arquivo.filename == f"laudo-{str(laudo.id)[:8]}.pdf"
    assert "Texto-Reconhecivel-Do-Laudo" in texto
    assert "Clínica Fictícia" in texto
    assert "{{" not in texto


def test_deveria_exportar_o_laudo_aprovado_em_word_com_os_valores_dos_campos(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado(cenario)

    # Act
    arquivo = _exportador(cenario).export(laudo.id, "docx")

    # Assert
    texto = "\n".join(p.text for p in Document(io.BytesIO(arquivo.content)).paragraphs)
    assert arquivo.media_type == DOCX_MEDIA_TYPE
    assert arquivo.filename == f"laudo-{str(laudo.id)[:8]}.docx"
    assert "Texto-Reconhecivel-Do-Laudo" in texto
    assert "Clínica Fictícia" in texto


def test_deveria_nao_alterar_o_laudo_nem_gravar_linhas_ao_exportar(cenario: Cenario) -> None:
    # Arrange
    laudo = _aprovado(cenario)
    antes = (laudo.status, laudo.updated_at, laudo.content_encrypted)

    # Act
    _exportador(cenario).export(laudo.id, "pdf")
    _exportador(cenario).export(laudo.id, "docx")

    # Assert
    cenario.sessao.refresh(laudo)
    assert (laudo.status, laudo.updated_at, laudo.content_encrypted) == antes


# endregion


# region Estado do laudo
@pytest.mark.parametrize("estado", ["draft", "generating", "failed"])
def test_deveria_recusar_a_exportacao_de_laudo_que_nao_esta_aprovado(
    cenario: Cenario, estado: str
) -> None:
    # Arrange
    laudo = cenario.rascunho(VALORES, estado=estado)

    # Act / Assert
    with pytest.raises(ReportNotApprovedError):
        _exportador(cenario).export(laudo.id, "pdf")


def test_deveria_recusar_a_exportacao_do_laudo_aprovado_que_foi_editado(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado(cenario)
    _exportador(cenario).export(laudo.id, "pdf")
    cenario.servico.update_values(laudo.id, {"avaliacao": "Texto novo"})

    # Act / Assert
    with pytest.raises(ReportNotApprovedError):
        _exportador(cenario).export(laudo.id, "pdf")


def test_deveria_recusar_a_exportacao_quando_o_conteudo_nao_pode_ser_lido(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado(cenario)
    laudo.content_encrypted = "lixo"
    cenario.sessao.flush()

    # Act / Assert
    with pytest.raises(ContentUnreadableError):
        _exportador(cenario).export(laudo.id, "pdf")


def test_deveria_levantar_nao_encontrado_para_laudo_inexistente(cenario: Cenario) -> None:
    # Arrange / Act / Assert
    with pytest.raises(ReportNotFoundError):
        _exportador(cenario).export(uuid.uuid4(), "pdf")


# endregion


# region Imagens do laudo
def test_deveria_desenhar_no_pdf_e_no_word_a_imagem_copiada_para_o_laudo(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado_com_logo(cenario)
    exportador = _exportador(cenario)

    # Act
    pdf = exportador.export(laudo.id, "pdf").content
    docx = exportador.export(laudo.id, "docx").content

    # Assert
    assert b"/Subtype /Image" in pdf
    assert len(Document(io.BytesIO(docx)).inline_shapes) == 1


def test_deveria_exportar_sem_falhar_quando_a_copia_da_imagem_nao_existe_no_laudo(
    cenario: Cenario,
) -> None:
    # Arrange
    laudo = _aprovado_com_logo(cenario)
    cenario.sessao.execute(text("DELETE FROM report_assets"))

    # Act
    pdf = _exportador(cenario).export(laudo.id, "pdf").content
    docx = _exportador(cenario).export(laudo.id, "docx").content

    # Assert
    assert b"/Subtype /Image" not in pdf
    assert len(Document(io.BytesIO(docx)).inline_shapes) == 0


# endregion


# region Log
def test_deveria_registrar_so_ids_formato_e_codigo_na_exportacao(
    cenario: Cenario, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    aprovado = _aprovado(cenario)
    rascunho = cenario.rascunho(VALORES)

    # Act
    with caplog.at_level(logging.DEBUG):
        _exportador(cenario).export(aprovado.id, "pdf")
        with pytest.raises(ReportNotApprovedError):
            _exportador(cenario).export(rascunho.id, "docx")

    # Assert
    mensagens = [r.getMessage() for r in caplog.records if r.name == "saudia.reports"]
    assert f"event=report_exported report={aprovado.id} format=pdf code=-" in mensagens
    assert f"event=report_export_refused report={rascunho.id} code=not_approved" in mensagens
    registro = "\n".join(mensagens)
    for proibido in ("Texto-Reconhecivel", "Maria", "Clínica", "%PDF"):
        assert proibido not in registro


# endregion


# region Isolamento e falha de geração
def test_deveria_levantar_nao_encontrado_para_laudo_de_outro_profissional(
    cenario: Cenario, criar_dono: CriarDono, sessao_da_aplicacao: Session, relogio: RelogioFalso
) -> None:
    # Arrange
    laudo = _aprovado(cenario)
    outro = Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()
    exportador = ReportExportService(outro.sessao, outro.dono, CHAVE, outro.servico)

    # Act / Assert
    with pytest.raises(ReportNotFoundError):
        exportador.export(laudo.id, "pdf")


def test_deveria_ignorar_a_imagem_cuja_copia_pertence_a_outro_profissional(
    cenario: Cenario, criar_dono: CriarDono
) -> None:
    # Arrange
    laudo = _aprovado_com_logo(cenario)
    exportador = ReportExportService(cenario.sessao, criar_dono(), CHAVE, cenario.servico)

    # Act
    pdf = exportador.export(laudo.id, "pdf").content

    # Assert
    assert b"/Subtype /Image" not in pdf


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_deveria_levantar_erro_proprio_sem_texto_do_laudo_quando_a_geracao_falha(
    cenario: Cenario,
    formato: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    laudo = _aprovado(cenario)

    def falhar(*_: Any, **__: Any) -> bytes:
        raise RuntimeError("Texto-Reconhecivel-Do-Laudo")

    monkeypatch.setitem(_RENDERERS, formato, (falhar, PDF_MEDIA_TYPE))

    # Act
    with caplog.at_level(logging.DEBUG), pytest.raises(ExportFailedError) as erro:
        _exportador(cenario).export(laudo.id, formato)  # type: ignore[arg-type]

    # Assert
    assert erro.value.__cause__ is None
    assert "Texto-Reconhecivel" not in str(erro.value)
    assert f"event=report_export_failed report={laudo.id} format={formato} code=render_error" in [
        r.getMessage() for r in caplog.records
    ]
    assert "Texto-Reconhecivel" not in caplog.text


# endregion
