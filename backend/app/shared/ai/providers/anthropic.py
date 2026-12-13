"""Adaptador do Claude (Anthropic Messages API)."""

from typing import Any

from app.shared.ai.base import AIRequest, AIResponse, AIUsage
from app.shared.ai.errors import AIInvalidResponseError
from app.shared.ai.providers.http_provider import HttpProvider, encode_attachment

API_VERSION = "2023-06-01"
JSON_INSTRUCTION = "Responda somente com JSON válido, sem texto fora do JSON."


class AnthropicProvider(HttpProvider):
    """Claude via API REST de mensagens."""

    name = "anthropic"
    default_base_url = "https://api.anthropic.com"

    def _url(self) -> str:
        return f"{self._base_url}/v1/messages"

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"x-api-key": api_key, "anthropic-version": API_VERSION}

    def _body(self, request: AIRequest) -> dict[str, Any]:
        mensagens: list[dict[str, Any]] = [
            {"role": m.role, "content": [{"type": "text", "text": m.text}]}
            for m in request.messages
        ]
        if request.attachments and mensagens:
            anexos = [self._attachment_block(a) for a in request.attachments]
            mensagens[-1]["content"] = anexos + mensagens[-1]["content"]
        sistema = request.system or ""
        if request.response_format == "json":
            sistema = f"{sistema}\n{JSON_INSTRUCTION}".strip()
        corpo: dict[str, Any] = {
            "model": self.model,
            "max_tokens": request.max_tokens,
            "messages": mensagens,
        }
        if sistema:
            corpo["system"] = sistema
        return corpo

    @staticmethod
    def _attachment_block(anexo: Any) -> dict[str, Any]:
        tipo = "document" if anexo.mime_type == "application/pdf" else "image"
        fonte = {"type": "base64", "media_type": anexo.mime_type, "data": encode_attachment(anexo)}
        return {"type": tipo, "source": fonte}

    def _parse(self, data: dict[str, Any]) -> AIResponse:
        try:
            texto = "".join(b["text"] for b in data["content"] if b.get("type") == "text")
            uso = data.get("usage", {})
            tokens = AIUsage(uso.get("input_tokens", 0), uso.get("output_tokens", 0))
        except (KeyError, TypeError, AttributeError):
            raise AIInvalidResponseError() from None
        if not texto:
            raise AIInvalidResponseError()
        return AIResponse(text=texto, model=self.model, usage=tokens)
