"""Fluxo completo de laudos: Drive sincronizado, geração pelo worker, revisão e falha."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import create_session_factory
from app.modules.identity.models import User
from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.integrations.routers.google_drive import get_drive_client
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.integrations.services.sync_job import register as register_sync
from app.modules.patients.services.patient_service import PatientService
from app.modules.reports.services.generate_job import register as register_generation
from app.modules.templates.models import Template
from app.shared.jobs.handlers import build_registry
from app.shared.jobs.runner import JobRunner
from app.shared.rls import bind_current_user
from tests.integration.reports.cenario import ESTRUTURA
from tests.integration.reports.geracao import Provedor
from tests.support.clock import RelogioFalso
from tests.support.pdfs import gerar_pdf_com_texto, gerar_pdf_escaneado

DRIVE = "/api/v1/integrations/google-drive"
LAUDOS = "/api/v1/reports"
TEXTO_PRINCIPAL = (
    "Ana Ficticia (ficha 0123), nascida em 02/04/2016, foi avaliada na clínica. "
    "Ana mostrou boa atenção nas atividades propostas. Contato: ana.mae@exemplo.test."
)
TEXTO_DA_ESCOLA = "Relato da escola: Ana Ficticia participa das aulas com apoio da professora."
RESPOSTA = json.dumps(
    {
        "avaliacao": "[PACIENTE_1] mostrou boa atenção.",
        "nascimento": "[NASCIMENTO_1]",
        "observacao": None,
    }
)
ARQUIVOS = {"a": "Ana Ficticia.pdf", "b": "Anexo Escaneado.pdf", "c": "Relatorio Escola.pdf"}
CONTEUDOS = {
    "a": gerar_pdf_com_texto([TEXTO_PRINCIPAL]),
    "b": gerar_pdf_escaneado(),
    "c": gerar_pdf_com_texto([TEXTO_DA_ESCOLA]),
}


class GoogleCompleto:
    """Google simulado: OAuth, pasta, listagem de metadados e download do conteúdo."""

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        caminho = requisicao.url.path
        if caminho == "/token":
            corpo = parse_qs(requisicao.content.decode())
            if corpo["grant_type"] == ["authorization_code"]:
                return httpx.Response(
                    200, json={"access_token": "acesso", "refresh_token": "atualizacao"}
                )
            return httpx.Response(200, json={"access_token": "acesso"})
        if caminho.endswith("/files/pasta-1"):
            pasta = {"id": "pasta-1", "name": "Pacientes"}
            pasta["mimeType"] = "application/vnd.google-apps.folder"
            return httpx.Response(200, json=pasta)
        arquivo = caminho.rsplit("/", 1)[-1]
        if arquivo in CONTEUDOS:
            return httpx.Response(200, content=CONTEUDOS[arquivo])
        itens = [{"id": i, "name": n, "size": str(len(CONTEUDOS[i]))} for i, n in ARQUIVOS.items()]
        return httpx.Response(200, json={"files": itens})


class Ambiente:
    """Profissional com Drive, paciente, modelo confirmado, worker e provedor de IA simulados."""

    def __init__(
        self,
        client: TestClient,
        sessao: Session,
        settings: Settings,
        relogio: RelogioFalso,
        usuario: User,
        cabecalho: dict[str, str],
    ) -> None:
        self.client, self.cabecalho = client, cabecalho
        self.provedor = Provedor(RESPOSTA)
        google = httpx.Client(transport=httpx.MockTransport(GoogleCompleto()))
        drive = GoogleDriveClient(
            GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb"),
            http_client=google,
        )
        client.app.dependency_overrides[get_drive_client] = lambda: drive  # type: ignore[attr-defined]
        fabrica: sessionmaker[Session] = create_session_factory(
            sessao.get_bind(), join_transaction_mode="create_savepoint"
        )
        registro = build_registry()
        register_sync(registro, settings, client=drive)
        register_generation(
            registro,
            settings,
            drive_client=drive,
            ai_http_client=httpx.Client(transport=httpx.MockTransport(self.provedor)),
        )
        self.worker = JobRunner(fabrica, registro, clock=relogio, backoff_seconds=30)
        bind_current_user(sessao, usuario.id)
        AICredentialService(sessao, usuario.id, settings.encryption_key).save(
            "openai_compatible", "m", "chave-ficticia", "http://localhost:11434/v1"
        )
        self.paciente = PatientService(sessao, usuario.id).create(
            "Ana Ficticia", "0123", date(2016, 4, 2)
        )
        self.modelo = Template(
            owner_id=usuario.id,
            name="Avaliação",
            status="confirmed",
            content=ESTRUTURA,
            page_count=1,
            declared_no_patient_data_at=datetime.now(UTC),
        )
        sessao.add(self.modelo)
        sessao.flush()

    def conectar_e_sincronizar(self) -> dict[str, str]:
        """Conecta o Drive, sincroniza, associa os arquivos ao paciente e devolve id por nome."""
        url = self.client.post(f"{DRIVE}/authorization", headers=self.cabecalho).json()
        estado = parse_qs(urlparse(url["authorization_url"]).query)["state"][0]
        self.client.get(
            f"{DRIVE}/callback", params={"code": "c", "state": estado}, follow_redirects=False
        )
        self.client.put(f"{DRIVE}/folder", json={"folder_id": "pasta-1"}, headers=self.cabecalho)
        self.client.post(f"{DRIVE}/sync", headers=self.cabecalho)
        self.worker.run_once()
        ids = {
            f["name"]: f["id"]
            for f in self.client.get(f"{DRIVE}/files", headers=self.cabecalho).json()
        }
        for nome in ("Anexo Escaneado.pdf", "Relatorio Escola.pdf"):
            self.client.put(
                f"{DRIVE}/files/{ids[nome]}/patient",
                json={"patient_id": str(self.paciente.id)},
                headers=self.cabecalho,
            )
        return ids

    def criar_laudo(self, ids: dict[str, str]) -> str:
        corpo = {
            "template_id": str(self.modelo.id),
            "patient_id": str(self.paciente.id),
            "file_ids": [ids[n] for n in ARQUIVOS.values()],
            "files_confirmed": True,
        }
        resposta = self.client.post(LAUDOS, json=corpo, headers=self.cabecalho)
        assert resposta.status_code == 202
        return str(resposta.json()["report_id"])

    def laudo(self, laudo_id: str) -> Any:
        return self.client.get(f"{LAUDOS}/{laudo_id}", headers=self.cabecalho).json()


@pytest.fixture
def ambiente(
    client: TestClient,
    sessao_http: Session,
    settings: Settings,
    relogio: RelogioFalso,
    criar_usuario: Callable[..., User],
    autenticar: Callable[[User], dict[str, str]],
) -> Ambiente:
    usuario = criar_usuario()
    return Ambiente(client, sessao_http, settings, relogio, usuario, autenticar(usuario))


def test_deveria_gerar_revisar_aprovar_editar_de_novo_e_excluir_o_laudo(
    ambiente: Ambiente,
) -> None:
    # Arrange
    ids = ambiente.conectar_e_sincronizar()

    # Act: criação e geração pelo worker
    laudo_id = ambiente.criar_laudo(ids)
    gerando = ambiente.laudo(laudo_id)["status"]
    ambiente.worker.run_once()
    rascunho = ambiente.laudo(laudo_id)

    # Assert
    assert gerando == "generating" and rascunho["status"] == "draft"
    assert rascunho["values"]["avaliacao"] == "Ana Ficticia mostrou boa atenção."
    assert rascunho["values"]["nascimento"] == "02/04/2016"
    assert rascunho["blank_fields"] == ["observacao"]
    usados = {f["name"]: (f["used"], f["reason"]) for f in rascunho["files"]}
    assert usados == {
        "Ana Ficticia.pdf": (True, None),
        "Anexo Escaneado.pdf": (False, "no_text"),
        "Relatorio Escola.pdf": (True, None),
    }
    enviado = ambiente.provedor.corpos[0]
    for proibido in ("Ana", "Ficticia", "0123", "02/04/2016", "exemplo.test", ".pdf", "Escola.pdf"):
        assert proibido not in enviado
    assert "DOCUMENTO 2" in enviado and "DOCUMENTO 3" not in enviado

    # Act: revisão
    url = f"{LAUDOS}/{laudo_id}"
    editado = ambiente.client.patch(
        f"{LAUDOS}/{laudo_id}",
        json={"values": {"observacao": "Revisado"}},
        headers=ambiente.cabecalho,
    )
    aprovado = ambiente.client.post(f"{LAUDOS}/{laudo_id}/approve", headers=ambiente.cabecalho)
    reeditado = ambiente.client.patch(
        url, json={"values": {"observacao": "Outra"}}, headers=ambiente.cabecalho
    )

    # Assert
    assert editado.json()["blank_fields"] == [] and aprovado.json()["status"] == "approved"
    assert reeditado.json()["status"] == "draft" and reeditado.json()["approved_at"] is None

    # Act: exclusão
    excluido = ambiente.client.delete(f"{LAUDOS}/{laudo_id}", headers=ambiente.cabecalho)

    # Assert
    assert excluido.status_code == 204
    assert ambiente.client.get(url, headers=ambiente.cabecalho).status_code == 404


def test_deveria_falhar_com_codigo_padronizado_e_gerar_na_nova_tentativa(
    ambiente: Ambiente,
) -> None:
    # Arrange
    ids = ambiente.conectar_e_sincronizar()
    ambiente.provedor.status = 401
    laudo_id = ambiente.criar_laudo(ids)

    # Act: falha permanente
    ambiente.worker.run_once()
    falho = ambiente.laudo(laudo_id)

    # Assert
    assert (falho["status"], falho["error_code"]) == ("failed", "ai_invalid_key")

    # Act: nova tentativa com a chave corrigida
    ambiente.provedor.status = 200
    repetido = ambiente.client.post(f"{LAUDOS}/{laudo_id}/retry", headers=ambiente.cabecalho)
    ambiente.worker.run_once()
    rascunho = ambiente.laudo(laudo_id)

    # Assert
    assert repetido.status_code == 202 and rascunho["status"] == "draft"
    assert rascunho["error_code"] is None
