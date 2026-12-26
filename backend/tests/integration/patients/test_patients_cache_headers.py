from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import User

PACIENTES = "/api/v1/patients"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
Autenticar = Callable[[User], dict[str, str]]


@pytest.fixture
def cabecalho(criar_usuario: Callable[..., User], autenticar: Autenticar) -> dict[str, str]:
    """Cabeçalho de um profissional fictício autenticado."""
    return autenticar(criar_usuario())


def test_deveria_enviar_no_store_quando_listar_pacientes(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    caminho = PACIENTES

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_criar_e_consultar_paciente(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    dados = {"name": "Maria Fictícia"}

    # Act
    criado = client.post(PACIENTES, json=dados, headers=cabecalho)

    # Assert
    assert criado.status_code == 201
    assert criado.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_consultar_paciente(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=cabecalho)

    # Act
    consultado = client.get(f"{PACIENTES}/{criado.json()['id']}", headers=cabecalho)

    # Assert
    assert consultado.status_code == 200
    assert consultado.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_atualizar_paciente(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    criado = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=cabecalho)

    # Act
    atualizado = client.patch(
        f"{PACIENTES}/{criado.json()['id']}", json={"name": "Ana Fictícia"}, headers=cabecalho
    )

    # Assert
    assert atualizado.status_code == 200
    assert atualizado.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_422_de_validacao(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    dados_invalidos = {"name": ""}

    # Act
    resposta = client.post(PACIENTES, json=dados_invalidos, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_404(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    caminho = f"{PACIENTES}/{INEXISTENTE}"

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 404
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_409_de_homonimo(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=cabecalho)

    # Act
    resposta = client.post(PACIENTES, json={"name": "Maria Fictícia"}, headers=cabecalho)

    # Assert
    assert resposta.status_code == 409
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_requisicao_nao_estiver_autenticada(
    client: TestClient,
) -> None:
    # Arrange
    caminho = PACIENTES

    # Act
    resposta = client.get(caminho)

    # Assert
    assert resposta.status_code == 401
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_nao_alterar_o_cache_de_rotas_fora_de_pacientes(client: TestClient) -> None:
    # Arrange
    caminho = "/health"

    # Act
    resposta = client.get(caminho)

    # Assert
    assert "Cache-Control" not in resposta.headers


def test_deveria_nao_alterar_o_cache_de_rota_apenas_parecida_com_o_prefixo(
    client: TestClient,
) -> None:
    # Arrange
    caminho = "/api/v1/patients-outra-area"

    # Act
    resposta = client.get(caminho)

    # Assert
    assert "Cache-Control" not in resposta.headers
