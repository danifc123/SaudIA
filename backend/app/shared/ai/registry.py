"""Registro dos provedores: escolhe o adaptador pelo nome."""

from collections.abc import Callable

import httpx

from app.shared.ai.base import AIProvider
from app.shared.ai.errors import AIUnsupportedProviderError
from app.shared.ai.fake import FakeProvider
from app.shared.ai.providers.anthropic import AnthropicProvider
from app.shared.ai.providers.gemini import GeminiProvider
from app.shared.ai.providers.openai_compatible import OpenAICompatibleProvider, OpenAIProvider

_HTTP_PROVIDERS: dict[str, Callable[..., AIProvider]] = {
    AnthropicProvider.name: AnthropicProvider,
    GeminiProvider.name: GeminiProvider,
    OpenAICompatibleProvider.name: OpenAICompatibleProvider,
    OpenAIProvider.name: OpenAIProvider,
}

REAL_PROVIDERS = tuple(sorted(_HTTP_PROVIDERS))


def create_provider(
    name: str,
    *,
    model: str,
    api_key: str,
    base_url: str | None = None,
    allow_fake: bool = False,
    client: httpx.Client | None = None,
) -> AIProvider:
    """Cria o provedor pelo nome. Levanta AIUnsupportedProviderError se o nome não existir.

    O provedor `fake` só é aceito com `allow_fake=True` (nunca em produção).
    """
    if name == FakeProvider.name and allow_fake:
        return FakeProvider(model=model)
    factory = _HTTP_PROVIDERS.get(name)
    if factory is None:
        raise AIUnsupportedProviderError()
    return factory(model=model, api_key=api_key, base_url=base_url, client=client)
