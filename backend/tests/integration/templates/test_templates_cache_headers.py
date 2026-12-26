from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.models import User
from tests.support.pdfs import gerar_pdf

MODELOS = "/api/v1/templates"
CREDENCIAL = "/api/v1/ai-credential"
INEXISTENTE = "00000000-0000-0000-0000-000000000000"
Autenticar = Callable[[User], dict[str, str]]


@pytest.fixture
def cabecalho(criar_usuario: Callable[..., User], autenticar: Autenticar) -> dict[str, str]:
    """Cabeçalho de um profissional fictício autenticado."""
    return autenticar(criar_usuario())


@pytest.fixture
def modelo(client: TestClient, cabecalho: dict[str, str]) -> str:
    """Id de um modelo fictício importado (com credencial de IA do provedor falso de testes)."""
    credencial = {"provider": "fake", "model": "m", "api_key": "chave-ficticia"}
    client.put(CREDENCIAL, json=credencial, headers=cabecalho)
    arquivo = {"file": ("modelo.pdf", gerar_pdf(), "application/pdf")}
    dados = {"name": "Modelo Fictício", "declaration": "true"}
    return str(
        client.post(MODELOS, data=dados, files=arquivo, headers=cabecalho).json()["template_id"]
    )


def test_deveria_enviar_no_store_quando_listar_modelos(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    caminho = MODELOS

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_404(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    caminho = f"{MODELOS}/{INEXISTENTE}"

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 404
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_422_de_validacao(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    dados_incompletos = {"name": "Modelo Fictício"}

    # Act
    resposta = client.post(MODELOS, data=dados_incompletos, headers=cabecalho)

    # Assert
    assert resposta.status_code == 422
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_requisicao_nao_estiver_autenticada(
    client: TestClient,
) -> None:
    # Arrange
    caminho = MODELOS

    # Act
    resposta = client.get(caminho)

    # Assert
    assert resposta.status_code == 401
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_nao_alterar_o_cache_de_rota_apenas_parecida_com_o_prefixo(
    client: TestClient,
) -> None:
    # Arrange
    caminho = "/api/v1/templates-outra-area"

    # Act
    resposta = client.get(caminho)

    # Assert
    assert "Cache-Control" not in resposta.headers


def test_deveria_enviar_no_store_quando_importar_um_modelo_e_responder_202(
    client: TestClient, cabecalho: dict[str, str]
) -> None:
    # Arrange
    credencial = {"provider": "fake", "model": "m", "api_key": "chave-ficticia"}
    client.put(CREDENCIAL, json=credencial, headers=cabecalho)
    arquivo = {"file": ("modelo.pdf", gerar_pdf(), "application/pdf")}
    dados = {"name": "Outro Modelo Fictício", "declaration": "true"}

    # Act
    resposta = client.post(MODELOS, data=dados, files=arquivo, headers=cabecalho)

    # Assert
    assert resposta.status_code == 202
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_a_resposta_for_erro_409_de_nome_repetido(
    client: TestClient, cabecalho: dict[str, str], modelo: str
) -> None:
    # Arrange
    arquivo = {"file": ("modelo.pdf", gerar_pdf(), "application/pdf")}
    repetido = {"name": "Modelo Fictício", "declaration": "true"}

    # Act
    resposta = client.post(MODELOS, data=repetido, files=arquivo, headers=cabecalho)

    # Assert
    assert resposta.status_code == 409
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_consultar_o_detalhe_do_modelo(
    client: TestClient, cabecalho: dict[str, str], modelo: str
) -> None:
    # Arrange
    caminho = f"{MODELOS}/{modelo}"

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_baixar_o_pdf_original(
    client: TestClient, cabecalho: dict[str, str], modelo: str
) -> None:
    # Arrange
    caminho = f"{MODELOS}/{modelo}/original"

    # Act
    resposta = client.get(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_deveria_enviar_no_store_quando_excluir_o_modelo(
    client: TestClient, cabecalho: dict[str, str], modelo: str
) -> None:
    # Arrange
    caminho = f"{MODELOS}/{modelo}"

    # Act
    resposta = client.delete(caminho, headers=cabecalho)

    # Assert
    assert resposta.status_code == 204
    assert resposta.headers["Cache-Control"] == "no-store"
