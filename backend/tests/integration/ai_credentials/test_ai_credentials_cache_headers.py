from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import User

CREDENCIAL = "/api/v1/ai-credential"
Autenticar = Callable[[User], dict[str, str]]
CORPO = {
    "provider": "openai_compatible",
    "model": "modelo-ficticio",
    "api_key": "chave-ficticia-ABCD1234",
    "base_url": "http://localhost:11434/v1",
}


@pytest.fixture
def cabecalho(criar_usuario: Callable[..., User], autenticar: Autenticar) -> dict[str, str]:
    """Cabeçalho de um profissional fictício autenticado."""
    return autenticar(criar_usuario())


def test_deveria_enviar_no_store_quando_cadastrar_a_credencial(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    dados = CORPO

    # Act
    resposta = client.put(CREDENCIAL, json=dados, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_consultar_a_credencial(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    client.put(CREDENCIAL, json=CORPO, headers=cabecalho)

    # Act
    resposta = client.get(CREDENCIAL, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_404_sem_credencial(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    caminho = CREDENCIAL

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 404
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_422_de_validacao(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    dados_invalidos = {"provider": ""}

    # Act
    resposta = client.put(CREDENCIAL, json=dados_invalidos, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_requisicao_nao_estiver_autenticada(
    client: TestClient,
) -> None:
    # Arrange
    caminho = CREDENCIAL

    # Act
    resposta = client.get(caminho)

    # Assert
    assert resposta.status_code == 401
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_remover_a_credencial(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    client.put(CREDENCIAL, json=CORPO, headers=cabecalho)

    # Act
    resposta = client.delete(CREDENCIAL, headers=cabecalho)

    # Assert
    assert resposta.status_code == 204
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_testar_a_credencial(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    credencial_falsa = {"provider": "fake", "model": "m", "api_key": "chave-ficticia"}
    client.put(CREDENCIAL, json=credencial_falsa, headers=cabecalho)

    # Act
    resposta = client.post(f"{CREDENCIAL}/test", headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_nao_alterar_o_cache_de_rota_apenas_parecida_com_o_prefixo(
    client: TestClient,
) -> None:
    # Arrange
    caminho = "/api/v1/ai-credential-outra-area"

    # Act
    resposta = client.get(caminho)

    # Assert
    assert "Cache-Control" not in resposta.headers
