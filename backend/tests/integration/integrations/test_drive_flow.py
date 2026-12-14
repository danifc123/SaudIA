"""Fluxo completo do Drive: conexão pela API, worker real sincronizando e associação manual."""

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import create_session_factory
from app.modules.identity.models import User
from app.modules.integrations.routers.google_drive import get_drive_client
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.integrations.services.sync_job import register
from app.modules.patients.services.patient_service import PatientService
from app.shared.jobs.handlers import build_registry
from app.shared.jobs.runner import JobRunner
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso

URL = "/api/v1/integrations/google-drive"
NOMES = {
    "a": "Ana Ficticia.pdf",
    "b": "Bia Ficticia.pdf",
    "c": "Caio Ficticio.pdf",
    "d": " - 0123.pdf",
}


class GoogleFluxo:
    """Google simulado com estado: conta os pedidos e permite revogar a autorização."""

    def __init__(self) -> None:
        self.arquivos = dict(NOMES)
        self.revogado = False
        self.revogacoes = 0

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        caminho = requisicao.url.path
        if caminho == "/revoke":
            self.revogacoes += 1
            return httpx.Response(200, json={})
        if caminho == "/token":
            corpo = parse_qs(requisicao.content.decode())
            if corpo["grant_type"] == ["authorization_code"]:
                return httpx.Response(
                    200, json={"access_token": "acesso", "refresh_token": "atualizacao"}
                )
            if self.revogado:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "acesso"})
        if caminho.endswith("/files/pasta-1"):
            pasta = {"id": "pasta-1", "name": "Pacientes"}
            pasta["mimeType"] = "application/vnd.google-apps.folder"
            return httpx.Response(200, json=pasta)
        itens = [{"id": i, "name": n, "size": "10"} for i, n in self.arquivos.items()]
        return httpx.Response(200, json={"files": itens})


@pytest.fixture
def google(client: TestClient) -> GoogleFluxo:
    simulado = GoogleFluxo()
    cliente = GoogleDriveClient(
        GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb"),
        http_client=httpx.Client(transport=httpx.MockTransport(simulado)),
    )
    client.app.dependency_overrides[get_drive_client] = lambda: cliente  # type: ignore[attr-defined]
    return simulado


@pytest.fixture
def worker(
    sessao_http: Session, settings: Settings, relogio: RelogioFalso, google: GoogleFluxo
) -> JobRunner:
    """Worker de teste: mesma conexão (transação desfeita no fim) e Google simulado."""
    fabrica: sessionmaker[Session] = create_session_factory(
        sessao_http.get_bind(), join_transaction_mode="create_savepoint"
    )
    cliente = GoogleDriveClient(
        GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb"),
        http_client=httpx.Client(transport=httpx.MockTransport(google)),
    )
    registro = build_registry()
    register(registro, settings, client=cliente)
    return JobRunner(fabrica, registro, clock=relogio, backoff_seconds=30)


@pytest.fixture
def profissional(
    criar_usuario: Callable[..., User], autenticar: Callable[[User], dict[str, str]]
) -> tuple[User, dict[str, str]]:
    usuario = criar_usuario()
    return usuario, autenticar(usuario)


def _conectar(client: TestClient, cabecalho: dict[str, str]) -> None:
    url = client.post(f"{URL}/authorization", headers=cabecalho).json()["authorization_url"]
    estado = parse_qs(urlparse(url).query)["state"][0]
    retorno = client.get(
        f"{URL}/callback", params={"code": "c", "state": estado}, follow_redirects=False
    )
    assert retorno.headers["location"].endswith("drive=connected")
    client.put(f"{URL}/folder", json={"folder_id": "pasta-1"}, headers=cabecalho)


def _situacao(client: TestClient, cabecalho: dict[str, str]) -> dict[str, dict[str, Any]]:
    arquivos = client.get(f"{URL}/files", headers=cabecalho).json()
    return {f["name"]: f for f in arquivos}


def test_deveria_conectar_sincronizar_associar_manualmente_ressincronizar_e_desconectar(
    client: TestClient,
    sessao_http: Session,
    worker: JobRunner,
    profissional: tuple[User, dict[str, str]],
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    bind_current_user(sessao_http, usuario.id)
    pacientes = PatientService(sessao_http, usuario.id)
    ana = pacientes.create("Ana Ficticia", None, None)
    bia_1 = pacientes.create("Bia Ficticia", "0001", None)
    pacientes.create("Bia Ficticia", "0002", None)
    _conectar(client, cabecalho)

    # Act: primeira sincronização
    client.post(f"{URL}/sync", headers=cabecalho)
    worker.run_once()
    primeira = _situacao(client, cabecalho)
    estado = client.get(URL, headers=cabecalho).json()

    # Assert
    assert primeira["Ana Ficticia.pdf"]["patient_id"] == str(ana.id)
    assert primeira["Bia Ficticia.pdf"]["unidentified_reason"] == "ambiguous"
    assert primeira["Caio Ficticio.pdf"]["unidentified_reason"] == "patient_not_found"
    assert primeira[" - 0123.pdf"]["unidentified_reason"] == "invalid_name"
    assert estado["last_sync_status"] == "ok"
    assert (estado["identified_files"], estado["unidentified_files"]) == (1, 3)

    # Act: associação manual, paciente novo e segunda sincronização
    bia = primeira["Bia Ficticia.pdf"]["id"]
    client.put(f"{URL}/files/{bia}/patient", json={"patient_id": str(bia_1.id)}, headers=cabecalho)
    caio = pacientes.create("Caio Ficticio", None, None)
    client.post(f"{URL}/sync", headers=cabecalho)
    worker.run_once()
    segunda = _situacao(client, cabecalho)

    # Assert
    assert segunda["Bia Ficticia.pdf"]["patient_id"] == str(bia_1.id)
    assert segunda["Bia Ficticia.pdf"]["association_source"] == "manual"
    assert segunda["Caio Ficticio.pdf"]["patient_id"] == str(caio.id)

    # Act: desconectar
    client.delete(URL, headers=cabecalho)

    # Assert
    assert client.get(URL, headers=cabecalho).json()["status"] == "not_connected"
    assert _situacao(client, cabecalho) == {}


def test_deveria_marcar_precisa_reconectar_quando_o_google_revoga_a_autorizacao_no_meio(
    client: TestClient,
    worker: JobRunner,
    google: GoogleFluxo,
    profissional: tuple[User, dict[str, str]],
) -> None:
    # Arrange
    _, cabecalho = profissional
    _conectar(client, cabecalho)
    google.revogado = True

    # Act
    client.post(f"{URL}/sync", headers=cabecalho)
    worker.run_once()

    # Assert
    estado = client.get(URL, headers=cabecalho).json()
    assert estado["status"] == "needs_reconnect"
    assert (estado["last_sync_status"], estado["last_error_code"]) == (
        "failed",
        "drive_authorization_revoked",
    )
    assert client.post(f"{URL}/sync", headers=cabecalho).status_code == 409
