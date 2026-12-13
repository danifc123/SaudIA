"""Contrato dos adaptadores de IA com HTTP simulado (sem rede e sem chave real)."""

import base64
import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.shared.ai.base import AIAttachment, AIMessage, AIProvider, AIRequest
from app.shared.ai.errors import (
    AIAuthenticationError,
    AIInvalidResponseError,
    AIRateLimitError,
    AITimeoutError,
    AIUnavailableError,
    AIUnsupportedProviderError,
)
from app.shared.ai.fake import FakeProvider
from app.shared.ai.registry import create_provider

Handler = Callable[[httpx.Request], httpx.Response]
CHAVE = "sk-ficticia-0123456789"
PROMPT = "texto-ficticio-do-prompt"
PDF = b"%PDF-1.4 conteudo ficticio"

RESPOSTAS = {
    "anthropic": {
        "content": [{"type": "text", "text": "ola"}],
        "usage": {"input_tokens": 3, "output_tokens": 2},
    },
    "openai": {
        "choices": [{"message": {"content": "ola"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2},
    },
    "openai_compatible": {
        "choices": [{"message": {"content": "ola"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2},
    },
    "gemini": {
        "candidates": [{"content": {"parts": [{"text": "ola"}]}}],
        "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 2},
    },
}
PROVEDORES = list(RESPOSTAS)


def _cliente(handler: Handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _provedor(nome: str, handler: Handler, base_url: str | None = None) -> AIProvider:
    base = base_url or ("http://localhost:11434/v1" if nome == "openai_compatible" else None)
    return create_provider(
        nome, model="modelo-x", api_key=CHAVE, base_url=base, client=_cliente(handler)
    )


def _pedido(**extra: Any) -> AIRequest:
    return AIRequest(messages=(AIMessage("user", PROMPT),), system="seja breve", **extra)


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_devolver_texto_e_consumo_no_mesmo_formato_em_todos_os_provedores(
    nome: str,
) -> None:
    # Arrange
    provedor = _provedor(nome, lambda r: httpx.Response(200, json=RESPOSTAS[nome]))

    # Act
    resposta = provedor.generate(_pedido())

    # Assert
    assert resposta.text == "ola"
    assert (resposta.usage.input_tokens, resposta.usage.output_tokens) == (3, 2)


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_enviar_a_chave_so_no_cabecalho_e_nunca_no_corpo(nome: str) -> None:
    # Arrange
    vistos: list[httpx.Request] = []

    def handler(r: httpx.Request) -> httpx.Response:
        vistos.append(r)
        return httpx.Response(200, json=RESPOSTAS[nome])

    # Act
    _provedor(nome, handler).generate(_pedido())

    # Assert
    assert CHAVE in "".join(vistos[0].headers.values())
    assert CHAVE not in vistos[0].content.decode()
    assert CHAVE not in str(vistos[0].url)


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_enviar_o_pdf_anexado_em_base64_ao_provedor(nome: str) -> None:
    # Arrange
    corpos: list[str] = []

    def handler(r: httpx.Request) -> httpx.Response:
        corpos.append(r.content.decode())
        return httpx.Response(200, json=RESPOSTAS[nome])

    pedido = _pedido(attachments=(AIAttachment(PDF, "application/pdf"),))

    # Act
    _provedor(nome, handler).generate(pedido)

    # Assert
    assert base64.b64encode(PDF).decode() in corpos[0]


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_pedir_json_ao_provedor_quando_o_formato_for_json(nome: str) -> None:
    # Arrange
    corpos: list[dict[str, Any]] = []

    def handler(r: httpx.Request) -> httpx.Response:
        corpos.append(json.loads(r.content))
        return httpx.Response(200, json=RESPOSTAS[nome])

    # Act
    _provedor(nome, handler).generate(_pedido(response_format="json"))

    # Assert
    texto = json.dumps(corpos[0])
    assert "json" in texto.lower()


def test_deveria_enviar_ao_endereco_base_informado_no_provedor_compativel() -> None:
    # Arrange
    urls: list[str] = []

    def handler(r: httpx.Request) -> httpx.Response:
        urls.append(str(r.url))
        return httpx.Response(200, json=RESPOSTAS["openai_compatible"])

    # Act
    _provedor("openai_compatible", handler, "https://meu-endpoint.exemplo/v1/").generate(_pedido())

    # Assert
    assert urls == ["https://meu-endpoint.exemplo/v1/chat/completions"]


@pytest.mark.parametrize("nome", PROVEDORES)
@pytest.mark.parametrize(
    ("status", "erro"),
    [
        (401, AIAuthenticationError),
        (403, AIAuthenticationError),
        (429, AIRateLimitError),
        (500, AIUnavailableError),
        (400, AIInvalidResponseError),
        (302, AIInvalidResponseError),
    ],
)
def test_deveria_traduzir_o_status_http_em_erro_padronizado(
    nome: str, status: int, erro: type
) -> None:
    # Arrange
    corpo_com_segredo = {"error": f"detalhe {CHAVE} {PROMPT}"}
    provedor = _provedor(nome, lambda r: httpx.Response(status, json=corpo_com_segredo))

    # Act
    with pytest.raises(erro) as capturado:
        provedor.generate(_pedido())

    # Assert
    assert CHAVE not in str(capturado.value)
    assert PROMPT not in str(capturado.value)


def test_deveria_marcar_limite_e_indisponibilidade_como_repetiveis_e_chave_invalida_como_nao() -> (
    None
):
    # Arrange e Act e Assert
    assert (
        AIRateLimitError().retryable
        and AIUnavailableError().retryable
        and AITimeoutError().retryable
    )
    assert not AIAuthenticationError().retryable and not AIInvalidResponseError().retryable


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_levantar_tempo_esgotado_quando_o_provedor_nao_responde(nome: str) -> None:
    # Arrange
    def handler(r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("lento", request=r)

    # Act e Assert
    with pytest.raises(AITimeoutError):
        _provedor(nome, handler).generate(_pedido())


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_levantar_resposta_invalida_quando_o_corpo_nao_tem_o_texto(nome: str) -> None:
    # Arrange
    provedor = _provedor(nome, lambda r: httpx.Response(200, json={"inesperado": True}))

    # Act e Assert
    with pytest.raises(AIInvalidResponseError):
        provedor.generate(_pedido())


def test_deveria_recusar_provedor_desconhecido_sem_nenhuma_chamada_externa() -> None:
    # Act e Assert
    with pytest.raises(AIUnsupportedProviderError):
        create_provider("desconhecido", model="m", api_key=CHAVE)


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_registrar_so_provedor_modelo_e_resultado_sem_chave_prompt_ou_resposta(
    nome: str, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    ok = _provedor(nome, lambda r: httpx.Response(200, json=RESPOSTAS[nome]))
    falha = _provedor(nome, lambda r: httpx.Response(401, json={"e": PROMPT}))

    # Act
    ok.generate(_pedido())
    with pytest.raises(AIAuthenticationError):
        falha.generate(_pedido())

    # Assert
    logs = " ".join(r.getMessage() for r in caplog.records if r.name == "saudia.ai")
    assert "provider=" in logs and "result=" in logs
    assert CHAVE not in logs and PROMPT not in logs and "ola" not in logs


def test_deveria_gerar_localmente_com_o_provedor_falso_sem_requisicao_de_rede() -> None:
    # Arrange
    provedor = create_provider("fake", model="m", api_key="x", allow_fake=True)

    # Act
    resposta = provedor.generate(_pedido())

    # Assert
    assert isinstance(provedor, FakeProvider)
    assert resposta.text and provedor.requests[0].messages[0].text == PROMPT


def test_deveria_recusar_o_provedor_falso_quando_nao_habilitado() -> None:
    # Act e Assert
    with pytest.raises(AIUnsupportedProviderError):
        create_provider("fake", model="m", api_key="x", allow_fake=False)


@pytest.mark.parametrize("nome", PROVEDORES)
def test_deveria_enviar_a_imagem_png_anexada_em_base64_ao_provedor(nome: str) -> None:
    # Arrange
    corpos: list[str] = []
    png = b"\x89PNG\r\n\x1a\n imagem ficticia"

    def handler(r: httpx.Request) -> httpx.Response:
        corpos.append(r.content.decode())
        return httpx.Response(200, json=RESPOSTAS[nome])

    pedido = _pedido(attachments=(AIAttachment(png, "image/png"),))

    # Act
    _provedor(nome, handler).generate(pedido)

    # Assert
    assert base64.b64encode(png).decode() in corpos[0]
    assert "image" in corpos[0].lower() or "inlineData" in corpos[0]
