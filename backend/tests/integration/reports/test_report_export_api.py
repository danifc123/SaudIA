"""Rota de exportação do laudo: formato, estado, isolamento e cabeçalhos da resposta."""

import io
import logging
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.identity.models import Role, User
from app.modules.reports.services.export_service import _RENDERERS, PDF_MEDIA_TYPE
from tests.integration.reports.cenario import Cenario
from tests.support.clock import RelogioFalso
from tests.support.leitura_pdf import ler_pdf

URL = "/api/v1/reports"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
VALORES = {"avaliacao": "Texto-Reconhecivel-Do-Laudo", "nascimento": "09/03/2015"}
Autenticar = Callable[[User], dict[str, str]]


class Mundo:
    """Dois profissionais, o admin e um laudo aprovado do primeiro."""

    def __init__(
        self,
        sessao: Session,
        relogio: RelogioFalso,
        criar_usuario: Callable[..., User],
        autenticar: Autenticar,
    ) -> None:
        dono, outro, admin = criar_usuario(), criar_usuario(), criar_usuario(role=Role.ADMIN)
        self.cabecalho_dono, self.cabecalho_outro = autenticar(dono), autenticar(outro)
        self.cabecalho_admin = autenticar(admin)
        self.cenario = Cenario(sessao, relogio, dono.id).com_credencial()
        self.laudo = self.cenario.rascunho(VALORES, estado="approved")

    def url(self, formato: str | None = "pdf", laudo_id: Any = None) -> str:
        consulta = "" if formato is None else f"?format={formato}"
        return f"{URL}/{laudo_id or self.laudo.id}/export{consulta}"


@pytest.fixture
def mundo(
    sessao_http: Session,
    relogio: RelogioFalso,
    criar_usuario: Callable[..., User],
    autenticar: Autenticar,
) -> Mundo:
    return Mundo(sessao_http, relogio, criar_usuario, autenticar)


# region Sucesso e cabeçalhos
def test_deveria_responder_200_com_o_pdf_do_laudo_aprovado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "application/pdf"
    assert resposta.content.startswith(b"%PDF-")
    assert "Texto-Reconhecivel-Do-Laudo" in ler_pdf(resposta.content)[0].texto


def test_deveria_responder_200_com_o_word_do_laudo_aprovado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url("docx"), headers=mundo.cabecalho_dono)

    # Assert
    tipo = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    texto = "\n".join(p.text for p in Document(io.BytesIO(resposta.content)).paragraphs)
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == tipo
    assert "Texto-Reconhecivel-Do-Laudo" in texto


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_deveria_entregar_sem_cache_com_nome_neutro_e_sem_farejar_o_tipo(
    client: TestClient, mundo: Mundo, formato: str
) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url(formato), headers=mundo.cabecalho_dono)

    # Assert
    cabecalhos = resposta.headers
    assert cabecalhos["cache-control"] == "no-store"
    assert cabecalhos["x-content-type-options"] == "nosniff"
    assert cabecalhos["content-disposition"] == (
        f'attachment; filename="laudo-{str(mundo.laudo.id)[:8]}.{formato}"'
    )
    cabecalhos_em_texto = " ".join(f"{k}={v}" for k, v in cabecalhos.items())
    for proibido in ("Maria", "Exemplo", "Modelo", "Relatorio"):
        assert proibido not in cabecalhos_em_texto


# endregion


# region Formato e estado
@pytest.mark.parametrize("formato", [None, "odt", "PDF", ""])
def test_deveria_responder_422_para_formato_ausente_ou_desconhecido(
    client: TestClient, mundo: Mundo, formato: str | None
) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url(formato), headers=mundo.cabecalho_dono)

    # Assert
    assert resposta.status_code == 422
    assert "Texto-Reconhecivel" not in resposta.text


@pytest.mark.parametrize("estado", ["draft", "generating", "failed"])
def test_deveria_responder_409_sem_conteudo_para_laudo_que_nao_esta_aprovado(
    client: TestClient, mundo: Mundo, estado: str
) -> None:
    # Arrange
    laudo = mundo.cenario.rascunho(VALORES, estado=estado)

    # Act
    resposta = client.get(mundo.url("pdf", laudo.id), headers=mundo.cabecalho_dono)

    # Assert
    assert resposta.status_code == 409
    assert "Texto-Reconhecivel" not in resposta.text
    assert resposta.headers["content-type"].startswith("application/json")


def test_deveria_bloquear_a_exportacao_apos_editar_o_laudo_aprovado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    editar = client.patch(
        f"{URL}/{mundo.laudo.id}",
        json={"values": {"avaliacao": "Texto editado"}},
        headers=mundo.cabecalho_dono,
    )

    # Act
    resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)

    # Assert
    assert editar.status_code == 200
    assert resposta.status_code == 409


def test_deveria_liberar_a_exportacao_apos_reaprovar_o_laudo_editado(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange
    client.patch(
        f"{URL}/{mundo.laudo.id}",
        json={"values": {"avaliacao": "Texto editado"}},
        headers=mundo.cabecalho_dono,
    )

    # Act
    aprovar = client.post(f"{URL}/{mundo.laudo.id}/approve", headers=mundo.cabecalho_dono)
    resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)

    # Assert
    assert aprovar.status_code == 200
    assert resposta.status_code == 200
    assert "Texto editado" in ler_pdf(resposta.content)[0].texto


def test_deveria_responder_409_quando_o_conteudo_cifrado_nao_pode_ser_lido(
    client: TestClient, mundo: Mundo, sessao_http: Session
) -> None:
    # Arrange
    mundo.laudo.content_encrypted = "lixo"
    sessao_http.flush()

    # Act
    resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)

    # Assert
    assert resposta.status_code == 409


# endregion


# region Acesso
def test_deveria_responder_404_identico_ao_inexistente_para_laudo_de_outro_profissional(
    client: TestClient, mundo: Mundo
) -> None:
    # Arrange / Act
    alheio = client.get(mundo.url("pdf"), headers=mundo.cabecalho_outro)
    ausente = client.get(mundo.url("pdf", INEXISTENTE), headers=mundo.cabecalho_outro)

    # Assert
    assert alheio.status_code == ausente.status_code == 404
    assert alheio.json() == ausente.json()
    assert not alheio.content.startswith(b"%PDF")


def test_deveria_responder_403_ao_admin_ao_exportar_laudo(client: TestClient, mundo: Mundo) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_admin)

    # Assert
    assert resposta.status_code == 403
    assert not resposta.content.startswith(b"%PDF")


def test_deveria_responder_401_ao_exportar_sem_token(client: TestClient, mundo: Mundo) -> None:
    # Arrange / Act
    resposta = client.get(mundo.url("pdf"))

    # Assert
    assert resposta.status_code == 401


# endregion


# region Privacidade e ausência de armazenamento
def test_deveria_registrar_so_ids_formato_e_codigo_sem_valores_nomes_nem_bytes(
    client: TestClient, mundo: Mundo, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    rascunho = mundo.cenario.rascunho(VALORES)

    # Act
    with caplog.at_level(logging.DEBUG):
        pdf = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)
        docx = client.get(mundo.url("docx"), headers=mundo.cabecalho_dono)
        recusado = client.get(mundo.url("pdf", rascunho.id), headers=mundo.cabecalho_dono)

    # Assert
    assert (pdf.status_code, docx.status_code, recusado.status_code) == (200, 200, 409)
    registros = [r.getMessage() for r in caplog.records if r.name == "saudia.reports"]
    assert f"event=report_exported report={mundo.laudo.id} format=pdf code=-" in registros
    assert f"event=report_exported report={mundo.laudo.id} format=docx code=-" in registros
    assert f"event=report_export_refused report={rascunho.id} code=not_approved" in registros
    tudo = "\n".join(r.getMessage() for r in caplog.records)
    for proibido in ("Texto-Reconhecivel", "Maria", "Exemplo", "Clínica", "%PDF", "PK\x03\x04"):
        assert proibido not in tudo


def test_deveria_nao_gravar_linhas_nem_arquivos_ao_exportar(
    client: TestClient,
    mundo: Mundo,
    sessao_http: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    tabelas = ("reports", "report_assets", "templates", "template_assets", "jobs")
    contar = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM {t}" for t in tabelas)
    antes = sessao_http.execute(text(contar)).all()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    # Act
    codigos = [
        client.get(mundo.url(formato), headers=mundo.cabecalho_dono).status_code
        for formato in ("pdf", "docx", "pdf", "docx")
    ]

    # Assert
    assert codigos == [200, 200, 200, 200]
    assert sessao_http.execute(text(contar)).all() == antes
    assert list(tmp_path.iterdir()) == []


# endregion


# region Falha na geração do arquivo
def test_deveria_responder_500_generico_sem_texto_do_laudo_quando_a_geracao_falha(
    client: TestClient,
    mundo: Mundo,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    def falhar(*_: Any, **__: Any) -> bytes:
        raise RuntimeError("Texto-Reconhecivel-Do-Laudo")

    monkeypatch.setitem(_RENDERERS, "pdf", (falhar, PDF_MEDIA_TYPE))

    # Act
    with caplog.at_level(logging.DEBUG):
        resposta = client.get(mundo.url("pdf"), headers=mundo.cabecalho_dono)

    # Assert
    assert resposta.status_code == 500
    assert "Texto-Reconhecivel" not in resposta.text
    assert "Texto-Reconhecivel" not in "\n".join(r.getMessage() for r in caplog.records)
    assert caplog.text.count("Traceback") == 0


# endregion
