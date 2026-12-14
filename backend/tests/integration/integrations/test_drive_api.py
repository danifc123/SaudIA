import uuid
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.identity.models import Role, User
from app.modules.integrations.models import DriveConnection, DriveFile
from app.modules.integrations.routers.google_drive import get_drive_client
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.patients.models import Patient
from app.modules.patients.services.patient_service import PatientService
from app.shared.crypto import encrypt
from app.shared.rls import bind_current_user

URL = "/api/v1/integrations/google-drive"
Autenticar = Callable[[User], dict[str, str]]
CriarUsuario = Callable[..., User]
TOKEN_ATUALIZACAO = "token-atualizacao-ficticio-reconhecivel"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
PASTA = {"id": "pasta-1", "name": "Pacientes", "mimeType": "application/vnd.google-apps.folder"}


class Google:
    """Google simulado: responde na ordem da fila e guarda os pedidos."""

    def __init__(self) -> None:
        self.respostas: list[httpx.Response] = []
        self.pedidos: list[httpx.Request] = []

    def enfileirar(self, corpo: object, status: int = 200) -> None:
        self.respostas.append(httpx.Response(status, json=corpo))

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(requisicao)
        return self.respostas.pop(0) if self.respostas else httpx.Response(200, json={})


@pytest.fixture
def google(client: TestClient) -> Iterator[Google]:
    """Troca o cliente do Google da aplicação por um com transporte simulado."""
    simulado = Google()
    cliente = GoogleDriveClient(
        GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb"),
        http_client=httpx.Client(transport=httpx.MockTransport(simulado)),
    )
    client.app.dependency_overrides[get_drive_client] = lambda: cliente  # type: ignore[attr-defined]
    yield simulado


@pytest.fixture
def profissional(criar_usuario: CriarUsuario, autenticar: Autenticar) -> tuple[User, dict]:  # type: ignore[type-arg]
    usuario = criar_usuario()
    return usuario, autenticar(usuario)


def _conectar(
    sessao: Session, settings: Settings, dono: uuid.UUID, *, pasta: bool = True
) -> DriveConnection:
    """Cria direto no banco uma conexão ativa do dono (com ou sem pasta escolhida)."""
    bind_current_user(sessao, dono)
    conexao = DriveConnection(
        owner_id=dono,
        status="connected",
        encrypted_refresh_token=encrypt(TOKEN_ATUALIZACAO, settings.encryption_key),
        folder_id="pasta-1" if pasta else None,
        folder_name="Pacientes" if pasta else None,
    )
    sessao.add(conexao)
    sessao.flush()
    return conexao


def _arquivo(sessao: Session, dono: uuid.UUID, nome: str, **extra: Any) -> DriveFile:
    bind_current_user(sessao, dono)
    arquivo = DriveFile(owner_id=dono, drive_file_id=uuid.uuid4().hex, name=nome, **extra)
    sessao.add(arquivo)
    sessao.flush()
    return arquivo


def _paciente(sessao: Session, dono: uuid.UUID, nome: str) -> Patient:
    bind_current_user(sessao, dono)
    return PatientService(sessao, dono).create(nome, None, None)


def _estado_da_url(url: str) -> str:
    return parse_qs(urlparse(url).query)["state"][0]


# region Autorização e retorno do Google
def test_deveria_devolver_a_url_do_google_com_o_estado_ao_iniciar_a_autorizacao(
    client: TestClient,
    google: Google,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    _, cabecalho = profissional

    # Act
    resposta = client.post(f"{URL}/authorization", headers=cabecalho)

    # Assert
    consulta = parse_qs(urlparse(resposta.json()["authorization_url"]).query)
    assert resposta.status_code == 200
    assert consulta["scope"] == ["https://www.googleapis.com/auth/drive.readonly"]
    assert consulta["state"][0]


def test_deveria_responder_503_quando_o_app_do_google_nao_esta_configurado(
    client: TestClient,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    _, cabecalho = profissional
    settings.google_client_id = None

    # Act
    resposta = client.post(f"{URL}/authorization", headers=cabecalho)
    retorno = client.get(f"{URL}/callback?code=x&state=y", follow_redirects=False)

    # Assert
    assert resposta.status_code == 503 and retorno.status_code == 503


def test_deveria_conectar_e_redirecionar_com_303_sem_cabecalho_de_autorizacao_no_retorno(
    client: TestClient,
    google: Google,
    sessao_http: Session,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    url = client.post(f"{URL}/authorization", headers=cabecalho).json()["authorization_url"]
    google.enfileirar({"access_token": "acesso", "refresh_token": TOKEN_ATUALIZACAO})
    client.cookies.clear()

    # Act
    resposta = client.get(
        f"{URL}/callback",
        params={"code": "codigo", "state": _estado_da_url(url)},
        follow_redirects=False,
    )

    # Assert
    bind_current_user(sessao_http, usuario.id)
    conexao = sessao_http.execute(select(DriveConnection)).scalar_one()
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "http://frontend.test?drive=connected"
    assert conexao.status == "connected"
    assert TOKEN_ATUALIZACAO not in str(conexao.encrypted_refresh_token)


@pytest.mark.parametrize(
    "parametros",
    [
        {"code": "c", "state": "estado-invalido"},
        {"error": "access_denied", "state": "x"},
        {"state": "x"},
    ],
)
def test_deveria_redirecionar_com_erro_sem_detalhes_quando_o_retorno_e_invalido(
    client: TestClient, google: Google, parametros: dict[str, str]
) -> None:
    # Arrange e Act
    resposta = client.get(f"{URL}/callback", params=parametros, follow_redirects=False)

    # Assert
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "http://frontend.test?drive=error"


def test_deveria_recusar_o_reuso_do_estado_e_a_falha_na_troca_do_codigo(
    client: TestClient,
    google: Google,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    _, cabecalho = profissional
    url = client.post(f"{URL}/authorization", headers=cabecalho).json()["authorization_url"]
    estado = _estado_da_url(url)
    google.enfileirar({"error": "invalid_grant"}, status=400)

    # Act
    falha = client.get(
        f"{URL}/callback", params={"code": "c", "state": estado}, follow_redirects=False
    )
    reuso = client.get(
        f"{URL}/callback", params={"code": "c", "state": estado}, follow_redirects=False
    )

    # Assert
    assert falha.headers["location"].endswith("drive=error")
    assert reuso.headers["location"].endswith("drive=error")


# endregion


# region Conexão, pasta e sincronização
def test_deveria_informar_nao_conectado_e_depois_o_estado_sem_expor_token(
    client: TestClient,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    antes = client.get(URL, headers=cabecalho)
    _conectar(sessao_http, settings, usuario.id)

    # Act
    depois = client.get(URL, headers=cabecalho)

    # Assert
    assert antes.json()["status"] == "not_connected"
    assert depois.json()["status"] == "connected" and depois.json()["folder_name"] == "Pacientes"
    assert TOKEN_ATUALIZACAO not in depois.text and "token" not in depois.text


def test_deveria_listar_pastas_e_escolher_a_pasta(
    client: TestClient,
    google: Google,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    _conectar(sessao_http, settings, usuario.id, pasta=False)
    google.enfileirar({"access_token": "acesso"})
    google.enfileirar({"files": [PASTA]})
    google.enfileirar({"access_token": "acesso"})
    google.enfileirar(PASTA)

    # Act
    pastas = client.get(f"{URL}/folders", headers=cabecalho)
    escolha = client.put(f"{URL}/folder", json={"folder_id": "pasta-1"}, headers=cabecalho)

    # Assert
    assert pastas.json() == [{"id": "pasta-1", "name": "Pacientes"}]
    assert escolha.status_code == 200 and escolha.json()["folder_name"] == "Pacientes"


def test_deveria_recusar_com_422_a_pasta_que_o_google_nao_reconhece(
    client: TestClient,
    google: Google,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    _conectar(sessao_http, settings, usuario.id, pasta=False)
    google.enfileirar({"access_token": "acesso"})
    google.enfileirar({"error": {"code": 404}}, status=404)

    # Act
    resposta = client.put(f"{URL}/folder", json={"folder_id": "nada"}, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422


def test_deveria_responder_409_nas_rotas_que_exigem_conexao_quando_nao_ha_conexao(
    client: TestClient,
    google: Google,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    _, cabecalho = profissional

    # Act
    pastas = client.get(f"{URL}/folders", headers=cabecalho)
    escolha = client.put(f"{URL}/folder", json={"folder_id": "x"}, headers=cabecalho)
    sync = client.post(f"{URL}/sync", headers=cabecalho)

    # Assert
    assert (pastas.status_code, escolha.status_code, sync.status_code) == (409, 409, 409)


def test_deveria_enfileirar_a_sincronizacao_com_202_e_recusar_a_segunda_com_409(
    client: TestClient,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    _conectar(sessao_http, settings, usuario.id)

    # Act
    primeira = client.post(f"{URL}/sync", headers=cabecalho)
    segunda = client.post(f"{URL}/sync", headers=cabecalho)

    # Assert
    tipo: str = sessao_http.execute(
        text("SELECT type FROM jobs WHERE id = :id"), {"id": primeira.json()["job_id"]}
    ).scalar_one()
    assert primeira.status_code == 202 and tipo == "drive.sync"
    assert segunda.status_code == 409


def test_deveria_recusar_com_409_a_sincronizacao_sem_pasta_escolhida(
    client: TestClient,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    _conectar(sessao_http, settings, usuario.id, pasta=False)

    # Act
    resposta = client.post(f"{URL}/sync", headers=cabecalho)

    # Assert
    assert resposta.status_code == 409


def test_deveria_desconectar_com_204_e_apagar_a_conexao_e_o_indice(
    client: TestClient,
    google: Google,
    sessao_http: Session,
    settings: Settings,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    _conectar(sessao_http, settings, usuario.id)
    _arquivo(sessao_http, usuario.id, "Fulano.pdf")

    # Act
    resposta = client.delete(URL, headers=cabecalho)

    # Assert
    assert resposta.status_code == 204
    assert client.get(URL, headers=cabecalho).json()["status"] == "not_connected"
    assert client.get(f"{URL}/files", headers=cabecalho).json() == []


# endregion


# region Arquivos
def test_deveria_listar_com_filtro_e_mostrar_o_motivo_dos_nao_identificados(
    client: TestClient,
    sessao_http: Session,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    paciente = _paciente(sessao_http, usuario.id, "Fulano Ficticio")
    _arquivo(sessao_http, usuario.id, "Fulano Ficticio.pdf", patient_id=paciente.id)
    _arquivo(sessao_http, usuario.id, "Ciclano.pdf", unidentified_reason="patient_not_found")

    # Act
    todos = client.get(f"{URL}/files", headers=cabecalho).json()
    sem_paciente = client.get(f"{URL}/files?association=unidentified", headers=cabecalho).json()
    com_paciente = client.get(f"{URL}/files?association=identified", headers=cabecalho).json()
    do_paciente = client.get(f"{URL}/files?patient_id={paciente.id}", headers=cabecalho).json()
    pagina = client.get(f"{URL}/files?limit=1&offset=1", headers=cabecalho).json()

    # Assert
    assert len(todos) == 2 and len(pagina) == 1
    assert [f["unidentified_reason"] for f in sem_paciente] == ["patient_not_found"]
    assert [f["name"] for f in com_paciente] == ["Fulano Ficticio.pdf"]
    assert [f["name"] for f in do_paciente] == ["Fulano Ficticio.pdf"]


def test_deveria_associar_e_desfazer_manualmente_a_associacao(
    client: TestClient,
    sessao_http: Session,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    paciente = _paciente(sessao_http, usuario.id, "Fulano Ficticio")
    arquivo = _arquivo(sessao_http, usuario.id, "Solto.pdf", unidentified_reason="invalid_name")
    rota = f"{URL}/files/{arquivo.id}/patient"

    # Act
    associado = client.put(rota, json={"patient_id": str(paciente.id)}, headers=cabecalho)
    desfeito = client.delete(rota, headers=cabecalho)

    # Assert
    assert associado.status_code == 200 and associado.json()["patient_id"] == str(paciente.id)
    assert associado.json()["association_source"] == "manual"
    assert desfeito.status_code == 200 and desfeito.json()["patient_id"] is None


# endregion


# region Isolamento
def test_deveria_responder_404_identico_para_arquivo_ou_paciente_de_outro_dono_e_inexistente(
    client: TestClient,
    sessao_http: Session,
    criar_usuario: CriarUsuario,
    autenticar: Autenticar,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    outro = criar_usuario()
    paciente_dele = _paciente(sessao_http, outro.id, "Beltrano Ficticio")
    arquivo_dele = _arquivo(sessao_http, outro.id, "Dele.pdf")
    meu_arquivo = _arquivo(sessao_http, usuario.id, "Meu.pdf")
    corpo = {"patient_id": str(paciente_dele.id)}

    # Act
    arquivo_alheio = client.put(
        f"{URL}/files/{arquivo_dele.id}/patient", json=corpo, headers=cabecalho
    )
    arquivo_ausente = client.put(
        f"{URL}/files/{INEXISTENTE}/patient", json=corpo, headers=cabecalho
    )
    paciente_alheio = client.put(
        f"{URL}/files/{meu_arquivo.id}/patient", json=corpo, headers=cabecalho
    )
    paciente_ausente = client.put(
        f"{URL}/files/{meu_arquivo.id}/patient", json={"patient_id": INEXISTENTE}, headers=cabecalho
    )
    desfazer_alheio = client.delete(f"{URL}/files/{arquivo_dele.id}/patient", headers=cabecalho)
    desfazer_ausente = client.delete(f"{URL}/files/{INEXISTENTE}/patient", headers=cabecalho)

    # Assert
    assert arquivo_alheio.status_code == arquivo_ausente.status_code == 404
    assert arquivo_alheio.json() == arquivo_ausente.json()
    assert paciente_alheio.status_code == paciente_ausente.status_code == 404
    assert paciente_alheio.json() == paciente_ausente.json()
    assert desfazer_alheio.status_code == desfazer_ausente.status_code == 404
    assert desfazer_alheio.json() == desfazer_ausente.json()


def test_deveria_listar_so_os_arquivos_do_proprio_dono(
    client: TestClient,
    sessao_http: Session,
    criar_usuario: CriarUsuario,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    usuario, cabecalho = profissional
    outro = criar_usuario()
    _arquivo(sessao_http, usuario.id, "Meu.pdf")
    _arquivo(sessao_http, outro.id, "Dele.pdf")

    # Act
    resposta = client.get(f"{URL}/files", headers=cabecalho)

    # Assert
    assert [f["name"] for f in resposta.json()] == ["Meu.pdf"]


@pytest.mark.parametrize(
    ("metodo", "caminho"),
    [
        ("POST", "/authorization"),
        ("GET", ""),
        ("DELETE", ""),
        ("GET", "/folders"),
        ("PUT", "/folder"),
        ("POST", "/sync"),
        ("GET", "/files"),
        ("PUT", f"/files/{INEXISTENTE}/patient"),
        ("DELETE", f"/files/{INEXISTENTE}/patient"),
    ],
)
def test_deveria_recusar_o_admin_com_403_e_o_anonimo_com_401_em_toda_rota_do_drive(
    client: TestClient,
    google: Google,
    criar_usuario: CriarUsuario,
    autenticar: Autenticar,
    metodo: str,
    caminho: str,
) -> None:
    # Arrange
    admin = autenticar(criar_usuario(role=Role.ADMIN))

    # Act
    como_admin = client.request(metodo, f"{URL}{caminho}", headers=admin, json={})
    anonimo = client.request(metodo, f"{URL}{caminho}", json={})

    # Assert
    assert como_admin.status_code == 403
    assert anonimo.status_code == 401


# endregion


def test_deveria_recusar_com_422_ids_de_pasta_com_caracteres_que_alteram_a_consulta(
    client: TestClient,
    google: Google,
    profissional: tuple[User, dict],  # type: ignore[type-arg]
) -> None:
    # Arrange
    _, cabecalho = profissional

    # Act
    escolha = client.put(f"{URL}/folder", json={"folder_id": "x' or '1'='1"}, headers=cabecalho)
    caminho = client.put(f"{URL}/folder", json={"folder_id": "../abc"}, headers=cabecalho)
    pai = client.get(f"{URL}/folders", params={"parent": "a' in parents"}, headers=cabecalho)

    # Assert
    assert (escolha.status_code, caminho.status_code, pai.status_code) == (422, 422, 422)
    assert google.pedidos == []
