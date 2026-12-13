"""Adaptadores da OpenAI e de qualquer endpoint compatível (Ollama, OpenRouter, Groq...)."""

from typing import Any

from app.shared.ai.base import AIAttachment, AIRequest, AIResponse, AIUsage
from app.shared.ai.errors import AIInvalidResponseError
from app.shared.ai.providers.http_provider import HttpProvider, encode_attachment


class OpenAICompatibleProvider(HttpProvider):
    """API de chat completions com endereço base informado pelo profissional."""

    name = "openai_compatible"
    default_base_url = "http://localhost:11434/v1"

    def _url(self) -> str:
        return f"{self._base_url}/chat/completions"

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_key}"}

    def _body(self, request: AIRequest) -> dict[str, Any]:
        mensagens: list[dict[str, Any]] = []
        if request.system:
            mensagens.append({"role": "system", "content": request.system})
        mensagens += [{"role": m.role, "content": m.text} for m in request.messages]
        if request.attachments and request.messages:
            ultima = mensagens[-1]
            ultima["content"] = [
                {"type": "text", "text": ultima["content"]},
                *(self._attachment_part(a) for a in request.attachments),
            ]
        corpo: dict[str, Any] = {
            "model": self.model,
            "messages": mensagens,
            "max_tokens": request.max_tokens,
        }
        if request.response_format == "json":
            corpo["response_format"] = {"type": "json_object"}
        return corpo

    @staticmethod
    def _attachment_part(anexo: AIAttachment) -> dict[str, Any]:
        uri = f"data:{anexo.mime_type};base64,{encode_attachment(anexo)}"
        if anexo.mime_type == "application/pdf":
            return {"type": "file", "file": {"filename": "anexo.pdf", "file_data": uri}}
        return {"type": "image_url", "image_url": {"url": uri}}

    def _parse(self, data: dict[str, Any]) -> AIResponse:
        try:
            texto = data["choices"][0]["message"]["content"]
            uso = data.get("usage") or {}
            tokens = AIUsage(uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0))
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIInvalidResponseError() from None
        if not isinstance(texto, str) or not texto:
            raise AIInvalidResponseError()
        return AIResponse(text=texto, model=self.model, usage=tokens)


class OpenAIProvider(OpenAICompatibleProvider):
    """OpenAI: mesmo protocolo, endereço base fixo por padrão."""

    name = "openai"
    default_base_url = "https://api.openai.com/v1"
