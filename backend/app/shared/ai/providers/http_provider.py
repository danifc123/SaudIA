"""Base dos provedores que falam HTTP/JSON: envio, tradução de erros e log sem conteúdo."""

import base64
import logging
import time
from abc import abstractmethod
from typing import Any

import httpx

from app.shared.ai.base import AIAttachment, AIProvider, AIRequest, AIResponse
from app.shared.ai.errors import (
    AIAuthenticationError,
    AIError,
    AIInvalidResponseError,
    AIRateLimitError,
    AITimeoutError,
    AIUnavailableError,
)

logger = logging.getLogger("saudia.ai")


def encode_attachment(attachment: AIAttachment) -> str:
    """Codifica o anexo em base64. Retorna o texto base64."""
    return base64.b64encode(attachment.data).decode()


def error_for_status(status: int) -> AIError:
    """Traduz o status HTTP do provedor no erro padronizado, sem usar o corpo da resposta."""
    if status in (401, 403):
        return AIAuthenticationError()
    if status == 429:
        return AIRateLimitError()
    if status >= 500:
        return AIUnavailableError()
    return AIInvalidResponseError()


class HttpProvider(AIProvider):
    """Modelo comum: cada provedor só monta o pedido e lê a resposta."""

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._base_url = (base_url or self.default_base_url).rstrip("/")
        self._client = client or httpx.Client(follow_redirects=False)

    default_base_url: str

    @abstractmethod
    def _url(self) -> str:
        """Endereço completo da chamada de geração."""

    @abstractmethod
    def _headers(self, api_key: str) -> dict[str, str]:
        """Cabeçalhos da chamada, incluindo a autenticação."""

    @abstractmethod
    def _body(self, request: AIRequest) -> dict[str, Any]:
        """Corpo JSON da chamada, no formato do provedor."""

    @abstractmethod
    def _parse(self, data: dict[str, Any]) -> AIResponse:
        """Lê a resposta JSON do provedor; levanta AIInvalidResponseError se faltar o texto."""

    def generate(self, request: AIRequest) -> AIResponse:
        """Envia o pedido ao provedor. Retorna AIResponse ou levanta AIError."""
        inicio = time.monotonic()
        try:
            resposta = self._post(request)
        except AIError as erro:
            self._log("error", erro.code, inicio)
            raise
        self._log("ok", "ok", inicio)
        return resposta

    def _post(self, request: AIRequest) -> AIResponse:
        try:
            http = self._client.post(
                self._url(),
                headers=self._headers(self._api_key),
                json=self._body(request),
                timeout=request.timeout,
            )
        except httpx.TimeoutException:
            raise AITimeoutError() from None
        except httpx.HTTPError:
            raise AIUnavailableError() from None
        if http.status_code >= 300:
            raise error_for_status(http.status_code)
        try:
            data = http.json()
        except ValueError:
            raise AIInvalidResponseError() from None
        if not isinstance(data, dict):
            raise AIInvalidResponseError()
        return self._parse(data)

    def _log(self, result: str, detail: str, inicio: float) -> None:
        # Só provedor, modelo, resultado e duração: nunca chave, prompt ou resposta.
        logger.info(
            "provider=%s model=%s result=%s detail=%s ms=%d",
            self.name,
            self.model,
            result,
            detail,
            (time.monotonic() - inicio) * 1000,
        )
