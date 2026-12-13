"""Adaptador do Google Gemini (generateContent)."""

from typing import Any

from app.shared.ai.base import AIRequest, AIResponse, AIUsage
from app.shared.ai.errors import AIInvalidResponseError
from app.shared.ai.providers.http_provider import HttpProvider, encode_attachment


class GeminiProvider(HttpProvider):
    """Gemini via API REST."""

    name = "gemini"
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"

    def _url(self) -> str:
        return f"{self._base_url}/models/{self.model}:generateContent"

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"x-goog-api-key": api_key}

    def _body(self, request: AIRequest) -> dict[str, Any]:
        conteudos: list[dict[str, Any]] = [
            {"role": "user" if m.role == "user" else "model", "parts": [{"text": m.text}]}
            for m in request.messages
        ]
        if request.attachments and conteudos:
            anexos = [
                {"inlineData": {"mimeType": a.mime_type, "data": encode_attachment(a)}}
                for a in request.attachments
            ]
            conteudos[-1]["parts"] = anexos + conteudos[-1]["parts"]
        config: dict[str, Any] = {"maxOutputTokens": request.max_tokens}
        if request.response_format == "json":
            config["responseMimeType"] = "application/json"
        corpo: dict[str, Any] = {"contents": conteudos, "generationConfig": config}
        if request.system:
            corpo["systemInstruction"] = {"parts": [{"text": request.system}]}
        return corpo

    def _parse(self, data: dict[str, Any]) -> AIResponse:
        try:
            partes = data["candidates"][0]["content"]["parts"]
            texto = "".join(p.get("text", "") for p in partes)
            uso = data.get("usageMetadata", {})
            tokens = AIUsage(uso.get("promptTokenCount", 0), uso.get("candidatesTokenCount", 0))
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIInvalidResponseError() from None
        if not texto:
            raise AIInvalidResponseError()
        return AIResponse(text=texto, model=self.model, usage=tokens)
